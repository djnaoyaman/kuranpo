#!/usr/bin/env python3
"""Focused browser and link QA for the Azuma Kagami 305–334 release."""
from datetime import date, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urljoin, urlparse
import re

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:4173/azumakagami/"
SERIAL_START = date(2020, 4, 17)
SCREENSHOTS = ROOT / "notes/azumakagami/work/305-334/qa-screens"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def local_target(page_path: Path, value: str) -> Path | None:
    parsed = urlparse(value)
    if parsed.scheme or value.startswith(("mailto:", "tel:", "javascript:")):
        return None
    raw = parsed.path
    if not raw:
        return page_path
    if raw.startswith("/"):
        # Published root is /kuranpo/; the local checkout is that root.
        raw = raw.removeprefix("/kuranpo/").lstrip("/")
        return ROOT / raw
    return (page_path.parent / raw).resolve()


def check_static_links() -> int:
    checked = 0
    for number in range(305, 335):
        path = ROOT / f"azumakagami/{number:03d}.html"
        source = path.read_text()
        for value in re.findall(r'(?:href|src)="([^"]+)"', source):
            target = local_target(path, value)
            if target is None:
                continue
            if target.is_dir():
                target = target / "index.html"
            assert target.exists(), f"broken local reference {path.name}: {value}"
            checked += 1
        for fragment in re.findall(r'href="#([^"]+)"', source):
            assert re.search(rf'id="{re.escape(fragment)}"', source), f"missing fragment {path.name}#{fragment}"
    return checked


def main() -> None:
    link_count = check_static_links()
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 4173), QuietHandler)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                headless=True,
                executable_path="/workspace/scratch/9061c8761ce4/qa-browser/chrome-headless-shell-linux64/chrome-headless-shell",
            )
            page = browser.new_page()
            checked = 0
            images = set()
            errors: list[str] = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("response", lambda response: errors.append(f"{response.status} {response.url}")
                    if response.url.startswith("http://127.0.0.1:4173/") and response.status >= 400 else None)
            for width in (320, 375, 390, 430):
                page.set_viewport_size({"width": width, "height": 900})
                for number in range(305, 335):
                    page.goto(f"{ORIGIN}{number:03d}.html", wait_until="load")
                    page.wait_for_selector("body.reader-ready")
                    assert page.locator(".badge").filter(has_text="[新規連載]").count() == 1
                    assert page.locator("ruby").count() > 0
                    assert page.locator("ruby").count() == page.locator("ruby rt").count()
                    expected = (SERIAL_START + timedelta(days=number - 1)).isoformat()
                    stamp = page.locator(".series-hierarchy time[data-serial-date]")
                    assert stamp.count() == 1 and stamp.get_attribute("datetime") == expected
                    assert page.locator('.series-hierarchy a[href="./#chapter-2"]').count() == 1
                    image = page.locator(".episode-print img")
                    assert image.count() == 1
                    image.evaluate("node => node.decode()")
                    assert image.evaluate("node => node.naturalWidth >= 600 && node.naturalHeight >= 600")
                    if width == 320:
                        images.add(image.get_attribute("src"))
                    assert page.locator("[data-passage]").count() == page.locator("[data-passage] .mark").count()
                    assert page.locator('section.note[aria-label="訳者と次回予告"]').count() == 1
                    assert page.locator(".edition-info").count() == 1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    checked += 1
            assert len(images) == 30
            assert not errors, errors

            # Representative and boundary pages, plus all four requested index widths.
            for width in (320, 375, 390, 430):
                page.set_viewport_size({"width": width, "height": 900})
                page.goto(ORIGIN, wait_until="load")
                assert page.locator(".chapter-card").count() == 10
                assert page.locator('.chapter-card[data-chapter="2"] a[href="#chapter-2"]').count() == 1
                serials = page.locator(".toc .serial-date").evaluate_all("nodes => nodes.map(n => n.dateTime)")
                assert serials == [(SERIAL_START + timedelta(days=i)).isoformat() for i in range(334)]
                assert len(serials) == len(set(serials))
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=str(SCREENSHOTS / f"index-{width}.png"), full_page=True)
            for number in (305, 319, 334):
                page.set_viewport_size({"width": 390, "height": 900})
                page.goto(f"{ORIGIN}{number:03d}.html", wait_until="load")
                image = page.locator(".episode-print img")
                image.scroll_into_view_if_needed()
                image.evaluate("node => node.decode()")
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(path=str(SCREENSHOTS / f"episode-{number:03d}-390.png"), full_page=True)

            page.goto(f"{ORIGIN}334.html#p-01", wait_until="load")
            mark = page.locator("#p-01 .mark")
            mark.click()
            assert mark.get_attribute("aria-pressed") == "true"
            page.reload(wait_until="load")
            assert mark.get_attribute("aria-pressed") == "true"
            page.goto(f"{ORIGIN}304.html", wait_until="load")
            assert page.locator('nav.nav a[href="305.html"]').count() == 1
            page.goto(f"{ORIGIN}305.html", wait_until="load")
            assert page.locator('nav.nav a[href="304.html"]').count() == 1
            assert page.locator('nav.nav a[href="306.html"]').count() == 1
            page.goto(f"{ORIGIN}334.html", wait_until="load")
            assert page.locator('nav.nav a[href="333.html"]').count() == 1
            browser.close()
    finally:
        server.shutdown()
    print(f"PASS: {checked} responsive page views, 30 unique illustrations, {link_count} local references, ruby, serial dates, chapters, bookmarks, and navigation")


if __name__ == "__main__":
    main()
