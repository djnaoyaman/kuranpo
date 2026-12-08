"""Render reviewed episode manuscripts without changing the shared reading UI.

Source rows are official transcription lines. A split within one source line is
recorded with character offsets, so adjacent episodes cannot omit or repeat it.
The regular azuma_discovery generator remains responsible for public metadata.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import hashlib
from html import escape
import json
import math
from pathlib import Path
import re

from PIL import Image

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
    match = re.match(r"巻(\d+)・(治承[四五]年|養和[元二]年|寿永[元三]年|元暦[元二]年)", e["period"])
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


def episode_title(e):
    return "第" + japanese_number(e["number"]) + "話　" + e["title"]


def manuscript_hash(e):
    body = {k: e[k] for k in ("number", "title", "sections", "notes")}
    for key in ("title_html", "date_label_html"):
        if key in e:
            body[key] = e[key]
    if "volume_front" in e:
        body["volume_front"] = e["volume_front"]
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
        if e["source_start"] == 3363:
            front = e.get("volume_front", {})
            need(front.get("source_ids") == [3361, 3362], "巻四巻頭の収録が必要")
            need(all(front.get(key, "").strip() for key in ("translation", "caption", "alt", "review_evidence")),
                 "巻四扉の訳文・挿絵・審査根拠が必要")
            cover = BOOK / "vol-04.webp"
            need(cover.is_file() and hashlib.sha256(cover.read_bytes()).hexdigest() == front.get("approved_sha256"),
                 "巻四扉の承認済み挿絵が必要")
            with Image.open(cover) as cover_image:
                need(cover_image.format == "WEBP" and min(cover_image.size) >= 600, "巻四扉の挿絵の形式・解像度")
            need([scan_number(rows[i]) for i in front["source_ids"]] == [151, 151],
                 "巻四巻頭の底本コマが不一致")
            separate_rows.update(front["source_ids"])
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


def render_article(e, rows, all_titles):
    n, title = e["number"], episode_title(e)
    volume, era, _year = volume_info(e)
    heading = e.get("title_html", escape(e["title"]))
    date_label = e.get("date_label_html", escape(e["date_label"]))
    out = [f'<article class="readcol article" data-date="{escape(e["period"])}" data-episode="{n:03d}.html" data-title="{escape(title)}">',
           '<header class="headline"><span class="badge">[新規連載]</span>',
           f'<div class="meta">吾妻鏡　巻{japanese_number(volume)} ／ 第{japanese_number(n)}話</div><h1>{heading}</h1><p class="meta">{date_label}</p></header>']
    image = e["image"]
    with Image.open(BOOK / image["file"]) as im:
        width, height = im.size
    if n == 78:
        out.append('<section id="entry-1332" data-entry-date="巻二・治承五年巻頭" aria-labelledby="heading-entry-1332"><h2 id="heading-entry-1332">巻二のはじまり</h2>')
        out.append('<div id="p-00" class="passage" data-passage><p class="words">新刊『吾妻鏡』巻第二。治承五年辛丑。七月十四日から養和元年と改元される。</p></div>')
        out.append('<figure class="volume-print"><img src="vol-02.webp" width="1200" height="800" loading="lazy" decoding="async" alt="木版画調の創作挿絵。新年の鶴岡若宮と神馬。"><figcaption>新しい年の鎌倉へ　<span>巻二扉・創作挿絵</span></figcaption></figure></section>')
    if n == 221:
        out.append('<section id="entry-2292" data-entry-date="巻三・寿永三年巻頭" aria-labelledby="heading-entry-2292"><h2 id="heading-entry-2292">巻三のはじまり</h2>')
        out.append('<div id="p-00" class="passage" data-passage><p class="words">新刊『吾妻鏡』巻第三。寿永三年。四月十六日から元暦元年と改元される。</p></div>')
        out.append('<figure class="volume-print"><img src="vol-03.webp" width="1536" height="1024" loading="lazy" decoding="async" alt="木版画調の創作挿絵。雪の鎌倉から京へ続く夜明けの道。"><figcaption>時代の夜明けへ　<span>巻三扉・創作挿絵</span></figcaption></figure></section>')
    front = e.get("volume_front") if e["source_start"] == 3363 else None
    if front:
        with Image.open(BOOK / "vol-04.webp") as cover:
            front_width, front_height = cover.size
        out.append('<section id="entry-3361" data-entry-date="巻四・元暦二年巻頭" aria-labelledby="heading-entry-3361"><h2 id="heading-entry-3361">巻四のはじまり</h2>')
        out.append(f'<div id="p-00" class="passage" data-passage><p class="words">{front["translation"]}</p></div>')
        out.append(f'<figure class="volume-print"><img src="vol-04.webp" width="{front_width}" height="{front_height}" loading="lazy" decoding="async" alt="{escape(front["alt"])}"><figcaption>{escape(front["caption"])}　<span>巻四扉・創作挿絵</span></figcaption></figure></section>')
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
                out.append(f'<figure class="episode-print"><img src="{escape(image["file"])}" width="{width}" height="{height}" loading="lazy" decoding="async" alt="{escape(image["alt"])}"><figcaption>{escape(image["caption"])}　<span>創作挿絵</span></figcaption></figure>')
        out.append('</section>')
    out.append('<details class="note"><summary>ことばと人物</summary><div class="note-body">' + ''.join('<p>' + text + '</p>' for text in e["notes"]) + '</div></details>')
    if n == 78:
        front_original = '\n'.join(rows[i]["source"].replace('△', '　') for i in (1332, 1333))
        out.append(f'<details class="note"><summary>巻二扉の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』巻二、<a href="{NIJL}63">63コマ</a>。翻刻ID 1332–1333。</p><div class="original">{escape(front_original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    if n == 221:
        front_original = '\n'.join(rows[i]["source"].replace('△', '　') for i in (2292, 2293))
        out.append(f'<details class="note"><summary>巻三扉の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』巻三、<a href="{NIJL}103">103コマ</a>。翻刻ID 2292–2293。</p><div class="original">{escape(front_original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    if front:
        original = '\n'.join(rows[i]["source"].replace('△', '　') for i in front["source_ids"])
        out.append(f'<details class="note"><summary>巻四扉の原文</summary><div class="note-body"><p>寛永三年刊『東鑑』巻四、<a href="{NIJL}151">151コマ</a>。翻刻ID 3361–3362。</p><div class="original">{escape(original)}</div><p>翻刻出典　<a href="{TEXT}">国文学研究資料館『吾妻鏡』本文データ</a>。</p></div></details>')
    scans = sorted({scan_number(rows[ident]) for s in e["sections"] for ident in range(s["source_start"], s["source_end"] + 1)})
    refs = '・'.join(f'<a href="{NIJL}{k}">{k}コマ</a>' for k in scans)
    out.append('<details class="note"><summary>原文と底本を見る</summary><div class="note-body">')
    out.append(f'<p>国文学研究資料館蔵、寛永三年刊『東鑑』巻{japanese_number(volume)}。原本画像 {refs}。下欄は公式翻刻の「本文領域（該当行）」を収録し、前後行の重複を除いた。改行は翻刻の行に対応し、区切り記号は全角空白に戻した。原本画像との異同や訳に用いた読みは「ことばと人物」に記した。</p>')
    for section in e["sections"]:
        parts = segment_rows(section, rows)
        source = '\n'.join(t.replace('△', '　') for _, _, _, t in parts)
        split_notes = []
        for part in section.get("source_slices", []):
            if part.get("start", 0) > 0:
                split_notes.append('冒頭の原文行は前話からの続き')
            if part.get("end", len(rows[part["id"]]["source"])) < len(rows[part["id"]]["source"]):
                split_notes.append('末尾の原文行は次話へ続く')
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


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--first', type=int, default=5)
    cli.add_argument('--last', type=int, default=34)
    cli.add_argument('--date', required=True)
    cli.add_argument('--source', default='batch-005-034.json')
    cli.add_argument('--preview', action='store_true', help='隔離試験専用の入稿稿を明示的に生成する')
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
    template = (BOOK / f'{args.first-1:03d}.html').read_text()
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
        article = render_article(e, rows, titles)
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
        anchors[name] = [p['id'] for s in e['sections'] for p in s['paragraphs']]
        if e["number"] in (78, 221) or e["source_start"] == 3363:
            anchors[name].insert(0, "p-00")
    if args.next_at:
        # Full timestamp validation is repeated by azuma_discovery.py.
        catalog[f'{args.last:03d}.html']['next_preview'] = args.next_preview
        catalog[f'{args.last:03d}.html']['next_at'] = args.next_at
    previous_name = f'{args.first-1:03d}.html'
    previous = (BOOK / previous_name).read_text()
    prior_n = args.first - 1
    navigation = '<nav class="nav" aria-label="前後の話">'
    if prior_n - 1 in titles:
        navigation += f'<a href="{prior_n-1:03d}.html">← {escape(titles[prior_n-1])}</a>'
    prior_volume, _prior_era, _prior_year = volume_info(episodes[0])
    navigation += f'<a href="./">巻{japanese_number(prior_volume)}の目次へ</a><a href="{args.first:03d}.html">{escape(titles[args.first])} →</a></nav>'
    previous = re.sub(r'<nav class="nav" aria-label="前後の話">.*?</nav>', lambda _: navigation, previous, flags=re.S)
    pending[BOOK / previous_name] = previous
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
        if e["source_start"] == 3363:
            front = e["volume_front"]
            additions += (f'<li class="volume-break"><div><img src="vol-04.webp" loading="lazy" decoding="async" alt="{escape(front["alt"])}">'
                          f'<span class="toc-date">巻四扉　元暦二年</span><strong>{escape(front["caption"])}</strong></div></li>')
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
