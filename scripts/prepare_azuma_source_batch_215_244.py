"""Extract official transcription rows for Azuma Kagami episodes 215–244."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = Path("/tmp/azuma.csv")
OUT = ROOT / "notes/azumakagami/sources/batch-215-244.json"

RANGES = {
    215:(2268,2271), 216:(2272,2278), 217:(2279,2283), 218:(2284,2286),
    219:(2287,2288), 220:(2289,2291), 221:(2294,2298), 222:(2299,2313),
    223:(2314,2319), 224:(2320,2328), 225:(2329,2347), 226:(2348,2367),
    227:(2368,2373), 228:(2374,2375), 229:(2376,2383), 230:(2384,2387),
    231:(2388,2393), 232:(2394,2396), 233:(2397,2398), 234:(2399,2403),
    235:(2404,2409), 236:(2410,2412), 237:(2413,2447), 238:(2448,2466),
    239:(2467,2469), 240:(2470,2472), 241:(2473,2479), 242:(2480,2484),
    243:(2485,2490), 244:(2491,2498),
}

def main() -> None:
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    by_id = {int(r["ID"]): r for r in rows}
    selected = []
    for number, (start, end) in RANGES.items():
        for row_id in range(start, end + 1):
            row = by_id[row_id]
            selected.append({
                "id": row_id,
                "book": row["冊数名"],
                "page": int(row["頁数"]),
                "line": row["行数"],
                "year": row["和暦"],
                "date": row["月日情報"],
                "source": row["本文領域（該当行）"],
                "reading": row["標準領域（該当行）"],
                "reading_notes": row["注記領域"],
                "memo": row["メモ領域"],
            })
    for row_id in (2292, 2293):
        row = by_id[row_id]
        selected.append({
            "id": row_id,
            "book": row["冊数名"],
            "page": int(row["頁数"]),
            "line": row["行数"],
            "year": row["和暦"],
            "date": row["月日情報"],
            "source": row["本文領域（該当行）"],
            "reading": row["標準領域（該当行）"],
            "reading_notes": row["注記領域"],
            "memo": row["メモ領域"],
        })
    selected.sort(key=lambda row: row["id"])
    payload = {
        "source": "国文学研究資料館レコード4719・吾妻鏡.zip・CP932 CSV",
        "csv_sha256": hashlib.sha256(CSV_PATH.read_bytes()).hexdigest(),
        "ranges": {str(k): list(v) for k, v in RANGES.items()},
        "volume_front": {"start": 2292, "end": 2293},
        "next_unpublished": {"id": 2499, "date": "寿永三年二月十六日"},
        "rows": selected,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"saved {len(selected)} rows, IDs 2268-2498 including volume front 2292-2293")

if __name__ == "__main__":
    main()
