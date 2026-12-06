import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import azuma_runtime as runtime


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        cwd = Path.cwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(directory.name)
        self.git("init", "-q", "--bare", "remote.git")
        self.git("init", "-q", "local")
        os.chdir("local")
        self.git("config", "user.name", "Runtime test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("remote", "add", "origin", "../remote.git")
        self.branch = "codex/azumakagami-runtime-test"
        self.work = "work/azumakagami-runtime-test"
        path = Path("notes/azumakagami/work/305-334/checkpoint.json")
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"target_episodes": [305, 334]}))
        book = Path("azumakagami")
        book.mkdir()
        for i in range(1, 305):
            (book / f"{i:03}.html").touch()
        self.git("add", str(path), str(book))
        self.git("commit", "-qm", "Save work")
        self.base = self.git("rev-parse", "HEAD")
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{self.branch}", f"HEAD:refs/heads/{self.work}", "HEAD:refs/heads/main")
        self.request = dict(
            execution_id="run-one",
            target_episodes={"from": 305, "to": 334},
            work_branch=self.work,
            work_in_progress_path=str(path),
            work_checkpoint_commit=self.base,
            phase="review",
            observed_at="2026-12-06T21:40:00+09:00",
            conflict_check={
                "scheduler_verified": True, "external_jobs_clear": True,
                "shared_resources_clear": True, "other_tasks": [],
            },
        )

    def git(self, *args):
        return subprocess.check_output(["git", *args], text=True).strip()

    def apply(self, expected, action, **changes):
        return runtime.apply(self.branch, expected, action, dict(self.request, **changes))

    def head(self):
        return self.git("ls-remote", "origin", f"refs/heads/{self.branch}").split()[0]

    def test_retry_and_owner(self):
        acquired = self.apply(self.base, "acquire")
        self.assertEqual(self.apply(self.base, "acquire"), acquired)
        with self.assertRaisesRegex(ValueError, "SHA changed"):
            self.apply(self.base, "acquire", execution_id="run-two")
        with self.assertRaisesRegex(ValueError, "current execution"):
            self.apply(acquired, "update", execution_id="run-two")
        self.assertEqual(self.head(), acquired)

    def test_competing_push_is_rejected(self):
        write = runtime.commit_runtime
        competitor = runtime.transition({}, "acquire", dict(self.request, execution_id="run-two"))

        def write_after_competitor(parent, updated):
            winner = write(parent, competitor)
            self.git("push", "-q", "origin", f"{winner}:refs/heads/{self.branch}")
            return write(parent, updated)

        with patch.object(runtime, "commit_runtime", side_effect=write_after_competitor):
            with self.assertRaises(subprocess.CalledProcessError):
                self.apply(self.base, "acquire")
        self.assertEqual(runtime.read(self.head())["execution_id"], "run-two")

    def test_failed_push_does_not_change_valid_state(self):
        hook = Path("../remote.git/hooks/pre-receive")
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        with self.assertRaises(subprocess.CalledProcessError):
            self.apply(self.base, "acquire")
        self.assertEqual(self.head(), self.base)
        hook.unlink()
        self.assertNotEqual(self.apply(self.base, "acquire"), self.base)

    def test_recovery_requires_fencing_and_blocks_delayed_writer(self):
        acquired = self.apply(self.base, "acquire")
        terminated = dict(execution_id="run-one", scheduler_terminal=True,
                          external_jobs_terminal=True, evidence="scheduler run and job receipts")
        with self.assertRaisesRegex(ValueError, "fencing"):
            self.apply(acquired, "recover", termination=terminated)
        terminated["writers_fenced"] = True
        recovered = self.apply(acquired, "recover", termination=terminated)
        with self.assertRaisesRegex(ValueError, "SHA changed"):
            self.apply(acquired, "update")
        resumed = self.apply(recovered, "acquire", execution_id="run-two")
        self.assertEqual(runtime.read(resumed)["work_checkpoint_commit"], self.base)
        with self.assertRaisesRegex(ValueError, "current execution"):
            self.apply(resumed, "release", termination=terminated)

    def test_independent_work_and_normal_75_minute_protection(self):
        gate = self.request["conflict_check"]
        gate["other_tasks"] = [dict(independent_donuts=True, shares_resources=False, state="unknown")]
        runtime.transition({}, "acquire", self.request)
        gate["other_tasks"][0]["shares_resources"] = True
        with self.assertRaisesRegex(ValueError, "shared resource"):
            runtime.transition({}, "acquire", self.request)
        gate["other_tasks"] = [dict(state="idle", windows=[dict(
            start="2026-12-06T22:55:00+09:00", end="2026-12-06T23:05:00+09:00",
        )])]
        with self.assertRaisesRegex(ValueError, "protected scheduling"):
            runtime.transition({}, "acquire", self.request)
        gate["other_tasks"][0]["windows"][0]["start"] = "2026-12-06T22:55:01+09:00"
        runtime.transition({}, "acquire", self.request)

    def test_unknown_scheduler_is_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "unverified"):
            self.apply(self.base, "acquire", conflict_check={})
        self.assertEqual(self.head(), self.base)

    def test_atomic_save_fences_a_delayed_worker(self):
        acquired = self.apply(self.base, "acquire")
        self.git("commit", "--allow-empty", "-qm", "Work receipt")
        saved = self.git("rev-parse", "HEAD")
        published = self.apply(acquired, "save", work_checkpoint_commit=saved)
        work_ref = f"refs/heads/{self.work}"
        self.assertEqual(self.git("ls-remote", "origin", work_ref).split()[0], saved)
        self.assertEqual(runtime.read(published)["work_checkpoint_commit"], saved)
        self.assertEqual(self.apply(acquired, "save", work_checkpoint_commit=saved), published)
        with self.assertRaisesRegex(ValueError, "SHA changed"):
            self.apply(acquired, "update", work_checkpoint_commit=saved)
        self.git("commit", "--allow-empty", "-qm", "Late work receipt")
        late = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "SHA changed"):
            self.apply(acquired, "save", work_checkpoint_commit=late)
        self.assertEqual(self.git("ls-remote", "origin", work_ref).split()[0], saved)

    def test_already_published_batch_is_rejected(self):
        for i in range(305, 335):
            Path(f"azumakagami/{i:03}.html").touch()
        self.git("add", "azumakagami")
        self.git("commit", "-qm", "Publish through 334")
        self.git("push", "-q", "origin", "HEAD:refs/heads/main")
        with self.assertRaisesRegex(ValueError, "expected episode 335"):
            self.apply(self.base, "acquire")
        self.assertEqual(self.head(), self.base)
        runtime.verify_next_batch({"from": 335, "to": 364})

    def test_unsaved_checkpoint_is_rejected(self):
        self.git("commit", "--allow-empty", "-qm", "Unsaved work")
        unsaved = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "current remote work head"):
            self.apply(self.base, "acquire", work_checkpoint_commit=unsaved)
        self.assertEqual(self.head(), self.base)


if __name__ == "__main__":
    unittest.main()
