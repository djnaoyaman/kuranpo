"""Extract the immutable official-source slice for Azumakagami 305–334."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = Path("/tmp/azuma.csv")
OUTPUT = ROOT / "notes/azumakagami/sources/batch-305-334.json"

RANGES = {
    305: (3003, 3018), 306: (3019, 3020), 307: (3021, 3023),
    308: (3024, 3027), 309: (3028, 3032), 310: (3033, 3036),
    311: (3037, 3045), 312: (3046, 3048), 313: (3049, 3056),
    314: (3057, 3065), 315: (3066, 3070), 316: (3071, 3090),
    317: (3091, 3093), 318: (3094, 3101), 319: (3102, 3104),
    320: (3105, 3106), 321: (3107, 3109), 322: (3110, 3111),
    323: (3112, 3114), 324: (3115, 3117), 325: (3118, 3120),
    326: (3121, 3125), 327: (3126, 3128), 328: (3129, 3131),
    329: (3132, 3133), 330: (3134, 3158), 331: (3159, 3169),
    332: (3170, 3172), 333: (3173, 3181), 334: (3182, 3184),
}


def main() -> None:
    expected = set(range(3003, 3185))
    mapped = {ident for start, end in RANGES.values() for ident in range(start, end + 1)}
    if mapped != expected:
        raise SystemExit(f"range mismatch missing={sorted(expected-mapped)} extra={sorted(mapped-expected)}")

    with CSV_PATH.open(encoding="utf-8-sig", newline="") as handle:
        source = list(csv.DictReader(handle))
    by_id = {int(row["ID"]): row for row in source}
    missing = sorted(expected - set(by_id))
    if missing:
        raise SystemExit(f"official rows missing: {missing}")

    rows = []
    for ident in sorted(expected):
        row = by_id[ident]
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

    payload = {
        "source": "国文学研究資料館レコード4719・吾妻鏡.zip・CP932 CSV",
        "csv_sha256": hashlib.sha256(CSV_PATH.read_bytes()).hexdigest(),
        "ranges": {str(number): list(bounds) for number, bounds in RANGES.items()},
        "next_unpublished": {"id": 3185, "date": "元暦元年十月十五日"},
        "rows": rows,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} official rows for {len(RANGES)} episodes to {OUTPUT}")


if __name__ == "__main__":
    main()
