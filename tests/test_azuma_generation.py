"""Protect saved paragraph URLs and future issues without creating a public draft."""
import hashlib
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from azuma_discovery import BASE, Page


def reading_identity(path):
    """The rendered interface must leave every saved passage and its prose intact."""
    root = Page(path.read_text()).root
    article = root.find(".//article")
    if article is None:
        return None
    passages = []
    for node in article.iter():
        if "data-passage" not in node.attrib:
            continue
        words = next(child for child in node.iter() if "words" in child.get("class", "").split())
        passages.append((node.attrib["id"], ET.tostring(words, encoding="unicode")))
    return article.attrib, passages


class AzumaGenerationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kuranpo-reader-generation-")
        self.addCleanup(self.temp.cleanup)
        self.site = Path(self.temp.name)
        shutil.copytree(ROOT / "azumakagami", self.site / "azumakagami")
        for relative in (
            "index.html", "sitemap.xml", "scripts/azuma_discovery.py", "scripts/azuma_frame.py",
            "notes/azumakagami/discovery.json", "notes/azumakagami/reading-anchors.json",
            "notes/azumakagami/chapters.json",
        ):
            target = self.site / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)

    def generate(self, mode, success=True):
        result = subprocess.run(
            [sys.executable, str(self.site / "scripts/azuma_discovery.py"), mode],
            cwd=self.site, capture_output=True, text=True,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, "壊れた読書ページを生成器が受け入れました")
        return result

    def public_html(self):
        return {path.name: path.read_bytes() for path in (self.site / "azumakagami").glob("*.html")}

    def assert_current_assets(self):
        book = self.site / "azumakagami"
        versions = {name: hashlib.sha256((book / name).read_bytes()).hexdigest()[:12]
                    for name in ("reading.css", "reading.js")}
        for path in book.glob("*.html"):
            with self.subTest(page=path.name):
                source = path.read_text()
                for name, version in versions.items():
                    self.assertEqual(source.count(f'{name}?v={version}"'), 1)
                self.assertEqual(source.count('src="reading.js'), 1)
                self.assertEqual(source.count('href="reading.css'), 1)

    def test_regeneration_preserves_prose_and_revises_both_asset_urls(self):
        book = self.site / "azumakagami"
        identities = {path.name: reading_identity(path) for path in book.glob("*.html")}
        self.generate("--write")
        self.generate("--check")
        self.assert_current_assets()
        for path in book.glob("*.html"):
            self.assertEqual(reading_identity(path), identities[path.name], path.name)

        before = self.public_html()
        for name in ("reading.css", "reading.js"):
            with (book / name).open("a") as asset:
                asset.write("\n/* generation test asset revision */\n")
        self.assertIn("生成内容が古い", self.generate("--check", success=False).stderr)
        self.generate("--write")
        self.generate("--check")
        self.assert_current_assets()
        self.assertTrue(all(before[name] != contents for name, contents in self.public_html().items()))
        generated = self.public_html()
        self.generate("--write")
        self.assertEqual(self.public_html(), generated)

    def test_published_anchor_and_episode_identifiers_are_protected(self):
        path = self.site / "azumakagami/001.html"
        original = path.read_text()
        for before, after, expected in (
            ('id="p-01"', 'id="p-99"', "公開済みの段落IDを維持"),
            ('data-episode="001.html"', 'data-episode="004.html"', "話の識別子"),
        ):
            with self.subTest(change=after):
                path.write_text(original.replace(before, after, 1))
                sources = self.public_html()
                self.assertIn(expected, self.generate("--write", success=False).stderr)
                self.assertEqual(self.public_html(), sources)
        path.write_text(original)

    def test_shared_reader_attachment_points_cannot_disappear(self):
        for name, before, after, expected in (
            ("001.html", 'class="headline"', 'class="missing-headline"', "読書カードの取り付け位置"),
            ("index.html", "data-resume", "data-resume-removed", "続きを読むリンクの互換位置"),
            ("index.html", 'href="./#bookmarks"', 'href="./"', "目次・しおりへの通常リンク"),
        ):
            with self.subTest(page=name, change=after):
                path = self.site / "azumakagami" / name
                original = path.read_text()
                path.write_text(original.replace(before, after, 1))
                self.assertIn(expected, self.generate("--write", success=False).stderr)
                path.write_text(original)

    def test_next_issue_clone_in_temporary_site_reuses_reader_and_keeps_anchors(self):
        book = self.site / "azumakagami"
        issues = sorted(book.glob("[0-9]*.html"), key=lambda path: int(path.stem))
        latest = issues[-1]
        next_stem = f"{int(latest.stem) + 1:03}"
        next_name = next_stem + ".html"
        draft = latest.read_text()
        original_article = Page(draft).root.find(".//article")
        image_name = original_article.find(".//figure[@class='episode-print']/img").attrib["src"]
        draft = draft.replace(f'data-episode="{latest.name}"', f'data-episode="{next_name}"')
        draft = draft.replace('data-title="' + escape(original_article.attrib["data-title"], quote=True) + '"',
                              f'data-title="第{next_stem}話　生成器検証用"')
        draft = re.sub(r'<h1\b[^>]*>.*?</h1>', '<h1>生成器検証用</h1>', draft, count=1, flags=re.S)
        draft = draft.replace(f'src="{image_name}"', f'src="{next_stem}-fixture.webp"')
        nav = r'<nav class="nav" aria-label="前後の話">.*?</nav>'
        draft = re.sub(nav, f'<nav class="nav" aria-label="前後の話"><a href="{latest.name}">前の話</a><a href="./">目次</a></nav>', draft)
        (book / next_name).write_text(draft)
        shutil.copy2(book / image_name, book / f"{next_stem}-fixture.webp")
        for card in (book / "cards").glob(latest.stem + "-*.jpg"):
            shutil.copy2(card, card.with_name(card.name.replace(latest.stem + "-", next_stem + "-", 1)))
        previous = f'<a href="{issues[-2].name}">前の話</a>' if len(issues) > 1 else ""
        latest.write_text(re.sub(nav, f'<nav class="nav" aria-label="前後の話">{previous}<a href="./">目次</a><a href="{next_name}">次の話</a></nav>', latest.read_text()))
        index = book / "index.html"
        source = index.read_text()
        last_toc = list(re.finditer(r'<ol class="toc">.*?</ol>', source, re.S))[-1]
        insertion = last_toc.end() - len("</ol>")
        index.write_text(source[:insertion] + f'<li><a href="{next_name}"><strong>生成器検証用</strong></a></li>' + source[insertion:])

        catalog_path = self.site / "notes/azumakagami/discovery.json"
        catalog = json.loads(catalog_path.read_text())
        catalog[next_name] = dict(catalog[latest.name], summary="公開しない生成器の確認用複製。")
        catalog_path.write_text(json.dumps(catalog, ensure_ascii=False))
        anchors_path = self.site / "notes/azumakagami/reading-anchors.json"
        anchors = json.loads(anchors_path.read_text())
        anchors[next_name] = list(anchors[latest.name])
        anchors_path.write_text(json.dumps(anchors, ensure_ascii=False))
        sitemap_path = self.site / "sitemap.xml"
        sitemap = ET.parse(sitemap_path)
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        row = ET.SubElement(sitemap.getroot(), ns + "url")
        ET.SubElement(row, ns + "loc").text = BASE + next_name
        ET.SubElement(row, ns + "lastmod").text = catalog[next_name]["modified"]
        sitemap.write(sitemap_path, encoding="unicode")

        identities = {path.name: reading_identity(path) for path in book.glob("*.html")}
        self.generate("--write")
        self.generate("--check")
        self.assert_current_assets()
        for path in book.glob("*.html"):
            self.assertEqual(reading_identity(path), identities[path.name], path.name)
        generated = self.public_html()
        self.generate("--write")
        self.assertEqual(self.public_html(), generated)
        self.assertEqual(reading_identity(book / next_name)[0]["data-episode"], next_name)


if __name__ == "__main__":
    unittest.main()
