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
from azuma_hosted_assets import share_card_name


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
            "scripts/azuma_hosted_assets.py",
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
        catalog_path = self.site / "notes/azumakagami/discovery.json"
        catalog = json.loads(catalog_path.read_text())
        local_issue = next(issue for issue in reversed(issues) if "hosted_images" not in catalog[issue.name])
        next_stem = f"{int(latest.stem) + 1:03}"
        next_name = next_stem + ".html"
        draft = latest.read_text()
        original_article = Page(draft).root.find(".//article")
        image_name = original_article.find(".//figure[@class='episode-print']/img").attrib["src"]
        local_article = Page(local_issue.read_text()).root.find(".//article")
        local_image = book / local_article.find(".//figure[@class='episode-print']/img").attrib["src"]
        with local_image.open("rb") as handle:
            image_bytes = handle.read()
        focus_y = catalog[local_issue.name].get("focus_y", 0.5)
        local_card = book / "cards" / share_card_name(local_issue.stem, image_bytes, focus_y)
        draft = draft.replace(f'data-episode="{latest.name}"', f'data-episode="{next_name}"')
        draft = draft.replace('data-title="' + escape(original_article.attrib["data-title"], quote=True) + '"',
                              f'data-title="第{next_stem}話　生成器検証用"')
        draft = re.sub(r'<h1\b[^>]*>.*?</h1>', '<h1>生成器検証用</h1>', draft, count=1, flags=re.S)
        draft = draft.replace(f'src="{image_name}"', f'src="{next_stem}-fixture.webp"')
        nav = r'<nav class="nav" aria-label="前後の話">.*?</nav>'
        draft = re.sub(nav, f'<nav class="nav" aria-label="前後の話"><a href="{latest.name}">前の話</a><a href="./">目次</a></nav>', draft)
        (book / next_name).write_text(draft)
        shutil.copy2(local_image, book / f"{next_stem}-fixture.webp")
        shutil.copy2(local_card, local_card.with_name(share_card_name(next_stem, image_bytes, focus_y)))
        previous = f'<a href="{issues[-2].name}">前の話</a>' if len(issues) > 1 else ""
        latest.write_text(re.sub(nav, f'<nav class="nav" aria-label="前後の話">{previous}<a href="./">目次</a><a href="{next_name}">次の話</a></nav>', latest.read_text()))
        index = book / "index.html"
        source = index.read_text()
        last_toc = list(re.finditer(r'<ol class="toc">.*?</ol>', source, re.S))[-1]
        insertion = last_toc.end() - len("</ol>")
        index.write_text(source[:insertion] + f'<li><a href="{next_name}"><strong>生成器検証用</strong></a></li>' + source[insertion:])

        catalog[next_name] = dict(catalog[latest.name], summary="公開しない生成器の確認用複製。", focus_y=focus_y)
        catalog[next_name].pop("hosted_images", None)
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

    def test_hosted_images_keep_other_pages_and_regenerate_metadata_without_local_images(self):
        book = self.site / "azumakagami"
        catalog_path = self.site / "notes/azumakagami/discovery.json"
        catalog = json.loads(catalog_path.read_text())
        name = next(name for name in catalog if name != "index.html" and "hosted_images" not in catalog[name])
        page = book / name
        number = int(page.stem)
        html = page.read_text()
        parsed = Page(html).root
        image = parsed.find(".//figure[@class='episode-print']/img")
        art = book / image.attrib["src"]
        card_url = parsed.find(".//meta[@property='og:image']").attrib["content"]
        card = book / card_url.removeprefix(BASE)

        def record(image_file, path, width, height, mime):
            payload = image_file.read_bytes()
            return dict(path=path, sha256=hashlib.sha256(payload).hexdigest(),
                        bytes=len(payload), width=width, height=height, mime=mime)

        digest = hashlib.sha256(art.read_bytes()).hexdigest()[:12]
        hosted_art = record(art, f"episodes/{art.stem}-{digest}.webp",
                            int(image.attrib["width"]), int(image.attrib["height"]), "image/webp")
        hosted_card = record(card, f"cards/{card.name}", 1200, 630, "image/jpeg")
        base = "https://djnaoyaman.github.io/kuranpo-azumakagami-images/"
        catalog[name]["hosted_images"] = dict(asset_base=base, illustration=hosted_art, share_card=hosted_card)
        catalog_path.write_text(json.dumps(catalog, ensure_ascii=False))
        page.write_text(html.replace(f'src="{art.name}"', f'src="{base}{hosted_art["path"]}"', 1))
        art.unlink()
        card.unlink()
        original_pages = self.public_html()
        self.generate("--write")
        self.generate("--check")
        result = self.public_html()
        self.assertEqual([other for other in original_pages if result[other] != original_pages[other]], [name])
        head = Page(page.read_text()).root.find("head")
        self.assertEqual(head.find("meta[@property='og:image']").attrib["content"], base + hosted_card["path"])
        self.assertEqual(head.find("meta[@name='twitter:image']").attrib["content"], base + hosted_card["path"])
        self.assertEqual(int(Page(page.read_text()).root.find(".//article").attrib["data-episode"].split(".")[0]), number)


if __name__ == "__main__":
    unittest.main()
