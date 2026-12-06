"""Verify that GitHub Pages serves the expected Azumakagami release bytes."""
import argparse
import hashlib
from http.client import HTTPException
from pathlib import Path
import re
import socket
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, build_opener

from azuma_discovery import HOME, Page


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check(opener, url, expected, revision):
    try:
        with opener.open(f"{url}?azuma_revision={revision}", timeout=8) as response:
            body = response.read(len(expected) + 1)
    except HTTPError as exc:
        exc.close()
        return "not_found" if exc.code == 404 else f"http_{exc.code}"
    except (URLError, TimeoutError, HTTPException, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, socket.gaierror):
            return "dns"
        if isinstance(reason, TimeoutError):
            return "timeout"
        return "transport"
    return "matched" if body == expected else "version_mismatch"


def assets(root, first, last):
    files = {"azumakagami/index.html": "azumakagami/", "sitemap.xml": "sitemap.xml"}
    for number in range(first, last + 1):
        page = f"azumakagami/{number:03d}.html"
        files[page] = page
    for page in tuple(files):
        if not page.endswith(".html"):
            continue
        html = (root / page).read_text(encoding="utf-8")
        match = re.search(r'<meta property="og:image" content="' + re.escape(HOME)
                          + r'(azumakagami/[A-Za-z0-9_./-]+\.jpg)"', html)
        if not match or ".." in Path(match[1]).parts:
            raise ValueError(f"{page}: expected a local JPEG in og:image")
        files[match[1]] = match[1]
        if page != "azumakagami/index.html":
            image = Page(html).root.find(".//figure[@class='episode-print']/img")
            src = image.get("src", "") if image is not None else ""
            if not re.fullmatch(r"[\w.-]+\.webp", src):
                raise ValueError(f"{page}: expected a local episode illustration")
            illustration = f"azumakagami/{src}"
            files[illustration] = illustration
    return files


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("first", type=int)
    cli.add_argument("last", type=int)
    cli.add_argument("revision")
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                     help="checkout of the expected release")
    args = cli.parse_args()
    if not (1 <= args.first <= args.last and args.last - args.first < 30):
        cli.error("provide up to 30 consecutive episode numbers")
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        cli.error("provide a full release SHA")
    root = args.root
    expected_files = {url: (root / name).read_bytes() for name, url in assets(root, args.first, args.last).items()}
    pending = dict(expected_files)
    opener = build_opener(NoRedirect())
    for attempt in range(1, 4):
        # Stop the attempt at the first mismatch. A broken route should not
        # impose one network timeout per episode.
        for path in tuple(pending):
            expected = pending[path]
            result = check(opener, HOME + quote(path), expected, args.revision)
            print(f"{attempt} {result} {path}", flush=True)
            if result != "matched":
                break
            print(f"  sha256 {hashlib.sha256(expected).hexdigest()}")
            del pending[path]
        else:
            return 0
        # Recheck the release as a whole if any part was delayed.
        pending = dict(expected_files)
        if attempt < 3:
            time.sleep(attempt * 5)
    return 1


if __name__ == "__main__":
    sys.exit(main())
