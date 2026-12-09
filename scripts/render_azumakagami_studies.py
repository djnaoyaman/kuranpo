#!/usr/bin/env python3
"""Render the independent source-study series without editing translation pages."""
from pathlib import Path
import argparse
import csv
import datetime
import hashlib
import html
import io
import json
import re

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / 'notes' / 'azumakagami-studies'
OUT = ROOT / 'azumakagami-studies'
BASE = 'https://djnaoyaman.github.io/kuranpo/'
PUBLIC = BASE + 'azumakagami-studies/'
DATE = '2026-12-09'
TITLE = '吾妻鏡を読み解く — 史料と考察'
LEVELS = {
    'manuscript_image': '写本画像で確認',
    'edition_image': '刊本画像で確認',
    'transcription': '公開翻刻で確認',
    'compilation_quote': '編纂物の引用で確認',
    'research_quote': '研究の引用で確認',
    'research_text': '研究本文で確認',
    'ocr_only': 'OCR候補・原文未確定',
    'metadata_only': '書誌・所在を確認',
}

def esc(value):
    return html.escape(str(value or ''), quote=True)

def rich(value):
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', esc(value))

def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'

def refs(ids, mapping):
    return ''.join(f'<sup><a href="#source-{esc(sid)}" aria-label="出典{mapping[sid]}へ">[{mapping[sid]}]</a></sup>' for sid in dict.fromkeys(ids or []))

def source_note(value, mapping):
    text = esc(value)
    for sid in sorted(mapping, key=len, reverse=True):
        text = re.sub(r'(?<![A-Za-z0-9-])' + re.escape(sid) + r'(?![A-Za-z0-9-])',
                      f'<a href="#source-{esc(sid)}">出典{mapping[sid]}</a>', text)
    return text

def paragraph(item, mapping):
    if isinstance(item, str):
        item = {'text': item, 'source_ids': []}
    return '<p>' + rich(item['text']) + refs(item.get('source_ids', []), mapping) + '</p>'

def layout(title, description, body, filename, kind='Article', extra=None):
    canonical = PUBLIC if filename == 'index.html' else PUBLIC + filename
    schema = {
        '@context': 'https://schema.org', '@type': kind, 'name': title,
        'headline': title, 'description': description, 'url': canonical,
        'inLanguage': 'ja', 'datePublished': '2026-12-09', 'dateModified': DATE,
        'author': {'@type': 'Organization', 'name': 'くらんぽ', 'url': BASE},
        'isPartOf': {'@type': 'CreativeWorkSeries', 'name': TITLE, 'url': PUBLIC},
    }
    if extra:
        schema.update(extra)
    def date_label(value):
        d = datetime.date.fromisoformat(value)
        return f'{d.year}年{d.month}月{d.day}日'
    published_label = date_label(schema['datePublished'])
    modified_label = date_label(schema['dateModified'])
    style_hash = hashlib.sha256((OUT / 'style.css').read_bytes()).hexdigest()[:10]
    app_hash = hashlib.sha256((OUT / 'app.js').read_bytes()).hexdigest()[:10]
    return f'''<!doctype html>
<html lang="ja"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}｜くらんぽ</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{'website' if kind == 'CollectionPage' else 'article'}">
<meta property="og:site_name" content="くらんぽ"><meta property="og:locale" content="ja_JP">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}"><meta property="og:image" content="{BASE}og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="../favicon.ico"><link rel="stylesheet" href="style.css?v={style_hash}">
<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False).replace('</', '<\\/')}</script>
<script src="app.js?v={app_hash}" defer></script>
</head><body>
<a class="skip" href="#main">本文へ</a>
<header class="site-header"><div class="header-inner">
<a class="wordmark" href="../" aria-label="くらんぽのトップへ"><img src="../assets/kuranpo-logo.svg" alt="鎌・くらんぽ" width="128" height="32"></a>
<nav class="header-nav" aria-label="主要ナビゲーション"><a href="./">考察一覧</a><a href="../azumakagami/">全訳を読む</a><a class="desktop-nav" href="how-to-read.html">この考察の読み方</a></nav>
</div></header>
{body}
<footer class="site-footer"><div class="footer-inner"><div>
<p>史料を読み比べ、確認できることと残る問いを記す。くらんぽの『吾妻鏡』現代語訳に接続する考察シリーズです。</p>
<div class="footer-links"><a href="./">考察一覧</a><a href="how-to-read.html">読み方と編集方針</a><a href="sources.html">出典台帳</a><a href="../azumakagami/">吾妻鏡の全訳</a></div>
</div><dl><div><dt>編集</dt><dd>くらんぽ</dd></div><div><dt>初公開</dt><dd>{published_label}</dd></div><div><dt>最終更新</dt><dd>{modified_label}</dd></div></dl></div></footer>
</body></html>\n'''

def crumb(current=None):
    tail = f'<span aria-current="page">{esc(current)}</span>' if current else '<span aria-current="page">吾妻鏡の考察</span>'
    middle = '<a href="./">吾妻鏡の考察</a><span aria-hidden="true">／</span>' if current else ''
    return f'<nav class="breadcrumbs" aria-label="パンくず"><a href="../">くらんぽ</a><span aria-hidden="true">／</span>{middle}{tail}</nav>'

def render_index(studies):
    categories = list(dict.fromkeys(s['category'] for s in studies))
    buttons = ''.join(f'<button type="button" data-filter="{esc(c)}" aria-pressed="{str(i == 0).lower()}">{esc(c)}</button>' for i, c in enumerate(['すべて'] + categories))
    cards = []
    for i, s in enumerate(studies, 1):
        search = ' '.join([s['title'], s['summary'], s['period'], s['category']] + [x['work'] for x in s['sources']])
        cards.append(f'''<article class="study-card" data-study data-category="{esc(s['category'])}" data-search="{esc(search)}">
<div class="card-meta"><span>{esc(s['period'])}　{esc(s['category'])}</span><span class="card-no">{i:02}</span></div>
<h3><a href="{esc(s['slug'])}.html">{esc(s['title'])}</a></h3><p>{esc(s['summary'])}</p>
<div class="card-foot"><span>{len(s['claims'])}の論点 · {len(s['sources'])}の参照箇所</span><a href="{esc(s['slug'])}.html" aria-label="{esc(s['title'])}を読む">考察を読む →</a></div></article>''')
    body = f'''<main id="main" class="shell">{crumb()}
<section class="hero"><div><p class="eyebrow">史料と考察　第一集</p><h1><span>吾妻鏡を</span><span>読み解く。</span></h1></div>
<div class="hero-copy"><p>同じ出来事を、別の記録はどう書いたか。<br>日付、言葉、そして知らせの届き方から、<br>記された歴史をもう一度たしかめます。</p>
<div class="hero-meta"><span><b>{len(studies)}</b>の問い</span><span><b>{sum(len(s['claims']) for s in studies)}</b>の論点</span></div></div></section>
<p class="intro-note">『大日本史料』などを手がかりに、原史料と研究を読み比べる試作版です。各記事に、実際に確認した資料の範囲と、まだ判断できない点を示しています。</p>
<div class="section-top"><h2>問いから読む</h2><p id="result-count" role="status" aria-live="polite">{len(studies)}件の考察</p></div>
<div class="filter-bar"><div class="filters" aria-label="題材で絞り込む">{buttons}</div><label class="search" for="study-search">記事を探す<input id="study-search" type="search" placeholder="人物・史料・ことば" autocomplete="off"></label></div>
<div class="cards">{''.join(cards)}</div><p id="no-results" class="zero" hidden>該当する考察がありません。ことばや題材を変えてみてください。</p>
<aside class="method-banner"><div><h2>一致した記録も、<br>その伝わり方を読む。</h2><a class="text-link" href="how-to-read.html">この考察の読み方 →</a></div><p>二つの史料に同じことが書かれていても、同じ知らせを記した可能性があります。このシリーズでは、記述の一致と情報の独立性を分け、根拠から言える範囲を確かめます。出典は各記事の末尾からたどれます。</p></aside>
</main>'''
    return layout(TITLE, '吾妻鏡と大日本史料・玉葉などを読み比べる史料考察。合戦、政治、寺社、地震や飢饉を、確認した記録と残る問いから読む。', body, 'index.html', 'CollectionPage', {'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(studies), 'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': s['title'], 'url': PUBLIC + s['slug'] + '.html'} for i, s in enumerate(studies, 1)]}})

def render_study(s, studies):
    mapping = {x['source_id']: i for i, x in enumerate(s['sources'], 1)}
    toc = ''.join(f'<li><a href="#{esc(x["id"])}">{esc(x["heading"])}</a></li>' for x in s['sections'])
    sections = ''.join(f'<section id="{esc(x["id"])}"><h2>{esc(x["heading"])}</h2>{"".join(paragraph(p, mapping) for p in x["paragraphs"])}</section>' for x in s['sections'])
    quotes = []
    for q in s.get('quotes', []):
        quotes.append(f'<div class="quote-box"><h3>{esc(q["label"])}</h3><blockquote>{esc(q["text"])}</blockquote><p>{esc(q.get("locator", ""))}{refs([q["source_id"]], mapping)}</p></div>')
    claims = []
    for c in s['claims']:
        claims.append(f'''<article class="claim" id="{esc(c['claim_id'])}"><h3>{esc(c['question'])}</h3><p>{rich(c['finding'])}{refs(c['source_ids'], mapping)}</p><div class="claim-detail"><span>記述の関係　{esc(c['relation'])}</span><span>情報の独立性　{esc(c['independence'])}</span><span>判断　{esc(c['judgement'])}</span></div><p class="limitation">{esc(c.get('limitation', ''))}</p></article>''')
    sources = []
    for src in s['sources']:
        details = ' ／ '.join(str(x) for x in [src.get('edition'), src.get('locator'), src.get('source_date')] if x)
        extra_links = ''.join(f'<a class="source-link" href="{esc(url)}">該当版面 {i} を開く ↗</a>' for i, url in enumerate(src.get('image_urls', []), 1) if url != src['url']) if src['access_level'] in ['edition_image', 'manuscript_image'] else ''
        sources.append(f'''<li id="source-{esc(src['source_id'])}"><span class="source-status">{esc(LEVELS[src['access_level']])}</span><h3>{esc(src.get('title') or src['work'])}</h3><p>{esc(details)}</p><p>{source_note(src.get('verification_note', ''), mapping)}</p><p>{source_note(src.get('independence_note', ''), mapping)}</p><a class="source-link" href="{esc(src['url'])}">資料・確認した掲載箇所を開く ↗</a>{extra_links}</li>''')
    related_items = ''.join(f'<li><a href="{esc(x.get("url") or "../" + x["path"])}">{esc(x["title"])}</a>{"　" + esc(x["source_date"]) if x.get("source_date") else ""}</li>' for x in s.get('related_episodes', []))
    related = '<section class="related"><h2>吾妻鏡の全訳へ</h2><ul>' + related_items + '</ul></section>' if related_items else '<section class="related"><h2>吾妻鏡の全訳へ</h2><p><a href="../azumakagami/">公開中の全訳を目次から読む →</a></p><p class="ledger-note">この考察の該当時期への個別リンクは、全訳の公開に合わせて追加します。</p></section>'
    position = studies.index(s)
    prev = studies[position-1] if position > 0 else None
    nxt = studies[position+1] if position+1 < len(studies) else None
    previous = f'<a href="{esc(prev["slug"])}.html">← {esc(prev["title"])}</a>' if prev else '<a href="./">← 考察一覧</a>'
    following = f'<a href="{esc(nxt["slug"])}.html">{esc(nxt["title"])} →</a>' if nxt else '<a href="./">考察一覧 →</a>'
    body = f'''<main id="main" class="article-shell">{crumb(s['category'])}
<article><header class="article-head"><p class="eyebrow">史料と考察　{esc(s['id'])}</p><h1>{esc(s['title'])}</h1><div class="article-sub"><span>{esc(s['period'])}</span><span>{esc(s['category'])}</span><span>考察・編集　くらんぽ</span><span>試作版</span></div></header>
<p class="lead">{esc(s['question'])}</p><aside class="takeaway"><h2>今回の考察</h2><p>{rich(s['conclusion'])}</p></aside>
<p class="scope-note">確認の範囲　{esc(s['scope_note'])}</p>
<details class="toc"><summary>この記事の目次</summary><ol>{toc}<li><a href="#claims">論点ごとの確認結果</a></li><li><a href="#sources">出典と確認した範囲</a></li></ol></details>
{'<div class="quote-grid">' + ''.join(quotes) + '</div>' if quotes else ''}<div class="body-copy">{sections}</div>
<section class="claims" id="claims"><h2>論点ごとの確認結果</h2>{''.join(claims)}</section>
<section class="unresolved" id="unresolved"><h2>残る問い</h2><ul>{''.join('<li>' + esc(x) + '</li>' for x in s['unresolved'])}</ul></section>
<section class="sources" id="sources"><h2>出典と確認した範囲</h2><p class="ledger-note">確認段階は、今回閲覧した媒体を示します。史料の信頼度を採点したものではありません。<a href="how-to-read.html#verification">表示の意味</a></p><ol class="source-list">{''.join(sources)}</ol></section>
{related}<p class="ledger-note">AIを用いて調査・整理・執筆しています。史料の記述、研究を介した確認、今回の考察を分けて記載しました。<a href="how-to-read.html">編集方針</a></p>
</article><nav class="article-nav" aria-label="考察の前後">{previous}{following}</nav></main>'''
    return layout(s['title'], s['summary'], body, s['slug'] + '.html', extra={'citation': [x['url'] for x in s['sources']], 'temporalCoverage': s.get('year', ''), 'datePublished': s['published'], 'dateModified': s['modified']})

def render_method():
    body = f'''<main id="main" class="plain-page">{crumb('読み方と編集方針')}<header class="article-head"><p class="eyebrow">史料と考察</p><h1>この考察の読み方</h1></header>
<p>『吾妻鏡』の記述を、ほかの史料と研究に照らして読むためのシリーズです。読者が根拠に戻り、どこまで言えるかを一緒に確かめられる形を目指します。</p>
<h2>一つの事件を、いくつかの問いに分ける</h2><p>出来事の日付が確かめられても、当事者の動機まで確かめられるとは限りません。記事では「いつ起きたか」「誰が記したか」「何を根拠に説明できるか」を分け、論点ごとに結果を示します。</p>
<h2>『大日本史料』の使い方</h2><p>『大日本史料』は、事件の概要を示す綱文と、その根拠となるさまざまな史料を編纂したものです。比較する際は、収録された個々の史料に戻ります。そこに再録された『吾妻鏡』を、独立した別の裏付けとして数えません。</p><p>二つの史料が一致していても、同じ知らせや文書を記した場合があります。また、京都の日記に記録された日が、鎌倉で出来事が起きた日と同じとは限りません。記事の日付、情報が届いた日、出来事の日を読み分けます。</p>
<h2 id="verification">「確認した範囲」の意味</h2><table><thead><tr><th>表示</th><th>実際に確かめたもの</th></tr></thead><tbody><tr><td>写本画像で確認</td><td>写本の該当画像を閲覧しました。ほかの写本との異同まで確定したという意味ではありません。</td></tr><tr><td>刊本画像で確認</td><td>刊本や『大日本史料』の再録版面を閲覧しました。元の史料そのものを実見したこととは区別します。</td></tr><tr><td>公開翻刻で確認</td><td>機関等が公開した、活字に起こされた本文を読みました。</td></tr><tr><td>編纂物の引用で確認</td><td>年表稿などが掲載する原文の抜粋を読みました。引用元の全文・画像を確認したこととは分けています。</td></tr><tr><td>研究の引用で確認</td><td>研究論文などに示された引用を読みました。そこに参照される原本の直接確認とは分けています。</td></tr><tr><td>研究本文で確認</td><td>現代の研究や報告の該当本文を読みました。当時の独立した証言とは区別します。</td></tr><tr><td>OCR候補・原文未確定</td><td>機械による文字認識の候補です。字形や読み順を確認する前の段階です。</td></tr><tr><td>書誌・所在を確認</td><td>資料の所在や公開基盤の説明を確かめた段階です。事件を伝える史料本文の根拠として扱いません。</td></tr></tbody></table>
<h2>三つの観点を分ける</h2><ul><li><strong>記述の関係</strong>　何が一致し、どこが異なるか。</li><li><strong>情報の独立性</strong>　別々の見聞か、同じ知らせに由来するか。</li><li><strong>判断</strong>　支持できるか、可能性にとどまるか、判断を留保するか。</li></ul><p>比較材料を発見できなかった場合は、その調査範囲を記します。「今回は確認できない」と「史料が存在しない」を区別します。</p>
<h2>全訳と考察の関係</h2><p>現代語訳は『吾妻鏡』に何が書かれているかを伝えます。考察は、その記述から歴史上の出来事について何を言えるかを検討します。各記事から関連する全訳へ進めます。史料の日付は原暦を基本とし、記事の公開日と分けて表示します。</p>
<h2>試作版として公開する範囲</h2><p>最初の十テーマでは、合戦・政治だけでなく、寺社、地震、飢饉なども扱います。確認した本文や引用を根拠に執筆し、原本確認や研究史の検討が残る箇所は明示しました。未解決点は今後の改訂対象です。</p><p>AIを用いて資料の探索・整理と執筆を行っています。複数のAIの見解が一致しても、独立した史料の裏付けや専門家の査読とは扱いません。</p>
<h2>出典と画像</h2><p>記事の末尾に、書名、使用した版、巻頁や条日付、確認経路を示します。画像は機関が公開する参照先へ案内し、資料ごとの利用条件に従います。</p><ul><li><a href="https://wwwap.hi.u-tokyo.ac.jp/ships/w61/search">東京大学史料編纂所　大日本史料総合データベース</a></li><li><a href="https://www.hi.u-tokyo.ac.jp/faq/reuse/">東京大学史料編纂所　史料画像データの利用条件</a></li><li><a href="sources.html">今回の出典台帳を読む・ダウンロードする</a></li></ul>
<p><a href="./">← 十の問いを読む</a></p></main>'''
    return layout('この考察の読み方', '吾妻鏡の史料考察で、記述の一致・情報の独立性・判断の到達点をどう区別するか。本文や画像、研究論文を通して確認した範囲を説明します。', body, 'how-to-read.html')

def render_sources(studies, catalog):
    rows = ''.join(f'<tr><td><a href="{esc(s["slug"])}.html#sources">{esc(s["title"])}</a></td><td>{len(s["sources"])}</td><td>{esc("・".join(dict.fromkeys(LEVELS[x["access_level"]] for x in s["sources"])))}</td></tr>' for s in studies)
    resources = ''.join(f'<li><a href="{esc(r["url"])}">{esc(r["title"])}</a><p>{esc(r["role"])}。{esc(r["note"])}</p></li>' for r in catalog['resources'])
    body = f'''<main id="main" class="plain-page">{crumb('出典台帳')}<header class="article-head"><p class="eyebrow">史料と考察</p><h1>出典に戻る。</h1></header><p>記事で確認した史料の位置と、そこから検討した論点をまとめています。ダウンロードした台帳でも、出典の確認段階と留保を確認できます。</p>
<div class="download-row"><a href="sources.csv" download>出典台帳 CSV</a><a href="claims.csv" download>論点台帳 CSV</a><a href="studies.json" download>記事・根拠データ JSON</a></div><p class="ledger-note">CSVは日本語対応の表計算ソフトで開けます。原画像やOCR全文を配布するものではありません。</p>
<h2>記事ごとの出典</h2><table><thead><tr><th>考察</th><th>参照箇所</th><th>確認した媒体</th></tr></thead><tbody>{rows}</tbody></table><h2>調査の入口</h2><ul>{resources}</ul><p><a href="how-to-read.html#verification">確認段階の表示について →</a></p></main>'''
    return layout('出典台帳', '吾妻鏡の史料考察で使用した出典箇所・論点・確認状況の台帳。CSVとJSONで参照できます。', body, 'sources.html')

def make_csv(rows, fieldnames):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return '\ufeff' + stream.getvalue()

def validate(studies):
    assert studies, 'No studies'
    assert len({s['id'] for s in studies}) == len(studies), 'Duplicate study ID'
    assert len({s['slug'] for s in studies}) == len(studies), 'Duplicate slug'
    for s in studies:
        assert re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', s['slug']), s['slug']
        for key in ['title', 'category', 'period', 'question', 'summary', 'conclusion', 'scope_note', 'sections', 'claims', 'sources', 'unresolved']:
            assert s.get(key), f'{s["id"]} missing {key}'
        ids = {x['source_id'] for x in s['sources']}
        assert len(ids) == len(s['sources']), f'{s["id"]} duplicate source IDs'
        assert len({x['id'] for x in s['sections']}) == len(s['sections']), 'Duplicate section ID'
        for src in s['sources']:
            assert src['access_level'] in LEVELS, src['source_id']
            assert re.match(r'^https?://', src['url']) and 'example.invalid' not in src['url'], src['url']
            assert src.get('locator') and src.get('verification_note'), src['source_id']
        for section in s['sections']:
            for p in section['paragraphs']:
                if isinstance(p, dict):
                    assert set(p.get('source_ids', [])) <= ids, f'{s["id"]} dangling paragraph source'
        for claim in s['claims']:
            assert claim['source_ids'] and set(claim['source_ids']) <= ids, f'{s["id"]} dangling claim source'
        for quote in s.get('quotes', []):
            assert quote['source_id'] in ids, 'Dangling quote source'

def outputs(studies, catalog):
    files = {'index.html': render_index(studies), 'how-to-read.html': render_method(), 'sources.html': render_sources(studies, catalog)}
    files.update({s['slug'] + '.html': render_study(s, studies) for s in studies})
    files['studies.json'] = dump({'schema_version': 1, 'title': TITLE, 'modified': DATE, 'studies': studies})
    source_rows = []
    claim_rows = []
    for s in studies:
        for src in s['sources']:
            source_rows.append({'考察ID': s['id'], '考察': s['title'], '出典ID': src['source_id'], '史料・文献': src['work'], '使用版': src.get('edition') or '未確認', '該当箇所': src['locator'], '史料の日付': src.get('source_date') or '', '確認段階': LEVELS[src['access_level']], '確認内容': src.get('verification_note', ''), '独立性について': src.get('independence_note', ''), '参照URL': src['url']})
        for c in s['claims']:
            claim_rows.append({'考察ID': s['id'], '論点ID': c['claim_id'], '問い': c['question'], '確認結果': c['finding'], '記述の関係': c['relation'], '情報の独立性': c['independence'], '判断': c['judgement'], '留保': c.get('limitation', ''), '出典ID': '|'.join(c['source_ids'])})
    files['sources.csv'] = make_csv(source_rows, list(source_rows[0]))
    files['claims.csv'] = make_csv(claim_rows, list(claim_rows[0]))
    return files

def main():
    global DATE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = json.loads((NOTES / 'studies.json').read_text())
    DATE = data['modified']
    studies = data['studies']
    catalog = json.loads((NOTES / 'catalog.json').read_text())
    validate(studies)
    generated = outputs(studies, catalog)
    mismatches = []
    for path, text in generated.items():
        target = OUT / path
        if args.check:
            if not target.exists() or target.read_text(encoding='utf-8') != text.replace('\r\n', '\n'):
                mismatches.append(path)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding='utf-8', newline='')
    if mismatches:
        raise SystemExit('Generated content differs: ' + ', '.join(mismatches))
    print(json.dumps({'mode': 'check' if args.check else 'write', 'studies': len(studies), 'claims': sum(len(s['claims']) for s in studies), 'source_records': sum(len(s['sources']) for s in studies), 'html_pages': sum(p.endswith('.html') for p in generated), 'files': len(generated)}, ensure_ascii=False))

if __name__ == '__main__':
    main()
