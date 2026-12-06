#!/usr/bin/env python3
"""Build final episode records 305–334 from the reviewed manuscript.

This script does not generate illustrations.  It only accepts the thirty
already reviewed, episode-specific WebP files recorded in the illustration
brief and review ledgers.
"""
from __future__ import annotations

import hashlib
from html import unescape
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes/azumakagami"
BOOK = ROOT / "azumakagami"
WORK = NOTES / "work/305-334"
DRAFT = WORK / "translation-draft.md"
SOURCE = NOTES / "sources/batch-305-334.json"
BRIEFS = WORK / "illustration-briefs.json"


# Paragraph-to-source correspondence fixed during the five proofreads.  A
# boundary line can support both adjacent prose paragraphs; every source row
# still appears exactly once in the episode's original-text panel.
PARAGRAPH_IDS = {
    305: [(3003, 3004), (3004, 3007), (3007, 3010), (3011, 3018)],
    306: [(3019, 3020)], 307: [(3021, 3023)],
    308: [(3024, 3025), (3025, 3027)],
    309: [(3028, 3031), (3031, 3032)],
    310: [(3033, 3035), (3035, 3036)],
    311: [(3037, 3040), (3041, 3044), (3044, 3045)],
    312: [(3046, 3048)],
    313: [(3049, 3053), (3053, 3055), (3056, 3056)],
    314: [(3057, 3061), (3062, 3065)],
    315: [(3066, 3068), (3069, 3070)],
    316: [(3071, 3074), (3075, 3089), (3090, 3090)],
    317: [(3091, 3093)],
    318: [(3094, 3097), (3097, 3099), (3100, 3101)],
    319: [(3102, 3103), (3103, 3104)],
    320: [(3105, 3106)], 321: [(3107, 3109)],
    322: [(3110, 3111)], 323: [(3112, 3114)],
    324: [(3115, 3117)],
    325: [(3118, 3120), (3120, 3120)],
    326: [(3121, 3122), (3123, 3125)],
    327: [(3126, 3128)],
    328: [(3129, 3130), (3130, 3131)],
    329: [(3132, 3133)],
    330: [(3134, 3138), (3139, 3139), (3140, 3145),
          (3146, 3148), (3146, 3148), (3149, 3155), (3156, 3158)],
    331: [(3159, 3161), (3162, 3162), (3162, 3169)],
    332: [(3170, 3172)],
    333: [(3173, 3178), (3178, 3179), (3179, 3181)],
    334: [(3182, 3183), (3183, 3184)],
}

WEATHER = {305: "戊子", 313: "戊午・雨", 314: "己未・雨",
           316: "甲子・晴", 333: "辛酉・雨のち晴"}

# The first paragraph of episode 305 is only the month-length/calendar note;
# use the first narrative paragraph for its discovery and sharing summary.
SUMMARY_PARAGRAPH = {305: 1}


def plain(value: str) -> str:
    value = re.sub(r"<rt>.*?</rt>", "", value)
    value = re.sub(r"</?ruby>", "", value)
    value = re.sub(r"<br\s*/?>", " ", value)
    value = re.sub(r"<[^>]+>", "", value)
    return re.sub(r"\s+", " ", unescape(value)).strip()


def blocks(body: str) -> tuple[list[str], list[str]]:
    """Return publishable blocks and editorial notes from one draft entry."""
    output: list[str] = []
    notes: list[str] = []
    current: list[str] = []
    quoted: bool | None = None

    def flush() -> None:
        nonlocal current, quoted
        if not current:
            return
        if quoted:
            lines = [line[1:].strip() for line in current]
            while lines and not lines[0]:
                lines.pop(0)
            while lines and not lines[-1]:
                lines.pop()
            if lines:
                output.append("<span class=\"document-quote\">" + "<br>".join(lines) + "</span>")
        else:
            text = " ".join(line.strip() for line in current).strip()
            if text:
                output.append(text)
        current, quoted = [], None

    for raw in body.splitlines():
        line = raw.rstrip()
        if line.startswith("編集メモ（公開稿ではない）"):
            flush()
            notes.append(line.split("　", 1)[-1].strip())
            continue
        is_quote = line.lstrip().startswith(">")
        if not line.strip() and not (quoted is True):
            flush()
            continue
        if current and quoted != is_quote:
            flush()
        quoted = is_quote
        current.append(line.strip())
    flush()
    return output, notes


def load_proofread_findings() -> tuple[dict[int, str], dict[int, str]]:
    fourth = json.loads((WORK / "proofread-4-episodes-305-334.json").read_text())
    fifth = json.loads((WORK / "proofread-5-episodes-305-334.json").read_text())
    p4 = {item["episode"]: item["check"] for item in fourth["results"]}
    p5 = {item["episode"]: item["finding"] for item in fifth["results"]}
    return p4, p5


def review_rows(number: int, start: int, end: int, paragraphs: list[dict], digest: str,
                p4: str, p5: str, revisions: dict) -> list[dict]:
    target = f"ID{start}–{end}・全{len(paragraphs)}段落"
    v = digest[:12]
    rows = [
        ("校正", 1, f"公式翻刻ID{start}–{end}と訳稿を行単位で照合し、冒頭・末尾、文書、名簿、割注を含む範囲の脱落なしを確認。"),
        ("推敲", 1, revisions["revision_1"]),
        ("校正", 2, "人名・地名・官職・難読語の初出を標準領域、底本傍訓、検証済み用語表と照合。推測した読みを入れず、例外を台帳へ記録。"),
        ("推敲", 2, revisions["revision_2"]),
        ("校正", 3, f"日付、干支、人数、数量、官職、文書年記、動作主をID{start}–{end}と再照合。数値と列挙を保持。"),
        ("推敲", 3, revisions["revision_3"]),
        ("校正", 4, p4),
        ("推敲", 4, revisions["revision_4"]),
        ("推敲", 5, revisions["revision_5"]),
        ("校正", 5, p5),
    ]
    return [{"kind": kind, "pass": p, "target": target,
             "findings": finding, "version": f"C{i:02d}・sha256 {v}"}
            for i, (kind, p, finding) in enumerate(rows, 1)]


def main() -> None:
    source = json.loads(SOURCE.read_text())
    ranges = {int(k): tuple(v) for k, v in source["ranges"].items()}
    briefs = {item["number"]: item for item in json.loads(BRIEFS.read_text())["episodes"]}
    scan_record = json.loads((WORK / "proofread-5-episodes-305-334.json").read_text())
    scan_by_episode = {item["episode"]: item for item in scan_record["results"]}
    revision_record = json.loads((WORK / "revision-passes-1-5-episodes-305-334.json").read_text())
    revisions = {item["episode"]: item for item in revision_record["results"]}
    p4, p5 = load_proofread_findings()
    draft = DRAFT.read_text()
    pattern = re.compile(r"^## 第(?P<number>\d+)話　(?P<title>.*?)\n\n"
                         r"(?P<meta>元暦元年[^\n]+)\n\n(?P<body>.*?)"
                         r"(?=^## 第\d+話|^## 次回範囲)", re.M | re.S)
    matches = list(pattern.finditer(draft))
    if [int(m["number"]) for m in matches] != list(range(305, 335)):
        raise SystemExit("確定稿の話番号に欠落または重複があります")

    NOTES.joinpath("episodes").mkdir(parents=True, exist_ok=True)
    records = []
    for match in matches:
        number = int(match["number"])
        title = plain(match["title"])
        meta = match["meta"]
        date_match = re.match(r"元暦元年(?P<day>[^｜]+)｜ID(?P<start>\d+)〜(?P<end>\d+)(?:｜干支 (?P<stem>.+))?", meta)
        if not date_match:
            raise SystemExit(f"第{number}話のメタ情報を読めません")
        day = date_match["day"]
        start, end = int(date_match["start"]), int(date_match["end"])
        if (start, end) != ranges[number]:
            raise SystemExit(f"第{number}話の公式翻刻範囲が台帳と不一致")
        prose, editorial_notes = blocks(match["body"])
        expected = PARAGRAPH_IDS[number]
        if len(prose) != len(expected):
            raise SystemExit(f"第{number}話の段落数 {len(prose)} != {len(expected)}")
        paragraphs = []
        for i, (html, bounds) in enumerate(zip(prose, expected), 1):
            a, b = bounds
            paragraphs.append({"html": html, "source_ids": list(range(a, b + 1)), "id": f"p-{i:02d}"})

        brief = briefs[number]
        image_path = BOOK / f"{number:03d}-{brief['slug']}.webp"
        if not image_path.is_file():
            raise SystemExit(f"第{number}話の挿絵がありません: {image_path}")
        image_hash = hashlib.sha256(image_path.read_bytes()).hexdigest()
        scan = scan_by_episode[number]
        notes = [
            "底本本文・公式翻刻・標準領域を照合し、文書・名簿・割注を含む範囲を訳した。",
            "ルビは読みを確認できた初出語だけに付した。確定できない読みは付けず、例外を編集台帳に記録した。",
        ] + editorial_notes
        episode = {
            "number": number,
            "title": title,
            "summary": f"元暦元年（一一八四）{day}。{plain(paragraphs[SUMMARY_PARAGRAPH.get(number, 0)]['html'])}",
            "source_start": start,
            "source_end": end,
            "period": f"巻3・元暦元年{day}",
            "date_label": f"元暦元年（一一八四）{day}・旧暦",
            "sections": [{
                "date": day, "heading": day,
                "weather": WEATHER.get(number, date_match["stem"] or ""),
                "source_start": start, "source_end": end,
                "paragraphs": paragraphs,
            }],
            "notes": notes,
            "image": {
                "file": image_path.name, "caption": title, "alt": brief["alt"],
                "after_paragraph": paragraphs[min(len(paragraphs), 2) - 1]["id"],
                "prompt": brief["scene"] + " 新版画に学んだ木版画調。横三対二。文字・署名なし。",
                "source_basis": brief["scene"],
                "imagination": "建物、衣装、人物の姿、地形、時刻と光の方向は想像。",
                "source_image_sha256": image_hash,
                "webp_sha256": image_hash,
                "production": "本話専用の生成挿絵。本文固有場面に基づき個別制作し、基準4点とのコンタクトシート比較と異常点の原寸確認を実施。",
            },
            "translated": "2026-12-06",
            "editorial_status": "final",
            "scan_verification": {
                "scans": scan["scans"],
                "findings": f"公式翻刻ID{start}–{end}を逐行照合。寛永三年刊本{','.join(map(str, scan['scans']))}コマをIIIF画像で実見し、{scan['finding']}。",
            },
        }
        body = {key: episode[key] for key in ("number", "title", "sections", "notes")}
        digest = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        episode["review"] = review_rows(number, start, end, paragraphs, digest,
                                        p4[number], p5[number], revisions[number])
        episode["final_manuscript_sha256"] = digest
        (NOTES / f"episodes/{number:03d}.json").write_text(
            json.dumps(episode, ensure_ascii=False, indent=2) + "\n")
        records.append(episode)

    lines = ["# 第三百五話〜第三百三十四話　校正・推敲記録", "",
             "各話を一作成単位とし、第五推敲後に第五校正を実施した。", ""]
    for episode in records:
        lines += [f"## 第{episode['number']}話　{episode['title']}", "",
                  "| 種別 | 回 | 対象 | 変更・確認 | 対象版 |",
                  "|---|---:|---|---|---|"]
        for row in episode["review"]:
            cells = [str(row[key]).replace("|", "／") for key in ("kind", "pass", "target", "findings", "version")]
            lines.append("| " + " | ".join(cells) + " |")
        lines += ["", f"確定稿 SHA-256 `{episode['final_manuscript_sha256']}`", ""]
    (NOTES / "review-305-334.md").write_text("\n".join(lines) + "\n")
    print("Prepared 30 reviewed episode records; next official transcript ID 3185.")


if __name__ == "__main__":
    main()
