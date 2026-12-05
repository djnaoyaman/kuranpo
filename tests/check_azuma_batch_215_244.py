#!/usr/bin/env python3
"""Focused browser check for the Azuma Kagami 215–244 release batch."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright

ORIGIN="http://127.0.0.1:4173/azumakagami/"
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,_format,*_args): pass

def main():
    server=ThreadingHTTPServer(("127.0.0.1",4173),QuietHandler)
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as runner:
            browser=runner.chromium.launch(headless=True,executable_path="/workspace/scratch/9061c8761ce4/qa-browser/chrome-headless-shell-linux64/chrome-headless-shell")
            page=browser.new_page(); checked=0; images=set()
            for width in (320,402,430,1440):
                page.set_viewport_size({"width":width,"height":900})
                for number in range(215,245):
                    page.goto(f"{ORIGIN}{number:03d}.html",wait_until="load")
                    page.wait_for_selector("body.reader-ready")
                    assert page.locator(".badge").filter(has_text="[新規連載]").count()==1
                    assert page.locator("ruby").count()>0
                    assert page.locator("ruby").count()==page.locator("ruby rt").count()
                    image=page.locator(".episode-print img")
                    assert image.count()==1
                    image.evaluate("node => node.decode()")
                    assert image.evaluate("node => node.naturalWidth >= 600 && node.naturalHeight >= 600")
                    if width==320: images.add(image.get_attribute("src"))
                    assert page.locator("[data-passage]").count()==page.locator("[data-passage] .mark").count()
                    assert page.locator('section.note[aria-label="訳者と次回予告"]').count()==1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    checked+=1
            assert len(images)==30
            page.set_viewport_size({"width":402,"height":844})
            page.goto(f"{ORIGIN}244.html#p-01",wait_until="load")
            mark=page.locator("#p-01 .mark"); mark.click(); assert mark.get_attribute("aria-pressed")=="true"
            page.reload(wait_until="load"); assert mark.get_attribute("aria-pressed")=="true"
            page.goto(f"{ORIGIN}214.html",wait_until="load"); assert page.locator('nav.nav a[href="215.html"]').count()==1
            page.goto(f"{ORIGIN}215.html",wait_until="load"); assert page.locator('nav.nav a[href="214.html"]').count()==1
            page.goto(f"{ORIGIN}221.html",wait_until="load"); assert page.locator("#p-00").count()==1; assert page.locator('.volume-print img[src="vol-03.webp"]').count()==1
            page.goto(f"{ORIGIN}244.html",wait_until="load"); assert page.locator('nav.nav a[href="243.html"]').count()==1
            browser.close()
    finally: server.shutdown()
    print(f"PASS: {checked} responsive pages, unique illustrations, ruby/rt, volume front, bookmark persistence, and navigation")

if __name__=="__main__": main()
