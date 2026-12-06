#!/usr/bin/env python3
"""Reject unreviewed or programmatically drawn Azuma Kagami illustrations."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "azumakagami"
REVIEWS = ROOT / "notes/azumakagami/illustration-reviews.json"
PROHIBITED_SOURCES = {
    "legacy_programmatic_placeholder",
    "programmatic",
    "svg",
    "template",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_reviews(path: Path = REVIEWS) -> dict[str, dict[str, object]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload["episodes"]


def require_reviewed_source(
    number: int,
    png: Path,
    *,
    reviews_path: Path = REVIEWS,
) -> dict[str, object]:
    """Return the approval record or raise before a release asset is converted."""
    reviews = load_reviews(reviews_path)
    record = reviews.get(str(number))
    if not record:
        raise RuntimeError(f"第{number}話の挿絵レビュー記録がありません")
    if record.get("status") != "approved":
        raise RuntimeError(f"第{number}話の挿絵は未承認です: {record.get('status')}")
    if record.get("source_method") in PROHIBITED_SOURCES:
        raise RuntimeError(f"第{number}話の挿絵は許可されない制作方法です")
    if not png.is_file():
        raise FileNotFoundError(png)
    digest = sha256(png)
    if digest != record.get("approved_sha256"):
        raise RuntimeError(f"第{number}話の承認後に挿絵が変更されています")
    with Image.open(png) as image:
        if image.width < 1200 or image.height < 800:
            raise RuntimeError(f"第{number}話の挿絵解像度が不足しています")
    for field in ("reviewed_at", "reviewer", "story_basis", "style_basis"):
        if not record.get(field):
            raise RuntimeError(f"第{number}話の挿絵レビューに {field} がありません")
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--range", nargs=2, type=int, metavar=("FIRST", "LAST"), required=True)
    parser.add_argument("--allow-pending", action="store_true")
    args = parser.parse_args()
    first, last = args.range
    reviews = load_reviews()
    counts = {"approved": 0, "pending_replacement": 0, "missing": 0}
    failures: list[str] = []
    for number in range(first, last + 1):
        record = reviews.get(str(number))
        if not record:
            counts["missing"] += 1
            failures.append(f"{number}: missing review")
            continue
        status = str(record.get("status"))
        counts[status] = counts.get(status, 0) + 1
        if status != "approved":
            failures.append(f"{number}: {status}")
            continue
        file_name = str(record.get("file", ""))
        try:
            require_reviewed_source(number, BOOK / file_name)
        except (FileNotFoundError, RuntimeError) as exc:
            failures.append(str(exc))
    print(json.dumps({"range": [first, last], "counts": counts, "failures": failures}, ensure_ascii=False))
    return 0 if not failures or args.allow_pending else 1


if __name__ == "__main__":
    raise SystemExit(main())
