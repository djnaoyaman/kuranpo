"""Verify that GitHub Pages serves the expected Azumakagami release bytes."""
import argparse
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
import socket
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from azuma_discovery import HOME, Page
from azuma_hosted_assets import get_hosted_images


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


def inspect_hosted(opener, asset, *, sink=None):
    """Bind the exact hosted URL and its live bytes to the approved record."""
    row = {"path": asset.url, "expected_sha256": asset.sha256,
           "expected_bytes": asset.bytes, "expected_mime": asset.mime,
           "matches": False}
    request = Request(asset.url, headers={"Accept-Encoding": "identity"})
    try:
        with opener.open(request, timeout=12) as response:
            row["status"] = response.status
            row["received_mime"] = response.headers.get_content_type()
            if response.status != 200 or response.geturl() != asset.url:
                return row | {"error": "unexpected_response_url_or_status"}
            if row["received_mime"] != asset.mime:
                return row | {"error": "unexpected_content_type"}
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                return row | {"error": "unexpected_content_encoding"}
            length = response.headers.get("Content-Length")
            if length is not None and length != str(asset.bytes):
                return row | {"error": "unexpected_content_length"}
            digest = hashlib.sha256()
            received = 0
            while chunk := response.read(min(65536, asset.bytes + 1 - received)):
                digest.update(chunk)
                received += len(chunk)
                if received > asset.bytes:
                    return row | {"received_bytes": received, "error": "body_exceeds_expected_length"}
                if sink is not None:
                    sink.write(chunk)
            row.update(received_bytes=received, received_sha256=digest.hexdigest())
            row["matches"] = received == asset.bytes and row["received_sha256"] == asset.sha256
            if not row["matches"]:
                row["error"] = "version_mismatch"
            return row
    except HTTPError as error:
        error.close()
        return row | {"status": error.code, "error": "unexpected_http_status"}
    except (HTTPException, OSError) as error:
        return row | {"error": type(error).__name__}


def verify_hosted_references(page, node, illustration, hosted):
    card = hosted.share_card
    for selector, value in (
        (".//meta[@property='og:image']", card.url),
        (".//meta[@name='twitter:image']", card.url),
        (".//meta[@property='og:image:type']", card.mime),
        (".//meta[@property='og:image:width']", str(card.width)),
        (".//meta[@property='og:image:height']", str(card.height)),
    ):
        if [tag.get("content") for tag in node.findall(selector)] != [value]:
            raise ValueError(f"{page}: hosted share metadata disagrees with the approved record")
    body = hosted.illustration
    if (illustration.get("src"), illustration.get("width"), illustration.get("height")) != (
        body.url, str(body.width), str(body.height)
    ):
        raise ValueError(f"{page}: hosted illustration disagrees with the approved record")


def release_assets(root, first, last):
    files = {"azumakagami/index.html": "azumakagami/", "sitemap.xml": "sitemap.xml"}
    hosted_files = {}
    catalog_path = root / "notes/azumakagami/discovery.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.is_file() else {}
    # The preceding published page gets the link into the new batch.
    for number in range(max(1, first - 1), last + 1):
        page = f"azumakagami/{number:03d}.html"
        files[page] = page
    for page in tuple(files):
        if not page.endswith(".html"):
            continue
        html = (root / page).read_text(encoding="utf-8")
        name = Path(page).name
        node = Page(html).root
        illustrations = node.findall(".//figure[@class='episode-print']/img")
        if name != "index.html" and len(illustrations) != 1:
            raise ValueError(f"{page}: expected exactly one episode illustration")
        hosted = get_hosted_images(catalog.get(name, {}), int(Path(name).stem)) if name != "index.html" else None
        local_illustrations = node.findall(".//figure[@class='volume-print']/img")
        if hosted:
            verify_hosted_references(page, node, illustrations[0], hosted)
            for asset in (hosted.illustration, hosted.share_card):
                if asset.url in hosted_files:
                    raise ValueError(f"{page}: hosted image URL reused")
                hosted_files[asset.url] = asset
        else:
            local_illustrations.extend(illustrations)
            match = re.search(r'<meta property="og:image" content="' + re.escape(HOME)
                              + r'(azumakagami/[A-Za-z0-9_./-]+\.jpg)"', html)
            if not match or ".." in Path(match[1]).parts:
                raise ValueError(f"{page}: expected a local JPEG in og:image")
            files[match[1]] = match[1]
        for image in local_illustrations:
            src = image.get("src", "")
            if not re.fullmatch(r"[\w.-]+\.webp", src):
                raise ValueError(f"{page}: expected a local WebP illustration")
            relative_path = f"azumakagami/{src}"
            files[relative_path] = relative_path
    return files, hosted_files


def assets(root, first, last):
    """Retain the legacy local-only API and reject silently incomplete inventories."""
    local, hosted = release_assets(root, first, last)
    if hosted:
        raise ValueError("hosted image records require the mixed release_assets inventory")
    return local


def preserved_release_assets(base, release, published_through):
    """Return the hosted records already published and prove the successor retains them."""
    local, baseline = release_assets(base, 1, published_through)
    _, current = release_assets(release, 1, published_through)
    if baseline != current:
        changed = sorted(url for url in baseline.keys() | current.keys()
                         if baseline.get(url) != current.get(url))
        raise ValueError(f"published hosted image record changed: {', '.join(changed[:3])}")
    return local, baseline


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
    local, hosted = release_assets(root, args.first, args.last)
    expected_files = {url: (root / name).read_bytes() for name, url in local.items()}
    opener = build_opener(NoRedirect())
    for attempt in range(1, 4):
        # Stop the attempt at the first mismatch. A broken route should not
        # impose one network timeout per episode.
        for path, expected in expected_files.items():
            result = check(opener, HOME + quote(path), expected, args.revision)
            print(f"{attempt} {result} {path}", flush=True)
            if result != "matched":
                break
            print(f"  sha256 {hashlib.sha256(expected).hexdigest()}")
        else:
            for asset in hosted.values():
                row = inspect_hosted(opener, asset)
                result = "matched" if row["matches"] else row["error"]
                print(f"{attempt} {result} {asset.url}", flush=True)
                if not row["matches"]:
                    break
                print(f"  sha256 {row['received_sha256']}")
            else:
                return 0
        # Recheck the release as a whole if any part was delayed.
        if attempt < 3:
            time.sleep(attempt * 5)
    return 1


if __name__ == "__main__":
    sys.exit(main())
