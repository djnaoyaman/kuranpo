"""Build or verify public discovery metadata for Kuranpo's illustrated Azuma Kagami."""
from azuma_frame import dated_footer, load_frame
from azuma_hosted_assets import encode_share_card, get_hosted_images, share_card_name

import argparse
from collections import Counter
from datetime import date, datetime
import hashlib
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct
from urllib.parse import quote, urlencode, urljoin
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "azumakagami"
HOME = "https://djnaoyaman.github.io/kuranpo/"
BASE = HOME + "azumakagami/"
NIJL = "https://kokusho.nijl.ac.jp/biblio/200005040/"
TEXT = "https://kokubunken.repo.nii.ac.jp/records/4719"
SERIES = "吾妻鏡　くらんぽ現代語訳"
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
CHAPTER_CONFIG = json.loads((ROOT / "notes/azumakagami/chapters.json").read_text())
CHAPTERS = CHAPTER_CONFIG["chapters"]
KANJI_CHAPTERS = "一二三四五六七八九十"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class Page(HTMLParser):
    """Read the series' explicitly closed static HTML without rewriting the prose."""
    def __init__(self, source):
        super().__init__()
        self.builder = ET.TreeBuilder()
        self.feed(source)
        self.close()
        self.root = self.builder.close()

    def handle_starttag(self, tag, attrs):
        self.builder.start(tag, dict(attrs))
        if tag in VOID:
            self.builder.end(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.builder.end(tag)

    def handle_endtag(self, tag):
        if tag not in VOID:
            self.builder.end(tag)

    def handle_data(self, data):
        self.builder.data(data)


def plain(node):
    return "".join(node.itertext()).strip()


def title_text(node):
    """Read the title's base characters without duplicating ruby readings."""
    text = [node.text or ""]
    for child in node:
        if child.tag not in {"rt", "rp"}:
            text.append(title_text(child))
        text.append(child.tail or "")
    return "".join(text)


def canonical(name):
    return BASE if name == "index.html" else BASE + name


def chapter_for(entry):
    """Assign only unambiguous years automatically; boundary years require a checked override."""
    if entry.get("chapter"):
        number = int(entry["chapter"])
        require(1 <= number <= len(CHAPTERS), entry["name"] + " 章番号")
        return CHAPTERS[number - 1]
    year = int(entry["year"].split("/")[0])
    ambiguous = {1185, 1203, 1219, 1242, 1252}
    require(year not in ambiguous, entry["name"] + " は章境界の日条を照合し discovery.json に chapter を登録してください")
    matches = [chapter for chapter in CHAPTERS if year in chapter.get("years", [])]
    require(len(matches) == 1, entry["name"] + " 章を一意に確定できません")
    return matches[0]


def chapter_label(chapter):
    return f"第{KANJI_CHAPTERS[chapter['number'] - 1]}章　{chapter['name']}"


def reader_contract(root, name, protected):
    """Keep the static fallback and the hooks used by the shared reading UI."""
    def matching(tag, class_name):
        return [node for node in root.iter(tag) if class_name in node.get("class", "").split()]

    menus = matching("nav", "series-tools")
    require(len(menus) == 1, name + " 読書メニューの取り付け位置")
    destinations = {urljoin(canonical(name), link.get("href", "")) for link in menus[0].iter("a")}
    require(destinations == {BASE, BASE + "#bookmarks"}, name + " 目次・しおりへの通常リンク")
    statuses = [node for node in root.iter() if "data-status" in node.attrib]
    require(len(statuses) == 1 and statuses[0].get("role") == "status", name + " 読書操作の通知領域")
    if name == "index.html":
        covers = matching("div", "series-cover")
        require(len(covers) == 1 and covers[0].find("div") is not None, name + " 続きを読むカードの取り付け位置")
        require(len([node for node in root.iter() if "data-resume" in node.attrib]) == 1, name + " 続きを読むリンクの互換位置")
        saved = root.find(".//details[@id='bookmarks']")
        require(saved is not None and saved.find("summary") is not None, name + " しおり一覧")
        for attribute in ("data-marks", "data-empty"):
            require(len([node for node in saved.iter() if attribute in node.attrib]) == 1, name + " " + attribute)
        return

    article = root.find(".//article")
    require(article is not None and article.get("data-episode") == name, name + " 話の識別子")
    headlines = [node for node in article if "headline" in node.get("class", "").split()]
    require(len(headlines) == 1 and headlines[0].find("h1") is not None, name + " 読書カードの取り付け位置")
    passages = [node for node in article.iter() if "data-passage" in node.attrib]
    require(all(len([node for node in passage.iter() if "words" in node.get("class", "").split()]) == 1 for passage in passages), name + " しおり対象の本文")
    require(name in protected, name + " を reading-anchors.json に登録してください")
    expected = protected[name]
    require(isinstance(expected, list) and expected and all(isinstance(item, str) and re.fullmatch(r"p-\d+", item) for item in expected)
            and len(expected) == len(set(expected)), name + " 段落IDの保全台帳")
    actual = {node.get("id") for node in passages}
    require(set(expected) <= actual, name + " 公開済みの段落IDを維持してください: " + ", ".join(sorted(set(expected) - actual)))
    require(actual <= set(expected), name + " 新しい段落IDを reading-anchors.json に追記してください")


def card_geometry(data):
    """JPEG SOF with a real end marker. The checker has no imaging dependency."""
    if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
        raise ValueError("共有画像がJPEGではありません")
    offset = 2
    while offset + 9 < len(data) and data[offset] == 255:
        marker = data[offset + 1]
        if marker in (192, 193, 194):
            height, width = struct.unpack_from(">HH", data, offset + 5)
            return width, height
        if marker == 218:
            break
        offset += 2 + int.from_bytes(data[offset+2:offset+4], "big")
    raise ValueError("JPEGの画像サイズを確認できません")


def share_card(name, source, focus_y, write):
    require(0 <= focus_y <= 1, name + " 共有画像の構図")
    file = BOOK / "cards" / share_card_name(Path(name).stem, source.read_bytes(), focus_y)
    if write and not file.exists():
        file.parent.mkdir(exist_ok=True)
        encode_share_card(source, file, focus_y)
    require(file.is_file() and card_geometry(file.read_bytes()) == (1200, 630), f"共有画像を確認: {file.name}")
    return BASE + file.relative_to(BOOK).as_posix()


def read_page(name, data, write, protected):
    file = BOOK / name
    root = Page(file.read_text()).root
    reader_contract(root, name, protected)
    require(len(root.findall(".//h1")) == 1, name + " 見出しh1")
    require(date.fromisoformat(data["published"]) <= date.fromisoformat(data["modified"]), name + " 公開日・更新日")
    entry = dict(data, name=name, url=canonical(name), episode=name != "index.html")
    if entry["episode"]:
        entry["number"] = int(Path(name).stem)
        require(bool(data.get("translator", "").strip()), name + " 訳者")
        translated = data.get("translated")
        require(translated is not None or name in {"001.html", "002.html", "003.html"}, name + " 訳稿確定日の登録")
        if translated is not None:
            require(date.fromisoformat(translated).isoformat() == translated and translated <= data["modified"], name + " 訳稿確定日")
        require(bool(data.get("next_preview")) == bool(data.get("next_at")), name + " 次回予告と配信予定の組")
        if data.get("next_at"):
            preview_time = datetime.fromisoformat(data["next_at"])
            require(preview_time.isoformat() == data["next_at"] and preview_time.strftime("%M:%S%z") == "00:00+0900" and preview_time.date() >= date.fromisoformat(data["published"]), name + " 次回の制作機会は日本時間の正時")
        article = root.find(".//article")
        require(article is not None and article.get("data-episode") == name, name + " 話の識別子")
        title = article.attrib["data-title"]
        require(title_text(article.find(".//h1")).strip() in title, name + " 本文と題が不一致")
        passages = [e.attrib["id"] for e in article.iter() if "data-passage" in e.attrib]
        require(passages and len(set(passages)) == len(passages) and all(re.fullmatch(r"p-\d+", x) for x in passages), name + " 段落ID")
        ids = [e.get("id") for e in root.iter() if "id" in e.attrib]
        require(len(set(ids)) == len(ids), name + " 重複ID")
        require(all(plain(e).strip() for e in article.iter() if "data-passage" in e.attrib), name + " 訳文の空段落")
        if data.get("kind") != "frontmatter" or data.get("year"):
            require(re.fullmatch(r"[0-9]{4}(?:/[0-9]{4})?", data.get("year", "")), name + " 史料の年代")
        source_block = next((e for e in article.iter("details") if e.find("summary") is not None and "原文と底本" in plain(e.find("summary"))), None)
        require(source_block is not None and any(plain(n) for n in source_block.findall(".//*[@class='original']")), name + " 原文")
        refs = [a.get("href","") for a in source_block.iter("a")]
        scans = list(dict.fromkeys(u for u in refs if u.startswith(NIJL) and u[len(NIJL):].isdigit()))
        require(scans and TEXT in refs, name + " 底本コマ・翻刻へのリンク")
        img = article.find(".//figure[@class='episode-print']/img")
        entry.update(title=title, period=article.attrib["data-date"], scans=scans, passages=passages)
        entry["chapter_data"] = chapter_for(entry)
    else:
        entry.update(title=SERIES, scans=[NIJL], passages=[])
        img = root.find(".//main//figure/img")
    require(img is not None and img.get("alt","").strip(), name + " 挿絵・代替テキスト")
    src = img.attrib["src"]
    require(entry["episode"] or "hosted_images" not in data, name + " 目次の挿絵の既存URLを維持してください")
    hosted = get_hosted_images(data, entry.get("number"))
    if hosted is None:
        require(re.fullmatch(r"[\w.-]+\.webp",src) and (BOOK/src).is_file(), name + " 挿絵へのパス")
        image, card = BASE + src, share_card(name, BOOK/src, data.get("focus_y", 0.5), write)
    else:
        illustration = hosted.illustration
        require(
            (src, img.get("width"), img.get("height")) ==
            (illustration.url, str(illustration.width), str(illustration.height)),
            name + " 挿絵が配信記録と不一致",
        )
        image, card = illustration.url, hosted.share_card.url
    entry.update(image=image, alt=img.attrib["alt"], card=card)
    return entry


def graph(e, episodes):
    org = {"@type":"Organization","@id":HOME+"#editor","name":"くらんぽ","url":HOME}
    series = {"@type":"CreativeWorkSeries","@id":BASE+"#series","name":SERIES,"url":BASE,"inLanguage":"ja"}
    crumbs = [("くらんぽ",HOME),("吾妻鏡",BASE)]
    if e["episode"]:
        crumbs.append((e["title"],e["url"]))
    trail = {"@type":"BreadcrumbList","@id":e["url"]+"#breadcrumb","itemListElement":[
        {"@type":"ListItem","position":i,"name":label,"item":url} for i,(label,url) in enumerate(crumbs,1)]}
    page = {"@type":"WebPage" if e["episode"] else "CollectionPage","@id":e["url"]+"#page","url":e["url"],
            "name":e["title"],"description":e["summary"],"inLanguage":"ja","breadcrumb":{"@id":trail["@id"]},
            "datePublished":e["published"],"dateModified":e["modified"],
            "isPartOf":{"@id":series["@id"]},"publisher":{"@id":org["@id"]}}
    if e["episode"]:
        main = {"@type":"Article","@id":e["url"]+"#article","url":e["url"],"headline":e["title"],"description":e["summary"],
                "mainEntityOfPage":{"@id":page["@id"]},"isPartOf":{"@id":series["@id"]},
                "image":[e["image"],e["card"]],"author":{"@id":org["@id"]},"publisher":{"@id":org["@id"]},
                "inLanguage":"ja","datePublished":e["published"],"dateModified":e["modified"],
                "articleSection":e["period"],
                "isBasedOn":{"@type":"Book","name":"東鑑（吾妻鏡）寛永三年刊","url":NIJL},
                "citation":[*e["scans"],TEXT]}
        if e.get("year"):
            main["temporalCoverage"]=e["year"]
    else:
        main = {"@type":"ItemList","@id":BASE+"#contents","numberOfItems":len(episodes),
                "itemListElement":[{"@type":"ListItem","position":i,"name":item["title"],"url":item["url"]}
                                   for i,item in enumerate(episodes,1)]}
    page["mainEntity"]={"@id":main["@id"]}
    return {"@context":"https://schema.org","@graph":[page,main,trail,series,org]}, crumbs


def metadata(e, structured):
    title = e["title"] + ("｜吾妻鏡 現代語訳｜くらんぽ" if e["episode"] else "｜原文・挿絵付き連載目次")
    props = {"og:type":"article" if e["episode"] else "website","og:site_name":"くらんぽ",
             "og:locale":"ja_JP","og:url":e["url"],"og:title":title,"og:description":e["summary"],
             "og:image":e["card"],"og:image:type":"image/jpeg","og:image:width":"1200","og:image:height":"630","og:image:alt":e["alt"]}
    if e["episode"]:
        props.update({"article:published_time":e["published"],"article:modified_time":e["modified"]})
    names = {"description":e["summary"],"robots":"index,follow,max-image-preview:large",
             "twitter:card":"summary_large_image","twitter:title":title,"twitter:description":e["summary"],
             "twitter:image":e["card"],"twitter:image:alt":e["alt"]}
    lines = ["<title>"+escape(title)+"</title>",f'<link rel="canonical" href="{escape(e["url"])}">']
    for kind, values in (("name",names),("property",props)):
        lines.extend(f'<meta {kind}="{key}" content="{escape(value,quote=True)}">' for key,value in values.items())
    js = json.dumps(structured,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    lines.append('<script type="application/ld+json">'+js+'</script>')
    return "\n".join(lines)


def publication_dates(entry):
    published, modified = entry["published"], entry["modified"]
    return (f'<span class="publication-dates toc-date">公開日 <time datetime="{published}">{published}</time>'
            f'　更新日 <time datetime="{modified}">{modified}</time></span>')


def citation_panel(e, crumbs):
    nav = ' › '.join('<a href="'+escape(url)+'">'+escape(label)+'</a>' for label,url in crumbs[:-1])
    nav += ' › <span aria-current="page">'+escape(crumbs[-1][0])+'</span>'
    links = '・'.join(f'<a href="{url}">{url.rsplit("/",1)[-1]}コマ</a>' for url in e["scans"]) if e["episode"] else f'<a href="{NIJL}">書誌と原本画像</a>'
    dates = publication_dates(e)
    scope = ''
    if e["episode"]:
        calendar = '' if e.get("kind") == "frontmatter" else '（旧暦）'
        scope = '収録範囲　'+escape(e["period"])+calendar+'<br>'
    paragraphs = ""
    if e["passages"]:
        anchors = '　'.join(f'<a href="#{pid}">第{i}段落</a>' for i,pid in enumerate(e["passages"],1))
        paragraphs = '<p>引用したい段落へのリンク<br>'+anchors+'</p>'
    x = "https://twitter.com/intent/tweet?"+urlencode({"text":e["title"],"url":e["url"]})
    line = "https://line.me/R/share?text="+quote(e["title"]+"\n"+e["url"],safe="")
    return f'''<details class="note edition-info"><summary>出典・引用・共有</summary><div class="note-body">
<nav aria-label="掲載位置">{nav}</nav><p>{escape(e["summary"])}</p>
<p>{scope}現代語訳・編集　<a href="{HOME}">くらんぽ</a>。AIを用いて訳し、寛永三年刊本と照合しています。挿絵は各場面の想像図です。</p>
<p>底本　国文学研究資料館蔵『東鑑』寛永三年刊　{links} ／ <a href="{TEXT}">翻刻データ</a></p>
<p>{dates}</p>{paragraphs}
<p><a href="{escape(x,quote=True)}" target="_blank" rel="noopener">Xで共有</a>　<a href="{escape(line,quote=True)}" target="_blank" rel="noopener">LINEで共有</a></p></div></details>'''


def episode_end(e, episodes):
    number = episodes.index(e)
    head = f'''<section class="note" aria-label="訳者と次回予告">
<div class="note-body"><p><strong>訳者：</strong>{escape(e["translator"])}（現代語訳・編集）</p>'''
    if number + 1 < len(episodes):
        later = episodes[number + 1]
        more = f'''<p><strong>次回の内容：</strong><a href="{escape(later['name'])}">{escape(later['title'])}</a><br>
{escape(later['summary'])}<br>
<strong>配信予定日時（日本時間）：</strong>公開済み <time datetime="{later['published']}">{date_label(later['published'])}</time></p>'''
    elif e.get("next_at"):
        stamp = datetime.fromisoformat(e["next_at"])
        more = f'''<p><strong>次回の内容：</strong>{escape(e['next_preview'])}<br>
<strong>配信予定日時（日本時間）：</strong><time datetime="{escape(e['next_at'])}">{date_label(stamp.date().isoformat())} {stamp.strftime('%H:%M')}</time>から制作・検証。合格稿のみ公開し、競合または検証未完の場合は次の制作機会へ延期します。</p>'''
    else:
        more = '<p><strong>次回の内容：</strong>未確定<br><strong>配信予定日時（日本時間）：</strong>未定</p>'
    return head + "\n" + more + "\n</div></section>"


def block(source, key, contents, before):
    start, end = f"<!-- series:{key} -->", f"<!-- /series:{key} -->"
    output = start+"\n"+contents+"\n"+end+"\n"
    if start in source:
        require(source.count(start)==source.count(end)==1, key+" 生成範囲")
        return re.sub(re.escape(start)+r".*?"+re.escape(end)+r"\n?",lambda _:output,source,flags=re.S)
    require(source.count(before)==1, key+" 挿入位置")
    return source.replace(before,output+before,1)


def episode_hierarchy(e):
    chapter = e["chapter_data"]
    volume = re.search(r"巻\s*(\d+)", e["period"])
    volume_label = f"巻{volume.group(1)}" if volume else "巻区分は原典参照"
    return f'''<nav class="series-hierarchy" aria-label="章・巻・話">
<a href="./#chapter-{chapter['number']}">{escape(chapter_label(chapter))}</a>
<span>{escape(volume_label)}／第{e['number']}話</span>
{publication_dates(e)}
</nav>'''


def chapter_guide(episodes):
    counts = Counter(e["chapter_data"]["number"] for e in episodes)
    cards = []
    for chapter in CHAPTERS:
        count = counts.get(chapter["number"], 0)
        title = escape(chapter_label(chapter))
        if count:
            heading = f'<h3><a href="#chapter-{chapter["number"]}">{title}</a></h3>'
            status = f'公開済み {count}話'
        else:
            heading = f'<h3>{title}</h3>'
            status = '準備中'
        cards.append(f'''<article class="chapter-card" data-chapter="{chapter['number']}">
{heading}<p class="chapter-period">{escape(chapter['period'])}</p>
<p>{escape(chapter['summary'])}</p><p class="chapter-status">{status}</p></article>''')
    return '''<section class="chapter-guide" aria-labelledby="chapter-guide-title">
<h2 id="chapter-guide-title">全十章で読む『吾妻鏡』</h2>
<p class="chapter-guide-note">原典の巻を残したまま、時代の流れを見渡すための読書案内です。章名とあらすじは、くらんぽ独自の編集区分です。</p>
<div class="chapter-grid">''' + "\n".join(cards) + '''</div>
<p class="chapter-gap-note">原典に記事が伝わらない期間は、架空の日条で補わず欠落として案内します。</p>
</section>'''


def decorate_toc(source, episodes):
    """Add publication dates and chapter anchors without disturbing original volume dividers."""
    source = re.sub(r'<li class="chapter-break".*?</li>', '', source, flags=re.S)
    date_prefix = (r'(<li><a href="\d{3,}\.html">)(?:<time class="serial-date"[^>]*>[^<]*</time>'
                   r'|<span class="publication-dates toc-date">[^<]*<time[^>]*>[^<]*</time>'
                   r'[^<]*<time[^>]*>[^<]*</time></span>)')
    source = re.sub(date_prefix, r'\1', source)
    previous = None
    for e in episodes:
        chapter = e["chapter_data"]
        anchor = f'<li><a href="{e["name"]}">'
        require(source.count(anchor) == 1, e["name"] + " 目次項目")
        prefix = ""
        if chapter["number"] != previous:
            prefix = (f'<li class="chapter-break" id="chapter-{chapter["number"]}">'
                      f'<span>第{KANJI_CHAPTERS[chapter["number"] - 1]}章</span>'
                      f'<strong>{escape(chapter["name"])}</strong>'
                      f'<small>{escape(chapter["period"])}</small></li>')
            previous = chapter["number"]
        source = source.replace(
            anchor,
            prefix + anchor + publication_dates(e),
            1,
        )
    return source


def render(source, e, episodes, frame, style_version, script_version):
    structured, crumbs = graph(e,episodes)
    marker = f'<link rel="stylesheet" href="reading.css?v={style_version}">'
    source, count = re.subn(r'<link rel="stylesheet" href="reading\.css(?:\?v=[0-9a-f]+)?">', marker, source)
    require(count == 1, e["name"]+" 読書用スタイルシート")
    script = f'<script defer src="reading.js?v={script_version}"></script>'
    source, count = re.subn(r'<script defer src="reading\.js(?:\?v=[0-9a-f]+)?"></script>', script, source)
    require(count == 1, e["name"]+" 読書用スクリプト")
    if "<!-- series:head -->" not in source:
        source,n = re.subn(r"<title>.*?(?="+re.escape(marker)+")","",source,flags=re.S)
        require(n==1,e["name"]+" head のひな型")
    source=block(source,"head",metadata(e,structured),marker)
    assets, header, footer = frame
    source=block(source,"site-assets",assets,marker)
    source=block(source,"site-header",header,'<main id="main"')
    source=block(source,"site-footer",dated_footer(footer,date_label(e["modified"])),"</body>")
    before='<nav class="nav" aria-label="前後の話">' if e["episode"] else '<details class="saved" id="bookmarks"'
    source = block(source, "citation", citation_panel(e, crumbs), before)
    if e["episode"]:
        source = block(source, "structure", episode_hierarchy(e), '<header class="headline">')
        source = block(source, "episode-end", episode_end(e, episodes), before)
    else:
        structure = chapter_guide(episodes) + f'\n<p class="meta" id="series-publication-dates">{publication_dates(e)}</p>'
        source = block(source, "structure", structure, '<ol class="toc">')
        source = decorate_toc(source, episodes)
    return source


def verify_publication_dates(container, entry):
    label = entry["name"] + " 公開日・更新日"
    require(container is not None, label)
    dates = container.find("./span[@class='publication-dates toc-date']")
    require(dates is not None, label)
    expected = [entry["published"], entry["modified"]]
    stamps = dates.findall("time")
    require([stamp.get("datetime") for stamp in stamps] == expected and
            [plain(stamp) for stamp in stamps] == expected and
            plain(dates) == f"公開日 {expected[0]}　更新日 {expected[1]}", label)


def verify(source, e, episodes, sitemap):
    require(not any(label in source for label in ("連載日", "翻訳日")), e["name"] + " 旧日付表示")
    doc=Page(source).root
    head=doc.find("head")
    require(head is not None and len(head.findall("title"))==1,e["name"]+" title")
    tags=[x.get("name") or x.get("property") for x in head.findall("meta")]
    require(all(count==1 for key,count in Counter(tags).items() if key),e["name"]+" 重複meta")
    require([x.get("href") for x in head.findall("link[@rel='canonical']")]==[e["url"]],e["name"]+" canonical")
    for m in head.findall("meta"):
        require(not (m.get("name","").lower() in ("googlebot","robots","bingbot") and
                    re.search(r"\b(noindex|none|nosnippet)\b",m.get("content",""),re.I)),e["name"]+" indexing")
    require(len(head.findall("script[@type='application/ld+json']"))==1,e["name"]+" JSON-LD")
    require(sitemap.get(e["url"])==e["modified"],e["name"]+" sitemap のURL・更新日")
    dates=[parent.findtext("dd") for parent in doc.findall(".//footer//dl/div") if parent.findtext("dt")=="最終更新"]
    require(dates==[date_label(e["modified"])],e["name"]+" 表示更新日")
    if not e["episode"]:
        lists=doc.findall(".//ol[@class='toc']")
        require(lists and [a.get("href") for toc in lists for a in toc.iter("a")]==[x["name"] for x in episodes],
                "公開順と目次リンクが一致しません")
        cards = doc.findall(".//article[@class='chapter-card']")
        require(len(cards) == 10 and [int(card.get("data-chapter")) for card in cards] == list(range(1, 11)),
                "全十章の読書案内")
        published = {x["chapter_data"]["number"] for x in episodes}
        for card in cards:
            number = int(card.get("data-chapter"))
            links = list(card.iter("a"))
            require((len(links) == 1 and links[0].get("href") == f"#chapter-{number}") if number in published else not links,
                    f"第{number}章の公開・準備中リンク")
        verify_publication_dates(doc.find(".//p[@id='series-publication-dates']"), e)
        for link, entry in zip((a for toc in lists for a in toc.iter("a")), episodes, strict=True):
            verify_publication_dates(link, entry)
        breaks = {node.get("id") for toc in lists for node in toc if "chapter-break" in node.get("class", "").split()}
        require(breaks == {f"chapter-{number}" for number in published}, "公開済み章の固定アンカー")
    else:
        hierarchy = doc.find(".//nav[@class='series-hierarchy']")
        require(hierarchy is not None, e["name"] + " 章・巻・話の階層")
        verify_publication_dates(hierarchy, e)
        chapter = e["chapter_data"]
        chapter_links = [a.get("href") for a in hierarchy.iter("a")]
        require(chapter_links == [f"./#chapter-{chapter['number']}"], e["name"] + " 章への目次リンク")
        nav=doc.find(".//nav[@aria-label='前後の話']")
        require(nav is not None, e["name"]+" 話間のナビゲーション")
        linked={urljoin(e["url"],a.get("href","")) for a in nav.iter("a")}
        pos=episodes.index(e)
        require(linked == {BASE} | {x["url"] for x in episodes[max(0,pos-1):pos+2] if x is not e},e["name"]+" 前後の話へのリンク")


def date_label(day):
    d=date.fromisoformat(day)
    return f"{d.year}年{d.month}月{d.day}日"


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--check",action="store_true")
    args=cli.parse_args()
    catalog=json.loads((ROOT/"notes/azumakagami/discovery.json").read_text())
    protected=json.loads((ROOT/"notes/azumakagami/reading-anchors.json").read_text())
    names={p.name for p in BOOK.glob("*.html")}
    require(names==set(catalog) and all(n=="index.html" or re.fullmatch(r"\d{3,}\.html",n) for n in names),"公開ページと台帳の差分: "+str(names.symmetric_difference(catalog)))
    require(set(protected) == names - {"index.html"}, "公開ページと段落IDの保全台帳が不一致")
    entries=[read_page(n,catalog[n],args.write,protected) for n in sorted(names)]
    episodes=sorted((e for e in entries if e["episode"]),key=lambda x:int(Path(x["name"]).stem))
    require([e["number"] for e in episodes] == list(range(1, len(episodes) + 1)), "話番号の連続性")
    for field in ("title","summary","image","card"):
        values=[e[field] for e in entries]
        require(all(values) and len(values)==len(set(values)),field+" の不足または重複")
    sitemap={row.findtext("{*}loc"):row.findtext("{*}lastmod") for row in ET.parse(ROOT/"sitemap.xml").getroot()}
    if args.check:
        require({u for u in sitemap if u.startswith(BASE)} == {e["url"] for e in entries}, "目次・各話とサイトマップが不一致")
    frame=load_frame((ROOT/"index.html").read_text())
    style_version=hashlib.sha256((BOOK/"reading.css").read_bytes()).hexdigest()[:12]
    script_version=hashlib.sha256((BOOK/"reading.js").read_bytes()).hexdigest()[:12]
    for e in entries:
        path=BOOK/e["name"];source=path.read_text();desired=render(source,e,episodes,frame,style_version,script_version)
        if args.write and source!=desired:
            path.write_text(desired)
        if args.check:
            require(source==desired,e["name"]+" の生成内容が古いので --write を実行してください")
            verify(source,e,episodes,sitemap)
    print(f'吾妻鏡　目次1・各話{len(episodes)}・共有画像{len(entries)}件 '+("生成済み" if args.write else "検証合格"))


if __name__=="__main__":
    main()
