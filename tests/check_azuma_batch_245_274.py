#!/usr/bin/env python3
"""Focused browser check for the Azuma Kagami 245–274 release and chapter/date retrofit."""
from datetime import date, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright

ORIGIN = "http://127.0.0.1:4173/azumakagami/"
CHROME = "/workspace/scratch/9061c8761ce4/qa-browser/chrome-headless-shell-linux64/chrome-headless-shell"
SERIAL_START = date(2020, 4, 17)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 4173), QuietHandler)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as runner:
            browser = runner.chromium.launch(headless=True, executable_path=CHROME)
            page = browser.new_page()
            checked = 0
            images = set()
            for width in (320, 402, 430, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                for number in range(245, 275):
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
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    checked += 1
            assert len(images) == 30

            page.set_viewport_size({"width": 402, "height": 844})
            page.goto(ORIGIN, wait_until="load")
            assert page.locator(".chapter-card").count() == 10
            assert page.locator('.chapter-card[data-chapter="1"] a[href="#chapter-1"]').count() == 1
            assert page.locator('.chapter-card[data-chapter="2"] a[href="#chapter-2"]').count() == 1
            assert page.locator('.chapter-card[data-chapter="3"] a').count() == 0
            assert page.locator("#chapter-1").count() == 1 and page.locator("#chapter-2").count() == 1
            serials = page.locator(".toc .serial-date").evaluate_all("nodes => nodes.map(n => n.dateTime)")
            # Later batches may already be present when this repair test is rerun.
            # Validate the complete live table instead of freezing the count at 274.
            assert len(serials) >= 274
            assert serials == [(SERIAL_START + timedelta(days=i)).isoformat() for i in range(len(serials))]
            assert len(serials) == len(set(serials))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            page.goto(f"{ORIGIN}274.html#p-01", wait_until="load")
            mark = page.locator("#p-01 .mark")
            mark.click()
            assert mark.get_attribute("aria-pressed") == "true"
            page.reload(wait_until="load")
            assert mark.get_attribute("aria-pressed") == "true"
            page.goto(f"{ORIGIN}244.html", wait_until="load")
            assert page.locator('nav.nav a[href="245.html"]').count() == 1
            page.goto(f"{ORIGIN}245.html", wait_until="load")
            assert page.locator('nav.nav a[href="244.html"]').count() == 1
            page.goto(f"{ORIGIN}274.html", wait_until="load")
            assert page.locator('nav.nav a[href="273.html"]').count() == 1
            browser.close()
    finally:
        server.shutdown()
    print(f"PASS: {checked} responsive pages, ruby, unique illustrations, serial dates, ten chapters, bookmarks, and navigation")


if __name__ == "__main__":
    main()
