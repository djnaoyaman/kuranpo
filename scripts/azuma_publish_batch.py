"""Render reviewed episode manuscripts without changing the shared reading UI.

Source rows are official transcription lines. A split within one source line is
recorded with character offsets, so adjacent episodes cannot omit or repeat it.
The regular azuma_discovery generator remains responsible for public metadata.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date
import hashlib
from html import escape
import json
import math
from pathlib import Path
import re

from PIL import Image

from azuma_hosted_assets import load_release_assets, parse_hosted_images

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes/azumakagami"
BOOK = ROOT / "azumakagami"
NIJL = "https://kokusho.nijl.ac.jp/biblio/200005040/"
TEXT = "https://kokubunken.repo.nii.ac.jp/records/4719"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def japanese_number(n):
    digits = "〇一二三四五六七八九"
    if n < 10:
        return digits[n]
    if n < 100:
        tens, units = divmod(n, 10)
        return (digits[tens] if tens > 1 else "") + "十" + (digits[units] if units else "")
    return str(n)


def volume_info(e):
    """Return the volume label and year already fixed in the manuscript."""
    match = re.match(r"巻(\d+)・(治承[四五]年|養和[元二]年|寿永[元三]年|元暦[元二]年|文治[元二三四五六]年|建久(?:[元二三四五六]|十)年|正治[元二三]年|建仁[元二三四]年|元久[元二]年)", e["period"])
    need(match is not None, f'{e["number"]:03d} 巻・年の表記が不正')
    volume = int(match.group(1))
    era = match.group(2)
    if era == "治承四年":
        year = "1180"
    elif era in ("治承五年", "養和元年"):
        year = "1181"
    elif era == "寿永元年":
        year = "1182"
    elif era == "元暦二年":
        year = "1185"
    elif era == "建久元年":
        year = "1190"
    elif era == "建久二年":
        year = "1191"
    elif era == "建久三年":
        year = "1192"
    elif era == "建久四年":
        year = "1193"
    elif era == "建久五年":
        year = "1194"
    elif era == "建久六年":
        year = "1195"
    elif era in {"建久十年", "正治元年"}:
        year = "1199"
    elif era == "正治二年":
        year = "1200"
    elif era == "正治三年":
        year = "1201"
    elif era.startswith("建仁"):
        year = str(1201 + "元二三四".index(era[2]))
    elif era.startswith("元久"):
        year = str(1204 + "元二".index(era[2]))
    elif era.startswith("文治"):
        year = str(1185 + "元二三四五六".index(era[2]))
    else:
        year = "1184"
    return volume, era, year


def scan_number(row):
    """Map a volume-local printed page to the public IIIF canvas number."""
    offsets = {"1": 2, "2": 62}
    book = str(row["book"])
    scan = row.get("verified_scan")
    if book in offsets and scan is None:
        return math.ceil(int(row["page"]) / 2) + offsets[book]
    need(type(scan) is int and scan > 0, f"ID{row['id']} の底本コマが未照合")
    return scan


@dataclass(frozen=True)
class VolumeFront:
    volume: int
    era: str
    source_ids: tuple[int, ...]
    scans: tuple[int, ...]
    first_body_scan: int | None = None

    @property
    def label(self):
        return f"巻{japanese_number(self.volume)}"

    @property
    def image_file(self):
        return f"vol-{self.volume:02d}.webp"


# 書誌200005040、公式翻刻ID4484–4487。巻四末題は198コマ右、
# 巻五扉二行と日条冒頭は198コマ左。
# 照合台帳SHA-256 35a6f6c2c6dc2cac747a677ba6da7fe30f7900b055f2a72e727e746d464c4fd6
VOLUME_TRANSITION_SCANS: tuple[int, int, int, int] | None = (198, 198, 198, 198)
VOLUME_FOUR_END = 4484
VOLUME_FIVE_START = 4487

# 書誌200005040、公式翻刻ID5154–5157。巻五末題は226コマ右、
# 巻六扉二行と日条冒頭は229コマ左。227–228コマには本文なし。
VOLUME_SIX_TRANSITION_SCANS = (226, 229, 229, 229)
VOLUME_FIVE_END = 5154
VOLUME_SIX_START = 5157
# 書誌200005040。巻六末題6699は293コマ左、巻七扉6700–6701と
# 巻七の日条先頭6702は297コマ左。巻境の間の葉は日条に数えない。
VOLUME_SEVEN_TRANSITION_SCANS = (293, 297, 297, 297)
VOLUME_SIX_END = 6699
VOLUME_SEVEN_START = 6702
# 書誌200005040。巻七末題7668は337コマ左、巻八扉と年号7669–7670と
# 巻八の日条先頭7671は338コマ左。
VOLUME_EIGHT_TRANSITION_SCANS = (337, 338, 338, 338)
VOLUME_SEVEN_END = 7668
VOLUME_EIGHT_START = 7671
# 書誌200005040。巻八末題8511は373コマ左、巻九扉8512–8513と
# 巻九の日条先頭8514は377コマ左。見返し・表紙は話数外。
VOLUME_NINE_TRANSITION_SCANS = (373, 377, 377, 377)
VOLUME_EIGHT_END = 8511
VOLUME_NINE_START = 8514
# 書誌200005040。巻九末題9987は439コマ右。巻十扉9988–9989と
# 日条の月見出し9990は442コマ左。巻境の葉は日条に含めない。
VOLUME_TEN_TRANSITION_SCANS = (439, 442, 442, 442)
VOLUME_NINE_END = 9987
VOLUME_TEN_START = 9990
# 書誌200005040。巻十尾題11523は506コマ右。巻十一扉11524–11525と
# 日条の月見出し11526は509コマ左。507–508コマには日条なし。
VOLUME_ELEVEN_TRANSITION_SCANS = (506, 509, 509, 509)
VOLUME_TEN_END = 11523
VOLUME_ELEVEN_START = 11526
# 書誌200005040。543コマ右68頁7列の尾題を経て、
# 左69頁1–2列の巻題・年記、3列の正月大、4列の元日本文へ続く。
VOLUME_TWELVE_TRANSITION_SCANS = (543, 543, 543, 543)
VOLUME_ELEVEN_END = 12331
VOLUME_TWELVE_START = 12334
# 書誌200005040。巻十二末題12928は568コマ右118頁12列。
# 巻十三巻題・年記12929–12930と正月小12931・日条本文12932は571コマ左1頁。
VOLUME_THIRTEEN_TRANSITION_SCANS = (568, 571, 571, 571)
VOLUME_TWELVE_END = 12928
VOLUME_THIRTEEN_START = 12931
# 書誌200005040。巻十三末題13561は597コマ左53頁12列。
# 巻十四の巻題・年記13562–13563と正月大13564・日条本文13565は598コマ左54頁。
VOLUME_FOURTEEN_TRANSITION_SCANS = (597, 598, 598, 598)
VOLUME_THIRTEEN_END = 13561
VOLUME_FOURTEEN_START = 13564
# 底本200005040、巻十四末題は622コマ右101頁8列。巻十五巻頭は625コマ左1頁。
VOLUME_FIFTEEN_TRANSITION_SCANS = (622, 625, 625, 625)
VOLUME_FOURTEEN_END = 14130
VOLUME_FIFTEEN_START = 14133
# 冊十の657右64頁7列から659右68頁1列。巻十六の巻頭36列は独立。
VOLUME_FIFTEEN_END = 14891
VOLUME_SIXTEEN_START = 14928
VOLUME_SIXTEEN_OPENING_IDS = tuple(range(14892, 14928))
VOLUME_SIXTEEN_OPENING_SCANS = (657,) * 12 + (658,) * 24
VOLUME_SIXTEEN_TRANSITION_SCANS = (657, 657, 658, 659)
# 書誌200005040。15713〜15718は刊本にない文覚書状の比較欄。
VOLUME_SIXTEEN_BODY_END = 15712
VOLUME_SIXTEEN_END = 15719
VOLUME_SEVENTEEN_START = 15722
VOLUME_SIXTEEN_COMPARISON_IDS = tuple(range(15713, 15719))
VOLUME_SEVENTEEN_TRANSITION_SCANS = (691, 695, 695, 695)
VOLUME_SEVENTEEN_END = 16491
VOLUME_EIGHTEEN_START = 16524
VOLUME_EIGHTEEN_OPENING_IDS = tuple(range(16492, 16524))
VOLUME_EIGHTEEN_OPENING_SCANS = (728,) * 12 + (729,) * 20
VOLUME_EIGHTEEN_TRANSITION_SCANS = (727, 728, 729, 729)
VOLUME_ENDS = {4: VOLUME_FOUR_END, 5: VOLUME_FIVE_END, 6: VOLUME_SIX_END, 7: VOLUME_SEVEN_END, 8: VOLUME_EIGHT_END, 9: VOLUME_NINE_END, 10: VOLUME_TEN_END, 11: VOLUME_ELEVEN_END, 12: VOLUME_TWELVE_END, 13: VOLUME_THIRTEEN_END, 14: VOLUME_FOURTEEN_END, 15: VOLUME_FIFTEEN_END, 16: VOLUME_SIXTEEN_END, 17: VOLUME_SEVENTEEN_END}
VOLUME_STARTS = {
    5: (VOLUME_FIVE_START, "文治元年"),
    6: (VOLUME_SIX_START, "文治二年"),
    7: (VOLUME_SEVEN_START, "文治三年"),
    8: (VOLUME_EIGHT_START, "文治四年"),
    9: (VOLUME_NINE_START, "文治五年"),
    10: (VOLUME_TEN_START, "文治六年"),
    11: (VOLUME_ELEVEN_START, "建久二年"),
    12: (VOLUME_TWELVE_START, "建久三年"),
    13: (VOLUME_THIRTEEN_START, "建久四年"),
    14: (VOLUME_FOURTEEN_START, "建久五年"),
    15: (VOLUME_FIFTEEN_START, "建久六年"),
    16: (VOLUME_SIXTEEN_START, "建久十年"),
    17: (VOLUME_SEVENTEEN_START, "正治三年"),
    18: (VOLUME_EIGHTEEN_START, "建仁三年"),
}


def transition_scans(volume):
    label = f"巻{japanese_number(volume)}"
    scans = {
        5: VOLUME_TRANSITION_SCANS,
        6: VOLUME_SIX_TRANSITION_SCANS,
        7: VOLUME_SEVEN_TRANSITION_SCANS,
        8: VOLUME_EIGHT_TRANSITION_SCANS,
        9: VOLUME_NINE_TRANSITION_SCANS,
        10: VOLUME_TEN_TRANSITION_SCANS,
        11: VOLUME_ELEVEN_TRANSITION_SCANS,
        12: VOLUME_TWELVE_TRANSITION_SCANS,
        13: VOLUME_THIRTEEN_TRANSITION_SCANS,
        14: VOLUME_FOURTEEN_TRANSITION_SCANS,
        15: VOLUME_FIFTEEN_TRANSITION_SCANS,
        16: VOLUME_SIXTEEN_TRANSITION_SCANS,
        17: VOLUME_SEVENTEEN_TRANSITION_SCANS,
        18: VOLUME_EIGHTEEN_TRANSITION_SCANS,
    }[volume]
    need(scans is not None, f"{label}の扉と日条開始の底本コマが未照合")
    return scans


def volume_front_spec(episode):
    source_start = episode["source_start"]
    if source_start == 3363:
        return VolumeFront(4, "元暦二年", (3361, 3362), (151, 151))
    volume, manuscript_era, _ = volume_info(episode)
    for target, (start, _era) in VOLUME_STARTS.items():
        need(source_start != start or volume == target, f"ID{start}は巻{japanese_number(target)}の日条開始")
    if volume not in VOLUME_STARTS:
        return None
    start, era = VOLUME_STARTS[volume]
    label = f"巻{japanese_number(volume)}"
    _end, front_a, front_b, body = transition_scans(volume)
    need(source_start >= start, f"{label}の巻扉は日条に含めない")
    if volume == 5 or source_start == start:
        need(manuscript_era == era, f"{label}の日条年記は{era}")
    if source_start == start:
        if volume == 16:
            return VolumeFront(volume, era, VOLUME_SIXTEEN_OPENING_IDS, VOLUME_SIXTEEN_OPENING_SCANS, body)
        if volume == 18:
            return VolumeFront(volume, era, VOLUME_EIGHTEEN_OPENING_IDS, VOLUME_EIGHTEEN_OPENING_SCANS, body)
        return VolumeFront(volume, era, (start - 2, start - 1), (front_a, front_b), body)
    return None


def volume_end_spec(episode):
    volume, era, _ = volume_info(episode)
    source_end = episode["source_end"]
    if volume in VOLUME_ENDS:
        need(source_end < VOLUME_ENDS[volume], f"巻{japanese_number(volume)}の末題は日条に含めない")
    if volume == 16:
        need(source_end <= VOLUME_SIXTEEN_BODY_END, "巻十六の比較欄は日条に含めない")
    for ending_volume, source_id in VOLUME_ENDS.items():
        body_end = VOLUME_SIXTEEN_BODY_END if ending_volume == 16 else source_id - 1
        if source_end == body_end:
            label = f"巻{japanese_number(ending_volume)}"
            need(volume == ending_volume, f"ID{source_id}は{label}の末題")
            if source_id == VOLUME_ELEVEN_END:
                need(era == "建久二年", "巻十一最終日条は建久二年閏十二月")
            if source_id == VOLUME_TWELVE_END:
                need(era == "建久三年", "巻十二最終日条は建久三年十二月")
            if source_id == VOLUME_THIRTEEN_END:
                need(era == "建久四年", "巻十三最終日条は建久四年十二月")
            if source_id == VOLUME_FOURTEEN_END:
                need(era == "建久五年", "巻十四最終日条は建久五年十二月")
            if source_id == VOLUME_FIFTEEN_END:
                need(era == "建久六年", "巻十五最終日条は建久六年十二月")
            if source_id == VOLUME_SIXTEEN_END:
                need(era == "正治二年", "巻十六最終日条は正治二年十二月")
            if source_id == VOLUME_SEVENTEEN_END:
                need(era == "建仁三年", "巻十七最終日条の年記は建仁三年")
            return source_id, label, transition_scans(ending_volume + 1)[0]
    return None


def paratext_original(line):
    source = line["source"]
    if line.get("id") in (VOLUME_EIGHT_END, VOLUME_NINE_START - 2):
        printed = line.get("printed_reading")
        need(printed == source.replace("巻", "卷") and printed != source, "巻八末題・巻九巻題の底本字形が未照合")
        source = printed
    if line.get("id") == VOLUME_NINE_END:
        printed = line.get("printed_reading")
        need(source == "新刊吾妻鏡巻第九" and printed == "新刊吾妻鏡卷第九", "巻九末題の底本字形が未照合")
        source = printed
    if line.get("id") == VOLUME_TEN_START - 2:
        need(source == "新刊吾妻鏡卷第十", "巻十巻題の底本字形が未照合")
    volume_titles = {VOLUME_TEN_END: "新刊吾妻鏡巻第十", VOLUME_ELEVEN_START - 2: "新刊吾妻鏡巻第十一"}
    title = volume_titles.get(line.get("id"))
    if title is not None:
        printed = line.get("printed_reading")
        need(source == title and printed == title.replace("巻", "卷"), "巻十尾題・巻十一巻題の底本字形が未照合")
        source = printed
    if line.get("id") == VOLUME_ELEVEN_START - 1:
        need(source == "△建久二年△辛亥", "巻十一の年記が未照合")
    volume_twelve_titles = {VOLUME_ELEVEN_END: "新刊吾妻鏡巻第十一",
                            VOLUME_TWELVE_START - 2: "新刊吾妻鏡巻第十二"}
    title = volume_twelve_titles.get(line.get("id"))
    if title is not None:
        printed = line.get("printed_reading")
        need(source == title and printed == title.replace("巻", "卷"), "巻十一尾題・巻十二巻題の底本字形が未照合")
        source = printed
    if line.get("id") == VOLUME_TWELVE_START - 1:
        need(source == "△建久三年壬子", "巻十二の年記が未照合")
    volume_thirteen_titles = {VOLUME_TWELVE_END: "新刊吾妻鏡卷第十二",
                              VOLUME_THIRTEEN_START - 2: "新刊吾妻鏡巻第十三"}
    title = volume_thirteen_titles.get(line.get("id"))
    if title is not None:
        need(source == title and line.get("printed_reading", source) == title,
             "巻十二末題・巻十三巻題の底本字形が未照合")
    if line.get("id") == VOLUME_THIRTEEN_START - 1:
        need(source == "△建久四年癸丑", "巻十三の年記が未照合")
    volume_fourteen_titles = {
        VOLUME_THIRTEEN_END: "新刊吾妻鏡卷第十三",
        VOLUME_FOURTEEN_START - 2: "新刊吾妻鏡卷第十四",
    }
    title = volume_fourteen_titles.get(line.get("id"))
    if title is not None:
        need(source == title and line.get("printed_reading", source) == title,
             "巻十三末題・巻十四巻題の底本字形が未照合")
    if line.get("id") == VOLUME_FOURTEEN_START - 1:
        need(source == "△建久五年甲寅", "巻十四の年記が未照合")
    volume_fifteen_titles = {
        VOLUME_FOURTEEN_END: "新刊吾妻鏡卷第十四",
        VOLUME_FIFTEEN_START - 2: "新刊吾妻鏡巻第十五",
    }
    title = volume_fifteen_titles.get(line.get("id"))
    if title is not None:
        need(source == title and line.get("printed_reading", source) == title,
             "巻十四末題・巻十五巻題の底本字形が未照合")
    if line.get("id") == VOLUME_FIFTEEN_START - 1:
        need(source == "△建久六年乙卯", "巻十五の年記が未照合")
    if line.get("id") in (VOLUME_FIFTEEN_END, VOLUME_SIXTEEN_OPENING_IDS[0]):
        title = "新刊吾妻鏡巻第十五" if line["id"] == VOLUME_FIFTEEN_END else "新刊吾妻鏡巻第十六"
        printed = line.get("printed_reading")
        need(source == title and printed == title.replace("巻", "卷"), "巻十五末題・巻十六巻題の底本字形が未照合")
        source = printed
    volume_seventeen_titles = {
        VOLUME_SIXTEEN_END: "新刊吾妻鏡巻第十六",
        VOLUME_SEVENTEEN_START - 2: "新刊吾妻鏡巻第十七",
    }
    title = volume_seventeen_titles.get(line.get("id"))
    if title is not None:
        printed = line.get("printed_reading")
        need(source == title and printed == title.replace("巻", "卷"),
             "巻十六末題・巻十七巻題の底本字形が未照合")
        source = printed
    if line.get("id") == VOLUME_SEVENTEEN_START - 1:
        need(source == "△正治三年辛酉〈二月十三日爲建仁元年〉", "巻十七の年記が未照合")
    if line.get("id") in (VOLUME_SEVENTEEN_END, VOLUME_EIGHTEEN_OPENING_IDS[0]):
        expected = "新刊吾妻鏡卷第十七" if line["id"] == VOLUME_SEVENTEEN_END else "新刊吾妻鏡巻第十八"
        need(line.get("printed_reading") == expected, "巻十七の末題・巻十八の巻題の字形が未照合")
        source = expected
    return source.replace("△", "　")


def episode_title(e):
    return "第" + japanese_number(e["number"]) + "話　" + e["title"]


def manuscript_hash(e):
    body = {k: e[k] for k in ("number", "title", "sections", "notes")}
    for key in ("title_html", "date_label_html"):
        if key in e:
            body[key] = e[key]
    for key in ("volume_front", "volume_end"):
        if key in e:
            body[key] = e[key]
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def segment_rows(section, rows):
    slices = {int(x["id"]): x for x in section.get("source_slices", [])}
    result = []
    for ident in range(section["source_start"], section["source_end"] + 1):
        text = rows[ident]["source"]
        part = slices.get(ident, {})
        a, b = part.get("start", 0), part.get("end", len(text))
        need(0 <= a < b <= len(text), f"ID{ident} の原文分割が不正")
        result.append((ident, a, b, text[a:b]))
    return result


VOLUME_SEVENTEEN_YEAR_HEADINGS = {
    1908: (16001, 707, "△建仁二年壬戌", "建仁二年", "壬戌", "みずのえいぬ"),
    1964: (16227, 716, "△建仁三年癸亥", "建仁三年", "癸亥", "みずのとい"),
}


def volume_seventeen_year_heading(episode, rows):
    spec = VOLUME_SEVENTEEN_YEAR_HEADINGS.get(episode["number"])
    if spec is None:
        return None
    source_id, canvas, source, era, _, _ = spec
    heading = rows.get(source_id, {})
    need(episode["source_start"] == source_id + 1 and episode["sections"][0]["source_start"] == source_id + 1
         and volume_info(episode)[:2] == (17, era) and heading.get("source") == source
         and heading.get("kind") == "year_heading" and heading.get("standalone_paratext") is True
         and str(heading.get("book")) == "11" and scan_number(heading) == canvas,
         f"巻十七の{era}年記の底本・位置が不一致")
    return spec


def volume_eighteen_year_heading(episode, rows):
    if episode["number"] != 2049:
        return None
    ident = 16684
    heading = rows.get(ident, {})
    need(episode["source_start"] == ident + 1 and episode["sections"][0]["source_start"] == ident + 1
         and volume_info(episode)[:2] == (18, "建仁四年")
         and heading.get("source") == "△建仁四年甲子正月廿日、爲元久元年"
         and heading.get("standard") == "△建仁四年甲子二月二十日、元久元年トス"
         and heading.get("kind") == "year_heading_and_era_change_note" and heading.get("standalone_paratext") is True
         and str(heading.get("book")) == "11" and scan_number(heading) == 736
         and (heading.get("side"), heading.get("page"), heading.get("line")) == ("left", 83, 1),
         "巻十八の建仁四年年記の底本・位置が不一致")
    return heading


def validate(episodes, rows, first, last):
    need([e["number"] for e in episodes] == list(range(first, last + 1)), "話番号に欠落または重複")
    covered = Counter()
    separate_rows = set()
    summaries, images, titles = [], [], []
    for e in episodes:
        tag = f'{e["number"]:03d}'
        need(e["sections"], tag + " 本文が空")
        prose = "".join(p["html"] for s in e["sections"] for p in s["paragraphs"])
        need("<ruby>" in prose and "<rt>" in prose, tag + " 本文の検証済みルビが未実装")
        names = [p["id"] for s in e["sections"] for p in s["paragraphs"]]
        need(names and len(names) == len(set(names)), tag + " 段落IDが重複")
        need(all(re.fullmatch(r"p-\d+", name) for name in names), tag + " 段落IDの形式")
        need(e["image"]["after_paragraph"] in names, tag + " 挿絵の掲載位置")
        need((BOOK / e["image"]["file"]).is_file(), tag + " 専用挿絵が未入稿")
        with Image.open(BOOK / e["image"]["file"]) as im:
            need(im.format == "WEBP" and min(im.size) >= 600, tag + " 挿絵の形式・解像度")
        spec = volume_front_spec(e)
        if spec is not None:
            front = e.get("volume_front", {})
            need(front.get("source_ids") == list(spec.source_ids), f"{spec.label}巻頭の収録が必要")
            need(all(front.get(key, "").strip() for key in ("translation", "caption", "alt", "review_evidence")),
                 f"{spec.label}扉の訳文・挿絵・審査根拠が必要")
            need("p-00" not in names, f"{spec.label}扉の段落IDが本文と重複")
            cover = BOOK / spec.image_file
            need(e["image"]["file"] != spec.image_file and cover.is_file()
                 and hashlib.sha256(cover.read_bytes()).hexdigest() == front.get("approved_sha256"),
                 f"{spec.label}扉の承認済み専用挿絵が必要")
            with Image.open(cover) as cover_image:
                need(cover_image.format == "WEBP" and min(cover_image.size) >= 600,
                     f"{spec.label}扉の挿絵の形式・解像度")
            need(all(ident in rows for ident in spec.source_ids)
                 and tuple(scan_number(rows[i]) for i in spec.source_ids) == spec.scans,
                 f"{spec.label}巻頭の底本コマが不一致")
            if spec.first_body_scan is not None:
                need(scan_number(rows[e["source_start"]]) == spec.first_body_scan,
                     f"{spec.label}日条開始の底本コマが不一致")
            if spec.volume == 16:
                opening = front.get("opening_parts", [])
                expected = ("土御門院", "基通", "良経", "袖書の対象期間", "年記", "月見出し", "頼家の誕生と家系")
                need(tuple(part.get("heading") for part in opening) == expected
                     and all(part.get("translation", "").strip() for part in opening),
                     "巻十六袖書・年記・月見出し・頼家誕生記の別掲が必要")
            separate_rows.update(spec.source_ids)
        else:
            need("volume_front" not in e, "巻扉を同じ巻の初話に登録してください")
        end_spec = volume_end_spec(e)
        if end_spec is not None:
            source_id, label, canvas = end_spec
            end = e.get("volume_end", {})
            need(end.get("source_id") == source_id
                 and all(end.get(key, "").strip() for key in ("translation", "review_evidence")),
                 f"{label}末題の訳・審査根拠と翻刻ID{source_id}が必要")
            need(source_id in rows and scan_number(rows[source_id]) == canvas,
                 f"{label}末題の底本コマが不一致")
            separate_rows.add(source_id)
        else:
            need("volume_end" not in e, "末題を巻の最終話に登録してください")
        if e["number"] == 1789:
            heading = rows.get(15252, {})
            need(e["source_start"] == 15253 and heading.get("source") == "正治二年庚申"
                 and heading.get("kind") == "year_heading" and heading.get("standalone_paratext") is True
                 and heading.get("year_translation") == "正治二年、庚申。"
                 and scan_number(heading) == 672, "巻十六の正治二年年記の底本・位置が不一致")
            separate_rows.add(15252)
        seventeenth_year = volume_seventeen_year_heading(e, rows)
        if seventeenth_year is not None:
            separate_rows.add(seventeenth_year[0])
        eighteenth_year = volume_eighteen_year_heading(e, rows)
        if eighteenth_year is not None:
            separate_rows.add(eighteenth_year["id"])
        review = e["review"]
        for kind in ("校正", "推敲"):
            need(sorted(r["pass"] for r in review if r["kind"] == kind) == [1, 2, 3, 4, 5], tag + " 十回の編集記録")
        p5 = next(i for i, r in enumerate(review) if r["kind"] == "推敲" and r["pass"] == 5)
        c5 = next(i for i, r in enumerate(review) if r["kind"] == "校正" and r["pass"] == 5)
        need(p5 < c5, tag + " 最終推敲後の最終校正")
        need(all(r.get("findings", "").strip() and r.get("target", "").strip() for r in review), tag + " 具体的な編集記録")
        scan = e.get("scan_verification", {})
        need(scan.get("scans") and scan.get("findings"), tag + " 原本画像の実見記録")
        need(not any(word in scan["findings"] for word in ("予定", "未実見", "継続中", "確認中")), tag + " 原本画像の照合が未完了")
        expected_scans = {scan_number(rows[ident]) for s in e["sections"] for ident in range(s["source_start"], s["source_end"] + 1)}
        need(expected_scans <= set(scan["scans"]), tag + " 原本画像の確認範囲に欠落")
        need(e.get("final_manuscript_sha256") == manuscript_hash(e), tag + " 最終校正稿のハッシュが未記録または本文変更")
        for section in e["sections"]:
            need(section["paragraphs"], tag + " 日条の訳が空")
            for ident, a, b, _ in segment_rows(section, rows):
                covered.update((ident, pos) for pos in range(a, b))
            for p in section["paragraphs"]:
                need(p["html"].strip(), tag + " 空の訳段落")
                need(p.get("source_ids"), tag + " 原文と訳段落の対応が未記録")
                need(all(section["source_start"] <= ident <= section["source_end"] for ident in p["source_ids"]), tag + " 段落の典拠範囲")
            mapped = {ident for p in section["paragraphs"] for ident in p["source_ids"]}
            need(mapped == set(range(section["source_start"], section["source_end"] + 1)), tag + " 訳文との対応がない原文行")
        titles.append(e["title"])
        summaries.append(e["summary"])
        images.append(e["image"]["file"])
    begin, end = episodes[0]["source_start"], episodes[-1]["source_end"]
    if begin <= VOLUME_SIXTEEN_BODY_END and VOLUME_SEVENTEEN_START <= end:
        need(VOLUME_SIXTEEN_END in separate_rows and VOLUME_SEVENTEEN_START - 2 in separate_rows,
             "巻十六尾題と巻十七扉を別掲してください")
        separate_rows.update(VOLUME_SIXTEEN_COMPARISON_IDS)
    episode_ids = set(range(begin, end + 1)) - separate_rows
    # Volume-front rows are published on their own page and are not episodes.
    if begin <= 1332 <= end:
        episode_ids -= {1332, 1333}
    if begin <= 2292 <= end:
        episode_ids -= {2292, 2293}
    expected = {(ident, pos) for ident in episode_ids for pos in range(len(rows[ident]["source"]))}
    need(set(covered) == expected, "原文に未収録・余分な範囲")
    need(all(n == 1 for n in covered.values()), "原文の文字が複数話に重複収録")
    for label, values in (("題", titles), ("紹介文", summaries), ("挿絵", images)):
        need(len(values) == len(set(values)), label + " が重複")
    return len(covered)


def render_article(e, rows, all_titles, hosted_images=None):
    n, title = e["number"], episode_title(e)
    volume, era, _year = volume_info(e)
    heading = e.get("title_html", escape(e["title"]))
    date_label = e.get("date_label_html", escape(e["date_label"]))
    out = [f'<article class="readcol article" data-date="{escape(e["period"])}" data-episode="{n:03d}.html" data-title="{escape(title)}">',
           '<header class="headline"><span class="badge">[新規連載]</span>',
           f'<div class="meta">吾妻鏡　巻{japanese_number(volume)} ／ 第{japanese_number(n)}話</div><h1>{heading}</h1><p class="meta">{date_label}</p></header>']
    image = e["image"]
    if hosted_images is None:
        image_url = image["file"]
        with Image.open(BOOK / image["file"]) as im:
            width, height = im.size
    else:
        illustration = hosted_images.illustration
        image_url, width, height = illustration.url, illustration.width, illustration.height
    if n == 78:
        out.append('<section id="entry-1332" data-entry-date="巻二・治承五年巻頭" aria-labelledby="heading-entry-1332"><h2 id="heading-entry-1332">巻二のはじまり</h2>')
        out.append('<div id="p-00" class="passage" data-passage><p class="words">新刊『吾妻鏡』巻第二。治承五年辛丑。七月十四日から養和元年と改元される。</p></div>')
        out.append('<figure class="volume-print"><img src="vol-02.webp" width="1200" height="800" loading="lazy" decoding="async" alt="木版画調の創作挿絵。新年の鶴岡若宮と神馬。"><figcaption>新しい年の鎌倉へ　<span>巻二扉・創作挿絵</span></figcaption></figure></section>')
    if n == 221:
        out.append('<section id="entry-2292" data-entry-date="巻三・寿永三年巻頭" aria-labelledby="heading-entry-2292"><h2 id="heading-entry-2292">巻三のはじまり</h2>')
        out.append('<div id="p-00" class="passage" data-passage><p class="words">新刊『吾妻鏡』巻第三。寿永三年。四月十六日から元暦元年と改元される。</p></div>')
        out.append('<figure class="volume-print"><img src="vol-03.webp" width="1536" height="1024" loading="lazy" decoding="async" alt="木版画調の創作挿絵。雪の鎌倉から京へ続く夜明けの道。"><figcaption>時代の夜明けへ　<span>巻三扉・創作挿絵</span></figcaption></figure></section>')
    spec = volume_front_spec(e)
    if spec is not None:
        front = e["volume_front"]
        front_entry = spec.source_ids[0]
        with Image.open(BOOK / spec.image_file) as cover:
            front_width, front_height = cover.size
        out.append(f'<section id="entry-{front_entry}" data-entry-date="{spec.label}・{spec.era}巻頭" aria-labelledby="heading-entry-{front_entry}"><h2 id="heading-entry-{front_entry}">{spec.label}のはじまり</h2>')
        out.append(f'<div id="p-00" class="passage" data-passage><p class="words">{front["translation"]}</p></div>')
        out.append(f'<figure class="volume-print"><img src="{spec.image_file}" width="{front_width}" height="{front_height}" loading="lazy" decoding="async" alt="{escape(front["alt"])}"><figcaption>{escape(front["caption"])}　<span>{spec.label}扉・創作挿絵</span></figcaption></figure>')
        for part in front.get("opening_parts", []) if spec.volume in (16, 18) else ():
            out.append(f'<h3>{escape(part["heading"])}</h3><p class="words">{part["translation"]}</p>')
        out.append('</section>')
    if n == 1789:
        year = rows[15252]
        out.append('<section id="entry-15252" aria-labelledby="heading-entry-15252"><h2 id="heading-entry-15252">正治二年の年記</h2>')
        out.append(f'<p class="words">{escape(year["year_translation"])}</p>')
        out.append(f'<details class="note"><summary>年記の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』巻十六、<a href="{NIJL}672">672コマ</a>。翻刻ID 15252。</p><div class="original">{escape(year["source"])}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details></section>')
    seventeenth_year = volume_seventeen_year_heading(e, rows)
    if seventeenth_year is not None:
        source_id, canvas, source, era, cycle, cycle_reading = seventeenth_year
        section_id = f'entry-{source_id}'
        era_html = '<ruby>建仁<rp>（</rp><rt>けんにん</rt><rp>）</rp></ruby>' + escape(era[2:])
        cycle_html = f'<ruby>{escape(cycle)}<rp>（</rp><rt>{escape(cycle_reading)}</rt><rp>）</rp></ruby>'
        out.append(f'<section id="{section_id}" aria-labelledby="heading-{section_id}">')
        out.append(f'<h2 id="heading-{section_id}">{escape(era)}の年記</h2>')
        out.append(f'<p class="words">{era_html}、{cycle_html}。</p>')
        out.append(f'<details class="note"><summary>年記の原文</summary><div class="note-body">'
                   f'<p>寛永三年刊『東鑑』巻十七、<a href="{NIJL}{canvas}">{canvas}コマ</a>。翻刻ID {source_id}。</p>'
                   f'<div class="original">{escape(source.replace("△", "　"))}</div>'
                   f'<p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details></section>')
    eighteenth_year = volume_eighteen_year_heading(e, rows)
    if eighteenth_year is not None:
        source_text = eighteenth_year["source"].replace("△", "　")
        out.append('<section id="entry-16684" aria-labelledby="heading-entry-16684">'
                   '<h2 id="heading-entry-16684">建仁四年の年記</h2>'
                   '<p class="words">建仁四年、甲子。底本の年記では正月二十日を元久元年とする。'
                   '国史大系と公式データベースの標準欄では二月二十日とする。</p>')
        out.append(f'<details class="note"><summary>年記の原文</summary><div class="note-body">'
                   f'<p>寛永三年刊『東鑑』巻十八、<a href="{NIJL}736">736コマ</a>。翻刻ID 16684。</p>'
                   f'<div class="original">{escape(source_text)}</div>'
                   f'<p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details></section>')
    for i, section in enumerate(e["sections"], 1):
        sid = f'entry-{section["source_start"]}'
        weather = f' <small class="meta">{escape(section.get("weather", ""))}</small>' if section.get("weather") else ""
        out.append(f'<section id="{sid}" data-entry-date="巻{volume}・{era}{escape(section["date"])}" aria-labelledby="heading-{sid}"><h2 id="heading-{sid}">{escape(section["heading"])}{weather}</h2>')
        for p in section["paragraphs"]:
            words = f'<p class="words">{p["html"]}</p>'
            if p.get("quoted_document"):
                words = f'<blockquote>{words}</blockquote>'
            out.append(f'<div id="{p["id"]}" class="passage" data-passage>{words}</div>')
            if p["id"] == image["after_paragraph"]:
                out.append(f'<figure class="episode-print"><img src="{escape(image_url)}" width="{width}" height="{height}" loading="lazy" decoding="async" alt="{escape(image["alt"])}"><figcaption>{escape(image["caption"])}　<span>創作挿絵</span></figcaption></figure>')
        out.append('</section>')
    out.append('<details class="note"><summary>ことばと人物</summary><div class="note-body">' + ''.join('<p>' + text + '</p>' for text in e["notes"]) + '</div></details>')
    if n == 78:
        front_original = '\n'.join(rows[i]["source"].replace('△', '　') for i in (1332, 1333))
        out.append(f'<details class="note"><summary>巻二扉の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』巻二、<a href="{NIJL}63">63コマ</a>。翻刻ID 1332–1333。</p><div class="original">{escape(front_original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    if n == 221:
        front_original = '\n'.join(rows[i]["source"].replace('△', '　') for i in (2292, 2293))
        out.append(f'<details class="note"><summary>巻三扉の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』巻三、<a href="{NIJL}103">103コマ</a>。翻刻ID 2292–2293。</p><div class="original">{escape(front_original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    if spec is not None:
        original = '\n'.join(paratext_original(rows[i]) for i in spec.source_ids)
        refs = '・'.join(f'<a href="{NIJL}{k}">{k}コマ</a>' for k in dict.fromkeys(spec.scans))
        first_id, last_id = spec.source_ids[0], spec.source_ids[-1]
        out.append(f'<details class="note"><summary>{spec.label}扉の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』{spec.label}、{refs}。翻刻ID {first_id}–{last_id}。</p><div class="original">{escape(original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    if "volume_end" in e:
        source_id, label, canvas = volume_end_spec(e)
        line = rows[source_id]
        source = escape(paratext_original(line))
        out.append(f'<details class="note"><summary>{label}の末題</summary><div class="note-body"><p>{e["volume_end"]["translation"]}</p><p>寛永三年刊『東鑑』{label}、<a href="{NIJL}{canvas}">{canvas}コマ</a>。翻刻ID {source_id}。</p><div class="original">{source}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    scans = sorted({scan_number(rows[ident]) for s in e["sections"] for ident in range(s["source_start"], s["source_end"] + 1)})
    refs = '・'.join(f'<a href="{NIJL}{k}">{k}コマ</a>' for k in scans)
    out.append('<details class="note"><summary>原文と底本を見る</summary><div class="note-body">')
    out.append(f'<p>国文学研究資料館蔵、寛永三年刊『東鑑』巻{japanese_number(volume)}。原本画像 {refs}。下欄は公式翻刻の「本文領域（該当行）」を収録し、前後行の重複を除いた。改行は翻刻の行に対応し、区切り記号は全角空白に戻した。原本画像との異同や訳に用いた読みは「ことばと人物」に記した。</p>')
    sections = e["sections"]
    for index, section in enumerate(sections):
        parts = segment_rows(section, rows)
        source = '\n'.join(t.replace('△', '　') for _, _, _, t in parts)
        split_notes = []
        for part in section.get("source_slices", []):
            source_id = int(part["id"])
            if part.get("start", 0) > 0:
                previous = "前節" if index > 0 and sections[index - 1]["source_end"] == source_id else "前話"
                split_notes.append(f"冒頭の原文行は{previous}からの続き")
            source_length = len(rows[source_id]["source"])
            if part.get("end", source_length) < source_length:
                following = "次節" if index + 1 < len(sections) and sections[index + 1]["source_start"] == source_id else "次話"
                split_notes.append(f"末尾の原文行は{following}へ続く")
        sliced = '（'+'、'.join(split_notes)+'）' if split_notes else ''
        out.append(f'<h3>{escape(section["heading"])}</h3><p class="meta">翻刻ID {section["source_start"]}–{section["source_end"]}{sliced}</p><div class="original">{escape(source)}</div>')
    out.append(f'<p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。翻刻欄は<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.ja">表示・継承</a>。</p></div></details>')
    navigation = ['<nav class="nav" aria-label="前後の話">']
    if n - 1 in all_titles:
        navigation.append(f'<a href="{n-1:03d}.html">← {escape(all_titles[n-1])}</a>')
    navigation.append(f'<a href="./">巻{japanese_number(volume)}の目次へ</a>')
    if n + 1 in all_titles:
        navigation.append(f'<a href="{n+1:03d}.html">{escape(all_titles[n+1])} →</a>')
    navigation.append('</nav>')
    out.append(''.join(navigation))
    out.append('</article>')
    return '\n'.join(out)


def render_volume_two_front(rows):
    original = '\n'.join(rows[i]["source"].replace('△', '　') for i in (1332, 1333))
    return f'''<article class="readcol article" data-date="巻二・治承五年巻頭" data-episode="vol-02.html" data-title="巻二扉　治承五年">
<header class="headline"><span class="badge">[新規連載]</span><div class="meta">吾妻鏡　巻二 ／ 巻扉</div><h1>治承五年</h1><p class="meta">一一八一年　七月十四日から養和元年</p></header>
<section id="entry-1332" data-entry-date="巻二・治承五年巻頭" aria-labelledby="heading-entry-1332"><h2 id="heading-entry-1332">巻二のはじまり</h2>
<div id="p-01" class="passage" data-passage><p class="words">新刊『吾妻鏡』巻第二。治承五年辛丑。七月十四日から養和元年と改元される。</p></div>
<figure class="episode-print"><img src="vol-02.webp" width="1200" height="800" loading="lazy" decoding="async" alt="木版画調の創作挿絵。新年の鶴岡若宮と神馬。"><figcaption>新しい年の鎌倉へ　<span>創作挿絵</span></figcaption></figure></section>
<details class="note"><summary>原文と底本を見る</summary><div class="note-body"><p>国文学研究資料館蔵、寛永三年刊『東鑑』巻二。原本画像 <a href="{NIJL}63">63コマ</a>。</p><p class="meta">翻刻ID 1332–1333</p><div class="original">{escape(original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>
<nav class="nav" aria-label="前後の話"><a href="077.html">← 第七十七話　南都の煙</a><a href="./">総目次へ</a><a href="078.html">第七十八話　元日の神馬 →</a></nav>
</article>'''


def append_next_link(previous, number, title, *, preview_menu=""):
    expected_hrefs = [f"{number-2:03d}.html", "./"] if number > 2 else ["./"]
    link = f'<a href="{number:03d}.html">{escape(title)} →</a>'

    def append(match):
        start, contents, close = match.groups()
        if not contents.strip() and preview_menu:
            return start + preview_menu + link + close
        need(re.findall(r'<a\b[^>]*\s+href="([^"]+)"', contents) == expected_hrefs,
             "直前話の前後リンク構成が不正")
        return start + contents + link + close

    page, count = re.subn(r'(<nav class="nav" aria-label="前後の話">)(.*?)(</nav>)',
                          append, previous, flags=re.S)
    need(count == 1, "直前話の前後リンク範囲が不正")
    return page


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--first', type=int, default=5)
    cli.add_argument('--last', type=int, default=34)
    cli.add_argument('--date', required=True)
    cli.add_argument('--source', default='batch-005-034.json')
    cli.add_argument('--preview', action='store_true', help='隔離試験専用の入稿稿を明示的に生成する')
    cli.add_argument('--hosted-assets', type=Path, help='今回の話だけに適用する配信用画像台帳')
    cli.add_argument('--next-preview')
    cli.add_argument('--next-at')
    args = cli.parse_args()
    date.fromisoformat(args.date)
    need(bool(args.next_preview) == bool(args.next_at), '次回の内容と制作機会は一組で指定')
    need(1 < args.first <= args.last, '話番号の範囲が不正')
    published = [int(path.stem) for path in BOOK.glob("*.html") if re.fullmatch(r"[0-9]{3,}", path.stem)]
    need(published and max(published) == args.first - 1,
         "既に存在する話、または直前の話を欠く範囲は生成できません")
    source = json.loads((NOTES / 'sources' / args.source).read_text())
    source_rows = source['rows'] if isinstance(source, dict) else source
    rows = {r['id']: r for r in source_rows}
    episodes = [json.loads((NOTES / 'episodes' / f'{n:03d}.json').read_text()) for n in range(args.first, args.last + 1)]
    if args.preview:
        need(all(e.get('dry_run_only') is True for e in episodes), 'プレビューには隔離試験専用の入稿稿を指定してください')
    else:
        need(not any(e.get('dry_run_only') for e in episodes), '隔離試験専用の入稿稿は公開用には使えません')
    characters = validate(episodes, rows, args.first, args.last)
    hosted_records = load_release_assets(args.hosted_assets, episodes, BOOK) if args.hosted_assets else {}
    template = (BOOK / f'{args.first-1:03d}.html').read_text()
    prior_volume = re.search(r'<article\b[^>]*\bdata-date="巻([0-9]+)・', template)
    previous_volume = prior_volume[1] if prior_volume else None
    for episode in episodes:
        volume, _era, _year = volume_info(episode)
        if volume in VOLUME_STARTS and previous_volume != str(volume):
            start, _first_era = VOLUME_STARTS[volume]
            need(episode["source_start"] == start,
                 f"巻{japanese_number(volume)}の開始は扉直後のID{start}から")
        previous_volume = str(volume)
    catalog = json.loads((NOTES / 'discovery.json').read_text())
    anchors = json.loads((NOTES / 'reading-anchors.json').read_text())
    pending = {}
    titles = {}
    for p in BOOK.glob('[0-9]*.html'):
        m = re.search(r'data-title="([^"]+)"', p.read_text())
        if m:
            titles[int(p.stem)] = m.group(1)
    titles.update({e['number']: episode_title(e) for e in episodes})
    for e in episodes:
        name = f'{e["number"]:03d}.html'
        record = hosted_records.get(e["number"])
        hosted_images = parse_hosted_images(record, e["number"]) if record is not None else None
        article = render_article(e, rows, titles, hosted_images)
        page, count = re.subn(r'<article\b.*?</article>', lambda _: article, template, flags=re.S)
        need(count == 1, 'ひな型の本文範囲が不正')
        need(name not in catalog and name not in anchors and not (BOOK / name).exists(),
             name + " は既に存在するため隔離作業ツリーで保存版を確認してください")
        pending[BOOK / name] = page
        _volume, _era, year = volume_info(e)
        catalog[name] = dict(summary=e['summary'], year=year, published=args.date, modified=args.date,
                             translator='くらんぽ', translated=e['translated'])
        if 'chapter' in e:
            catalog[name]['chapter'] = e['chapter']
        if 'focus_y' in e['image']:
            catalog[name]['focus_y'] = e['image']['focus_y']
        if record is not None:
            catalog[name]['hosted_images'] = record
        anchors[name] = [p['id'] for s in e['sections'] for p in s['paragraphs']]
        if e["number"] in (78, 221) or volume_front_spec(e) is not None:
            anchors[name].insert(0, "p-00")
    if args.next_at:
        # Full timestamp validation is repeated by azuma_discovery.py.
        catalog[f'{args.last:03d}.html']['next_preview'] = args.next_preview
        catalog[f'{args.last:03d}.html']['next_at'] = args.next_at
    previous_name = f'{args.first-1:03d}.html'
    preview_menu = ""
    if args.preview:
        prior_number = args.first - 2
        if prior_number in titles:
            preview_menu = f'<a href="{prior_number:03d}.html">← {escape(titles[prior_number])}</a>'
        prior_volume, _era, _year = volume_info(episodes[0])
        preview_menu += f'<a href="./">巻{japanese_number(prior_volume)}の目次へ</a>'
    pending[BOOK / previous_name] = append_next_link(template, args.first, titles[args.first],
                                                     preview_menu=preview_menu)
    catalog[previous_name]['modified'] = args.date
    catalog[previous_name].pop('next_at', None)
    catalog[previous_name].pop('next_preview', None)
    catalog['index.html']['modified'] = args.date
    index = (BOOK / 'index.html').read_text()
    existing = re.search(r'<ol class="toc">(.*?)</ol>', index, re.S).group(1)
    # Keep the previously published entries and append this batch once.
    existing = re.sub(r'<li><a href="(\d+)\.html">.*?</li>', lambda m: '' if args.first <= int(m.group(1)) <= args.last else m.group(0), existing, flags=re.S)
    additions = ''
    for e in episodes:
        if e["number"] == 78:
            additions += ('<li class="volume-break"><div>'
                          '<img src="vol-02.webp" width="1200" height="800" loading="lazy" decoding="async" alt="木版画調の創作挿絵。新年の鶴岡若宮と神馬。">'
                          '<span class="toc-date">巻二扉　治承五年</span><strong>新しい年の鎌倉へ</strong></div></li>')
        if e["number"] == 221:
            additions += ('<li class="volume-break"><div>'
                          '<img src="vol-03.webp" width="1536" height="1024" loading="lazy" decoding="async" alt="木版画調の創作挿絵。雪の鎌倉から京へ続く夜明けの道。">'
                          '<span class="toc-date">巻三扉　寿永三年</span><strong>時代の夜明けへ</strong></div></li>')
        spec = volume_front_spec(e)
        if spec is not None:
            front = e["volume_front"]
            additions += (f'<li class="volume-break"><div><img src="{spec.image_file}" loading="lazy" decoding="async" alt="{escape(front["alt"])}">'
                          f'<span class="toc-date">{spec.label}扉　{spec.era}</span><strong>{escape(front["caption"])}</strong></div></li>')
        volume, _era, _year = volume_info(e)
        label = e["period"].replace(f"巻{volume}・", "")
        additions += f'<li><a href="{e["number"]:03d}.html"><span class="toc-date">第{japanese_number(e["number"])}話　{escape(label)}</span><strong>{escape(e["title"])}</strong></a></li>'
    index = re.sub(r'<ol class="toc">.*?</ol>', lambda _: '<ol class="toc">' + existing + additions + '</ol>', index, count=1, flags=re.S)
    pending[BOOK / 'index.html'] = index
    for path, data in ((NOTES / 'discovery.json', catalog), (NOTES / 'reading-anchors.json', anchors)):
        pending[path] = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    for path, content in pending.items():
        path.write_text(content, encoding='utf-8')
    print(f'Rendered {len(episodes)} episodes, {characters} source characters, IDs {episodes[0]["source_start"]}–{episodes[-1]["source_end"]}.')


if __name__ == '__main__':
    main()
