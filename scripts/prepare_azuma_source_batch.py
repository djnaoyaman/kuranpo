"""Extract a contiguous, non-overlapping source batch from the NIJL CSV."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--first", required=True, type=int)
    parser.add_argument("--last", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    rows = []
    with args.csv.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ident = int(row["ID"])
            if args.first <= ident <= args.last:
                rows.append(
                    {
                        "id": ident,
                        "book": row["冊数名"],
                        "page": int(row["頁数"]),
                        "line": row["行数"],
                        "year": row["和暦"],
                        "date": row["月日情報"],
                        "source": row["本文領域（該当行）"],
                        "reading": row["標準領域（該当行）"],
                        "reading_notes": row["注記領域"],
                        "memo": row["メモ領域"],
                    }
                )

    expected = list(range(args.first, args.last + 1))
    actual = [row["id"] for row in rows]
    if actual != expected:
        raise SystemExit("source IDs are missing or out of order")

    payload = {
        "title": "国文学研究資料館 吾妻鏡 本文データ",
        "url": "https://kokubunken.repo.nii.ac.jp/records/4719",
        "original": "https://kokusho.nijl.ac.jp/biblio/200005040/",
        "manifest": "https://kokusho.nijl.ac.jp/biblio/200005040/manifest",
        "edition": "寛永三年刊 東鑑",
        "encoding": "cp932",
        "field": "本文領域（該当行）",
        "zip_sha256": hashlib.sha256(args.zip.read_bytes()).hexdigest(),
        "license": "https://creativecommons.org/licenses/by-sa/4.0/deed.ja",
        "csv_pages_to_scan": "ceil(page / 2) + 2; odd page at right, even page at left",
        "source_ids": [args.first, args.last],
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
