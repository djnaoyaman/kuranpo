"""Verify the one-time migration of existing Azuma Kagami date labels."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from update_page_dates import fingerprint

ROOT = Path(__file__).resolve().parents[1]
CATALOG = "notes/azumakagami/discovery.json"
MANIFEST = "page-updates.json"
SUPPORT_FILES = {
    MANIFEST,
    "notes/azumakagami/discovery.md",
    "scripts/azuma_discovery.py",
    "scripts/check_azuma_public_dates_migration.py",
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def date_time(date):
    return f'<time datetime="{date}">{date}</time>'


def new_dates(entry):
    return (
        f'<span class="publication-dates toc-date">公開日 {date_time(entry["published"])}'
        f'　更新日 {date_time(entry["modified"])}</span>'
    )


def replace_once(source, pattern, replacement, path):
    result, number = re.subn(pattern, lambda _: replacement, source)
    require(number == 1, f"{path} expected one matching date section, found {number}")
    return result


def expected_page(original, page, catalog):
    entry = catalog[page]
    previous = f'初公開 {date_time(entry["published"])}　更新 {date_time(entry["modified"])}'
    result = replace_once(original, re.escape(previous), new_dates(entry), page)
    if page == "index.html":
        def toc_date(match):
            path = match["page"]
            seen.append(path)
            return match["link"] + new_dates(catalog[path])

        seen = []
        result = re.sub(
            r'(?P<link><li><a href="(?P<page>[0-9]+\.html)">)'
            r'<time class="serial-date" datetime="(?P<date>[0-9-]+)">連載日 (?P=date)</time>',
            toc_date,
            result,
        )
        expected = sorted(catalog.keys() - {"index.html"}, key=lambda name: int(Path(name).stem))
        require(seen == expected, "Published episode links did not match the catalog in order")
        marker = "<!-- /series:structure -->"
        result = replace_once(
            result, re.escape(marker),
            f'<p class="meta" id="series-publication-dates">{new_dates(entry)}</p>\n{marker}',
            page,
        )
    else:
        result = replace_once(
            result,
            r'<time datetime="(?P<date>[0-9-]+)" data-serial-date>連載日 (?P=date)</time>',
            new_dates(entry),
            page,
        )
        result = replace_once(
            result,
            r'<br>\n<strong>翻訳日：</strong>(?:<time datetime="[0-9-]+">[^<]*</time>|訳稿の確定日は記録なし)</p>',
            "</p>",
            page,
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True)
    args = parser.parse_args()
    base = args.previous
    require(re.fullmatch(r"[0-9a-f]{40}", base) is not None, "Supply an exact predecessor commit SHA")
    old_catalog = git("show", f"{base}:{CATALOG}")
    require((ROOT / CATALOG).read_bytes() == old_catalog, "The date and source catalog must be byte-identical")
    catalog = json.loads(old_catalog)
    page_paths = {f"azumakagami/{page}" for page in catalog}
    require("index.html" in catalog and len(catalog) > 1, "Missing publication catalog")
    changed = set(git("diff", "--name-only", "-z", "--no-renames", base, "--").decode().strip("\0").split("\0"))
    require(changed == page_paths | SUPPORT_FILES,
            f"Date migration scope differs: {sorted(changed ^ (page_paths | SUPPORT_FILES))}")

    old_manifest = json.loads(git("show", f"{base}:{MANIFEST}"))
    for page in sorted(catalog):
        relative = f"azumakagami/{page}"
        original = git("show", f"{base}:{relative}").decode()
        current = (ROOT / relative).read_text()
        require(current == expected_page(original, page, catalog), f"Unexpected markup change in {relative}")
        require("連載日" not in current and "翻訳日" not in current, f"Old date label in {relative}")
        old_manifest["pages"][relative]["source_sha256"] = fingerprint(relative)

    require(json.loads((ROOT / MANIFEST).read_bytes()) == old_manifest,
            "Footprint manifest must retain every recorded update date and all unrelated fingerprints")
    print(json.dumps({"previous": base, "pages": len(page_paths), "episodes": len(page_paths) - 1,
                      "changed_paths": len(changed), "status": "public_date_migration_verified"}))


if __name__ == "__main__":
    main()
