#!/usr/bin/env python3
"""Focused browser check for the Azuma Kagami 125–154 release batch."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright

ORIGIN = "http://127.0.0.1:4173/azumakagami/"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 4173), QuietHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                headless=True,
                executable_path="/workspace/scratch/9061c8761ce4/qa-browser/chrome-headless-shell-linux64/chrome-headless-shell",
            )
            context = browser.new_context()
            page = context.new_page()
            checked = 0
            illustration_sources = set()
            for width in (320, 402, 430, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                for number in range(125, 155):
                    page.goto(f"{ORIGIN}{number:03d}.html", wait_until="load")
                    page.wait_for_selector("body.reader-ready")
                    assert page.locator(".badge").filter(has_text="[新規連載]").count() == 1
                    assert page.locator("ruby").count() > 0
                    assert page.locator("ruby rt").count() > 0
                    assert page.locator("ruby").count() == page.locator("ruby rt").count()
                    assert page.locator(".episode-print img").count() == 1
                    image = page.locator(".episode-print img")
                    image.evaluate("node => node.decode()")
                    assert image.evaluate(
                        "node => node.naturalWidth >= 600 && node.naturalHeight >= 600"
                    )
                    if width == 320:
                        illustration_sources.add(image.get_attribute("src"))
                    assert page.locator("[data-passage]").count() == page.locator(
                        "[data-passage] .mark"
                    ).count()
                    assert page.locator('section.note[aria-label="訳者と次回予告"]').count() == 1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    checked += 1

            assert len(illustration_sources) == 30

            page.set_viewport_size({"width": 402, "height": 844})
            page.goto(f"{ORIGIN}154.html#p-01", wait_until="load")
            mark = page.locator("#p-01 .mark")
            mark.click()
            assert mark.get_attribute("aria-pressed") == "true"
            page.reload(wait_until="load")
            assert mark.get_attribute("aria-pressed") == "true"

            page.goto(f"{ORIGIN}124.html", wait_until="load")
            assert page.locator('nav.nav a[href="125.html"]').count() == 1
            page.goto(f"{ORIGIN}125.html", wait_until="load")
            assert page.locator('nav.nav a[href="124.html"]').count() == 1
            assert page.locator('nav.nav a[href="126.html"]').count() == 1
            page.goto(f"{ORIGIN}154.html", wait_until="load")
            assert page.locator('nav.nav a[href="153.html"]').count() == 1
            browser.close()
    finally:
        server.shutdown()
    print(
        f"PASS: {checked} responsive pages, 30 unique illustrations, "
        "ruby/rt, bookmark persistence, and navigation"
    )


if __name__ == "__main__":
    main()
