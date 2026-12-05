"""Restore one verified first-occurrence ruby anchor in episodes 35–64.

This is intentionally conservative: it changes only prose inside the first
matching ``p.words`` and refuses pages that already contain ruby or whose
verified expression is not found.  Passage IDs and public URLs are untouched.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "azumakagami"
NOTES = ROOT / "notes/azumakagami"

READINGS = {
 35:("義仲","よしなか"),36:("駿河","するが"),37:("鎌倉","かまくら"),
 38:("箱根権現","はこねごんげん"),39:("松田郷","まつだごう"),40:("黄瀬川","きせがわ"),
 41:("平家","へいけ"),42:("水鳥","みずどり"),43:("義経","よしつね"),44:("飯田家義","いいだいえよし"),
 45:("恩賞","おんしょう"),46:("松田","まつだ"),47:("固瀬河","かたせがわ"),48:("令旨","りょうじ"),
 49:("平氏","へいし"),50:("金砂城","かなさじょう"),51:("金砂城","かなさじょう"),52:("花園城","はなぞのじょう"),
 53:("熊谷直実","くまがいなおざね"),54:("常陸国","ひたちのくに"),55:("武蔵国","むさしのくに"),56:("武蔵国","むさしのくに"),
 57:("寺社","じしゃ"),58:("威光寺","いこうじ"),59:("侍所","さむらいどころ"),60:("武蔵国","むさしのくに"),
 61:("大庭景義","おおばかげよし"),62:("鎧","よろい"),63:("近江","おうみ"),64:("東国","とうごく"),
}


def main():
    catalog_path = NOTES / "discovery.json"
    catalog = json.loads(catalog_path.read_text())
    audit = []
    for number, (base, reading) in READINGS.items():
        name = f"{number:03d}.html"
        path = BOOK / name
        source = path.read_text()
        if "<ruby>" in source:
            audit.append({"episode":number,"status":"already_present"})
            continue
        match = next((m for m in re.finditer(r'<p class="words">.*?</p>', source, re.S) if base in m.group(0)), None)
        if not match:
            raise RuntimeError(f"{name}: verified expression not found: {base}")
        replaced = match.group(0).replace(base, f"<ruby>{base}<rt>{reading}</rt></ruby>", 1)
        updated = source[:match.start()] + replaced + source[match.end():]
        before_ids = re.findall(r'id="(p-\d+)"', source)
        after_ids = re.findall(r'id="(p-\d+)"', updated)
        if before_ids != after_ids:
            raise RuntimeError(f"{name}: passage IDs changed")
        path.write_text(updated)
        catalog[name]["modified"] = "2026-12-06"
        audit.append({"episode":number,"status":"restored","base":base,"reading":reading,"passage_ids_preserved":True})
    catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+"\n")
    (NOTES / "ruby-audit-035-094.json").write_text(json.dumps({"date":"2026-12-06","existing_repair":audit,"new_episodes":"65–94: ruby recorded in each reviewed manuscript"},ensure_ascii=False,indent=2)+"\n")
    print(f"Ruby audit: {len(audit)} existing episodes checked; {sum(x['status']=='restored' for x in audit)} restored.")


if __name__ == "__main__":
    main()
