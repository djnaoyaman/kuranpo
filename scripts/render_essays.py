#!/usr/bin/env python3
"""Build the static essay pages, their index entries and their sharing cards."""
import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import tomllib
from xml.etree import ElementTree as ET

from generate_editorial_ogp import card_svg, essay_card, export_png
from check_essay_voice import check_reviews

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://djnaoyaman.github.io/kuranpo/'
SERIES = 'くらんぽ随筆'
AUTHOR = {'@type': 'Person', 'name': 'クランポック',
          'url': 'https://djnaoyaman.github.io/profile.html', 'description': '鎌・くらんぽの編者。'}
LIST = re.compile(r'(<section\b[^>]*\bid="essays"[^>]*>\s*<header>.*?</header>\s*<ul class="read-list">\n)(.*?)(  </ul>\s*</section>)', re.S)


def jp_date(d):
    return f'{d.year}年{d.month}月{d.day}日'


def read_essay(path):
    data = tomllib.loads(path.read_text())
    slug = re.fullmatch(r'\d+-(essay-[a-z0-9]+(?:-[a-z0-9]+)*)', path.stem)
    if not slug:
        raise ValueError(f'{path.name}: use a numeric issue number followed by the essay slug')
    for key in ('title', 'summary', 'description', 'prose', 'walk', 'sources'):
        if not data[key].strip():
            raise ValueError(f'{path.name}: missing {key}')
    if 'heading_parts' in data:
        parts = data['heading_parts']
        if (not isinstance(parts, list) or not parts or
                any(not isinstance(part, str) or not part for part in parts) or
                ''.join(parts) != data['title']):
            raise ValueError(f'{path.name}: heading_parts must reproduce title exactly')
    for key, selector in [('prose', 'p//strong'), ('walk', 'p//a[@href]'), ('sources', 'li//a[@href]')]:
        if ET.fromstring('<section>'+data[key]+'</section>').find(selector) is None:
            raise ValueError(f'{path.name}: missing {selector} in {key}')
    return slug[1], data


def article(page, slug, data, modified, version):
    title, desc, published = data['title'], data['description'], data['published']
    schema = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title,
              'articleSection': SERIES, 'description': desc, 'datePublished': published.isoformat(),
              'dateModified': modified.isoformat(), 'inLanguage': 'ja',
              'mainEntityOfPage': f'{BASE}{slug}.html', 'image': f'{BASE}ogp/{slug}.png?v={version}',
              'author': AUTHOR}
    heading = ''.join('<span class="essay-title-part">'+escape(part)+'</span>'
                      for part in data['heading_parts']) if 'heading_parts' in data else escape(title)
    values = {'TITLE': escape(title), 'HEADING': heading, 'DESCRIPTION': escape(desc), 'SLUG': slug,
              'CARD_VERSION': version, 'PUBLISHED': published.isoformat(),
              'PUBLICATION_LABEL': jp_date(published), 'MODIFIED_LABEL': jp_date(modified),
              'SCHEMA': json.dumps(schema, ensure_ascii=False, indent=2).replace('<', r'\u003c')}
    for key, indent in [('prose', 6), ('walk', 6), ('sources', 8)]:
        values[key.upper()] = '\n'.join(' '*indent+line for line in data[key].strip().splitlines())
    return re.sub(r'@@([A-Z_]+)@@', lambda match: values[match[1]], page)


def index_entry(slug, data):
    return (f'    <li><a href="{slug}.html">\n'
            f'      <span class="rd-t">{escape(data["title"])}</span>\n'
            f'      <span class="rd-d">{escape(data["summary"])}</span>\n'
            '      <span class="rd-go" aria-hidden="true">→</span>\n    </a></li>\n')


def save_text(path, content, check):
    if path.exists() and path.read_text() == content:
        return
    if check:
        raise ValueError(f'Generated file needs updating: {path.relative_to(ROOT)}')
    path.write_text(content)


def sharing_card(slug, data, check):
    svg = ROOT/'ogp/source'/f'{slug}.svg'
    png = ROOT/'ogp'/f'{slug}.png'
    drawing = card_svg(slug, essay_card(data))
    header = bytes.fromhex('89504e470d0a1a0a0000000d49484452000004b000000276')
    if svg.is_file() and svg.read_text() == drawing and png.is_file() and png.read_bytes().startswith(header):
        return
    if check:
        raise ValueError(f'Sharing card needs updating: {slug}')
    with TemporaryDirectory(dir=png.parent) as work:
        src, dest = Path(work)/'card.svg', Path(work)/'card.png'
        src.write_text(drawing)
        export_png(src, dest)
        dest.replace(png)
        src.replace(svg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    template = (ROOT/'scripts/templates/essay.tmpl').read_text()
    manifest = json.loads((ROOT/'page-updates.json').read_text())['pages']
    entries = []
    slugs = set()
    manuscripts = []
    originals = sorted((ROOT/'notes/essays').glob('*.toml'), key=lambda p: int(p.name.split('-')[0]), reverse=True)
    for path in originals:
        slug, data = read_essay(path)
        if slug in slugs:
            raise ValueError(f'Duplicate article address: {slug}')
        slugs.add(slug)
        manuscripts.append((path, slug, data))
    # Check every manuscript before generating even the first article or card.
    check_reviews(ROOT, manuscripts)
    for path, slug, data in manuscripts:
        route = f'{slug}.html'
        modified = date.fromisoformat(manifest[route]['modified']) if route in manifest else data['published']
        version = data.get('card_version', data['published'].strftime('%Y%m%d'))
        sharing_card(slug, data, check)
        save_text(ROOT/route, article(template, slug, data, modified, version), check)
        entries.append(index_entry(slug, data))
    if not entries or {p.stem for p in ROOT.glob('essay-*.html')} != slugs:
        raise ValueError('Published essays and source manuscripts must correspond')
    index = ROOT/'index.html'
    html, count = LIST.subn(lambda m: m[1]+''.join(entries)+m[3], index.read_text())
    if count != 1:
        raise ValueError('Expected one essay list on the homepage')
    save_text(index, html, check)
    print(f'OK: {len(entries)} essays, sharing cards and homepage entries')


if __name__ == '__main__':
    main()
