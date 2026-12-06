"""Serialize Azumakagami runtime and checkpoint updates with Git commits."""
import argparse
from datetime import datetime, timedelta
import json
import os
import subprocess
import tempfile
from pathlib import Path
import re

RUNTIME = "notes/azumakagami/runtime.json"
PHASES = ("source", "draft", "review", "render", "preflight", "deployed", "live_verified")
OID = re.compile(r"[0-9a-f]{40}")
MILESTONES = ("production_started_at", "saved_at", "deployed_at", "visible_at", "postflight_at")


def git(*args, data=None, env=None):
    return subprocess.run(
        ["git", *args], input=data, stdout=subprocess.PIPE, check=True, env=env
    ).stdout


def read(commit):
    path = f"{commit}:{RUNTIME}"
    if git("ls-tree", commit, "--", RUNTIME):
        return json.loads(git("show", path))
    return {}


def fetch_head(ref):
    listing = git("ls-remote", "--exit-code", "origin", ref).decode().split()
    if len(listing) != 2 or listing[1] != ref or not OID.fullmatch(listing[0]):
        raise ValueError("expected one remote ref")
    head = listing[0]
    git("fetch", "--no-tags", "--no-write-fetch-head", "origin", head)
    return head


def verify_checkpoint(checkpoint, branch, path, *, save=False):
    """Only accept a checkpoint reachable from the configured saved work ref."""
    if not OID.fullmatch(checkpoint):
        raise ValueError("work checkpoint must be a full commit SHA")
    if not branch.startswith("work/azumakagami-"):
        raise ValueError("unexpected work branch")
    git("check-ref-format", f"refs/heads/{branch}")
    if not re.fullmatch(r"notes/azumakagami/work/[0-9]+-[0-9]+/checkpoint\.json", path):
        raise ValueError("unexpected checkpoint path")
    head = fetch_head(f"refs/heads/{branch}")
    if save:
        parents = git("rev-list", "--parents", "-n", "1", checkpoint).decode().split()[1:]
        if parents != [head]:
            raise ValueError("new work checkpoint must directly extend the remote work head")
    elif checkpoint != head:
        raise ValueError("checkpoint is not the current remote work head")
    return json.loads(git("show", f"{checkpoint}:{path}"))


def verify_conflicts(gate, observed_at):
    if any(gate.get(key) is not True for key in (
        "scheduler_verified", "external_jobs_clear", "shared_resources_clear"
    )):
        raise ValueError("scheduler or resource exclusion is unverified")
    if not isinstance(gate.get("other_tasks"), list):
        raise ValueError("other task inventory is unverified")
    protected_until = observed_at + timedelta(minutes=75)
    for task in gate["other_tasks"]:
        if task.get("shares_resources") is True:
            raise ValueError("another task uses a shared resource")
        if task.get("independent_donuts") is True and task.get("shares_resources") is False:
            continue
        if task.get("state") not in ("completed", "failed", "idle", "paused"):
            raise ValueError("another task is active or unverified")
        for window in task["windows"]:
            start, end = (datetime.fromisoformat(window[key]) for key in ("start", "end"))
            if start.utcoffset() is None or end.utcoffset() is None or end < start:
                raise ValueError("invalid protection window")
            if start <= protected_until and (observed_at <= end or window.get("finished") is not True):
                raise ValueError("another task is inside the protected scheduling window")


def verify_next_batch(batch):
    """Use the current published tree as the authority for new production."""
    head = fetch_head("refs/heads/main")
    paths = git("ls-tree", "--name-only", f"{head}:azumakagami").decode().splitlines()
    numbers = sorted(int(name[:-5]) for name in paths if re.fullmatch(r"[0-9]{3,}\.html", name))
    if not numbers or numbers != list(range(1, numbers[-1] + 1)):
        raise ValueError("main has an incomplete or ambiguous publication sequence")
    if batch["from"] != numbers[-1] + 1:
        raise ValueError(f"main is already published through episode {numbers[-1]}; expected episode {numbers[-1] + 1}")


def transition(current, action, request):
    """Calculate a transition. Unknown or inconsistent evidence blocks writes."""
    run = request["execution_id"]
    if not isinstance(run, str) or not run.strip():
        raise ValueError("execution ID is required")
    active = current.get("lock_released") is False
    released = not current or (
        current.get("lock_released") is True
        and current.get("state") in ("completed", "interrupted", "failed", "skipped", "recovered")
    )
    batch = request["target_episodes"]
    first, last = batch["from"], batch["to"]
    if type(first) is not int or type(last) is not int or first < 1 or last - first != 29:
        raise ValueError("expected a 30-episode batch")
    if request["work_in_progress_path"] != f"notes/azumakagami/work/{first}-{last}/checkpoint.json":
        raise ValueError("checkpoint path does not match batch")
    context = ("target_episodes", "work_branch", "work_in_progress_path")
    if action != "acquire" and any(request[key] != current.get(key) for key in context):
        raise ValueError("runtime batch changed")
    observed_at = datetime.fromisoformat(request["observed_at"])
    if observed_at.utcoffset() is None:
        raise ValueError("observed_at requires a timezone")
    previous = current.get("last_updated_at")
    if previous and observed_at < datetime.fromisoformat(previous):
        raise ValueError("observation predates current runtime")
    if action == "acquire":
        if not released or run == current.get("execution_id"):
            raise ValueError("runtime is held or execution ID was already used")
        if current and current["state"] != "completed" and any(
            request[key] != current.get(key) for key in context
        ):
            raise ValueError("resume the interrupted batch")
        verify_conflicts(request["conflict_check"], observed_at)
        state = "in_progress"
    else:
        if not active or current.get("execution_id") != run:
            raise ValueError("only the current execution can transition the lock")
        if current.get("state") != "in_progress" and not (action == "recover" and current.get("state") == "failed"):
            raise ValueError("inconsistent runtime state")
        state = "in_progress"
    saved = request["work_checkpoint_commit"]
    phase = request["phase"]
    if phase not in PHASES or not OID.fullmatch(saved):
        raise ValueError("invalid phase or checkpoint commit")
    old_phase = current.get("phase")
    same_batch = current.get("target_episodes") == batch
    if same_batch and old_phase and PHASES.index(phase) < PHASES.index(old_phase):
        raise ValueError("checkpoint phase cannot go backwards")
    if action == "release":
        state = request["result"]
        if state not in ("interrupted", "failed", "completed"):
            raise ValueError("invalid terminal state")
        if state == "completed" and phase != "live_verified":
            raise ValueError("completion requires live verification")
    if action in ("release", "recover"):
        jobs = request["termination"]
        if jobs.get("execution_id") != run or jobs.get("external_jobs_terminal") is not True or not jobs.get("evidence"):
            raise ValueError("external job termination is unverified")
        if action == "recover":
            if jobs.get("scheduler_terminal") is not True or jobs.get("writers_fenced") is not True:
                raise ValueError("scheduler termination or writer fencing is unverified")
            state = "recovered"
    result = dict(current)
    milestones = {} if action == "acquire" else dict(current.get("milestones", {}))
    reported = request.get("milestones", {})
    if reported.keys() - set(MILESTONES):
        raise ValueError("unknown milestone")
    milestones.update(reported)
    times = []
    for key in MILESTONES:
        if milestones.get(key) is None:
            continue
        recorded = datetime.fromisoformat(milestones[key])
        if recorded.utcoffset() is None or recorded > observed_at:
            raise ValueError("milestone timestamp is invalid")
        times.append(recorded)
    if times != sorted(times):
        raise ValueError("milestones are out of order")
    if action == "acquire":
        result.pop("termination", None)
        result.update(started_at=request["observed_at"], conflict_check=request["conflict_check"])
        result.pop("ended_at", None)
    if state != "in_progress":
        result.update(ended_at=request["observed_at"], termination=request["termination"])
    result.update({key: request[key] for key in context})
    result.update(
        version=1, execution_id=run, phase=phase, work_checkpoint_commit=saved, milestones=milestones,
        last_updated_at=request["observed_at"], state=state, lock_released=state != "in_progress",
        last_action=action,
    )
    return result


def commit_runtime(parent, updated):
    # The isolated index keeps the caller's checkout and staged changes intact.
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / "index"))
        payload = (json.dumps(updated, ensure_ascii=False, indent=2) + "\n").encode()
        blob = git("hash-object", "-w", "--stdin", data=payload).strip().decode()
        git("read-tree", parent, env=env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{RUNTIME}", env=env)
        tree = git("write-tree", env=env).strip().decode()
        return git("commit-tree", tree, "-p", parent, "-m", "Update Azumakagami runtime").strip().decode()


def apply(branch, expected, action, request):
    if not (branch.startswith("codex/azumakagami-") or branch == "editorial/azumakagami") or not OID.fullmatch(expected):
        raise ValueError("expected full branch SHA and an Azumakagami runtime branch")
    ref = f"refs/heads/{branch}"
    git("check-ref-format", ref)
    actual = fetch_head(ref)
    if actual != expected:
        # An ambiguous transport failure can be retried with the original
        # request only when the remote head is exactly that transaction.
        previous = read(expected)
        desired = transition(previous, action, request)
        parent = git("rev-list", "--parents", "-n", "1", actual).decode().split()[1:]
        if parent == [expected] and read(actual) == desired:
            return actual
        raise ValueError("runtime branch SHA changed")
    current = read(expected)
    updated = transition(current, action, request)
    if action == "acquire":
        verify_next_batch(updated["target_episodes"])
    saved = updated["work_checkpoint_commit"]
    saving = action == "save"
    checkpoint = verify_checkpoint(
        saved, updated["work_branch"], updated["work_in_progress_path"], save=saving,
    )
    batch = updated["target_episodes"]
    if checkpoint["target_episodes"] != [batch["from"], batch["to"]]:
        raise ValueError("saved checkpoint targets another batch")
    if PHASES.index(updated["phase"]) >= PHASES.index("render"):
        if checkpoint.get("phase") != updated["phase"]:
            raise ValueError("saved checkpoint has no matching release phase")
        if not OID.fullmatch(checkpoint.get("release_commit", "")):
            raise ValueError("saved checkpoint lacks the release commit")
    if updated["phase"] == "live_verified" and not checkpoint.get("live_verification"):
        raise ValueError("saved checkpoint lacks live verification evidence")
    previous = current.get("work_checkpoint_commit")
    if previous and current.get("target_episodes") == batch:
        git("merge-base", "--is-ancestor", previous, saved)
    commit = commit_runtime(expected, updated)
    # A competing descendant of expected makes this push non-fast-forward.
    if saving:
        work_ref = f'refs/heads/{updated["work_branch"]}'
        git("push", "--atomic", "origin", f"{commit}:{ref}", f"{saved}:{work_ref}")
    else:
        git("push", "origin", f"{commit}:{ref}")
    return commit


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("acquire", "save", "update", "release", "recover"))
    cli.add_argument("--branch", required=True)
    cli.add_argument("--expected", required=True)
    cli.add_argument("--request", required=True, type=Path)
    args = cli.parse_args()
    print(apply(args.branch, args.expected, args.action, json.loads(args.request.read_text())))


if __name__ == "__main__":
    main()
