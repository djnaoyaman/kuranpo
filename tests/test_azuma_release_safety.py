import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import azuma_publish_batch as publish
import azuma_verify_live as live


class ReleaseSafetyTests(unittest.TestCase):
    def test_append_preserves_other_volume_and_refuses_replacement(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            book = root / "book"
            notes = root / "notes"
            for directory in (book, notes / "episodes", notes / "sources"):
                directory.mkdir(parents=True)
            previous = '<article><nav class="nav" aria-label="前後の話"></nav></article>'
            (book / "304.html").write_text(previous)
            volume = '<li class="volume-break"><img src="vol-03.webp"></li>'
            (book / "index.html").write_text(f'<ol class="toc">{volume}</ol>')
            (notes / "discovery.json").write_text(json.dumps({"304.html": {"published": "old"}, "index.html": {}}))
            (notes / "reading-anchors.json").write_text("{}")
            (notes / "sources/batch.json").write_text("[]")
            episode = dict(number=305, period="巻3・元暦元年七月二日", title="題", summary="概要",
                           translated="2026-12-06", image={}, sections=[], source_start=3003, source_end=3018)
            (notes / "episodes/305.json").write_text(json.dumps(episode))
            args = ["render", "--first", "305", "--last", "305", "--date", "2026-12-06", "--source", "batch.json"]
            with (
                patch.object(publish, "BOOK", book), patch.object(publish, "NOTES", notes),
                patch.object(publish, "validate", return_value=1),
                patch.object(publish, "render_article", return_value="<article>draft</article>"),
                patch.object(sys, "argv", args),
            ):
                publish.main()
                self.assertIn(volume, (book / "index.html").read_text())
                self.assertEqual(json.loads((notes / "discovery.json").read_text())["304.html"]["published"], "old")
                saved = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
                with self.assertRaisesRegex(ValueError, "既に存在"):
                    publish.main()
                self.assertTrue(all(p.read_bytes() == data for p, data in saved.items()))

    def test_live_check_distinguishes_transport_and_content(self):
        opener = Mock()
        for fault, expected in (
            (URLError(socket.gaierror()), "dns"),
            (TimeoutError(), "timeout"),
            (HTTPError(live.HOME, 404, "Not Found", {}, io.BytesIO()), "not_found"),
            (HTTPError(live.HOME, 503, "Unavailable", {}, io.BytesIO()), "http_503"),
        ):
            with self.subTest(expected=expected):
                opener.open.side_effect = fault
                self.assertEqual(live.check(opener, live.HOME, b"release", "a" * 40), expected)
        opener.open.side_effect = None
        opener.open.return_value = io.BytesIO(b"old")
        self.assertEqual(live.check(opener, live.HOME, b"release", "a" * 40), "version_mismatch")
        opener.open.return_value = io.BytesIO(b"release")
        self.assertEqual(live.check(opener, live.HOME, b"release", "a" * 40), "matched")
