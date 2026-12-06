import hashlib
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

    def test_volume_four_checks_verified_canvases_and_keeps_front_matter(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as temp:
            book = Path(temp)
            cover = book / "vol-04.webp"
            Image.new("RGB", (1200, 800)).save(cover)
            Image.new("RGB", (1200, 800), color="blue").save(book / "356.webp")
            rows = {
                3361: dict(id=3361, book="3", page=1, source="新刊吾妻鏡卷第四", verified_scan=151),
                3362: dict(id=3362, book="3", page=1, source="元暦二年", verified_scan=151),
                3363: dict(id=3363, book="3", page=1, source="正月大"),
            }
            paragraph = dict(id="p-01", html="<ruby>正月<rt>しょうがつ</rt></ruby>", source_ids=[3363])
            entry = dict(number=356, period="巻4・元暦二年正月一日", title="題", date_label="正月一日",
                         summary="概要", source_start=3363, source_end=3363, notes=[],
                         sections=[dict(date="正月一日", heading="元日", source_start=3363, source_end=3363,
                                        paragraphs=[paragraph])],
                         image=dict(file="356.webp", after_paragraph="p-01", caption="元日", alt="元日"),
                         scan_verification=dict(scans=[151], findings="合致"),
                         review=[dict(kind=kind, **{"pass": i}, target="ID3363", findings="合致")
                                 for kind in ("推敲", "校正") for i in range(1, 6)],
                         volume_front=dict(source_ids=[3361, 3362], translation="吾妻鏡巻第四。元暦二年。",
                                           caption="巻四", alt="巻四の扉", review_evidence="fixture",
                                           approved_sha256=hashlib.sha256(cover.read_bytes()).hexdigest()))
            self.assertEqual(publish.volume_info(entry), (4, "元暦二年", "1185"))
            self.assertEqual(publish.scan_number(dict(id=3360, book="2", page=170, verified_scan=148)), 148)
            entry["final_manuscript_sha256"] = publish.manuscript_hash(entry)
            with patch.object(publish, "BOOK", book):
                with self.assertRaisesRegex(ValueError, "底本コマが未照合"):
                    publish.validate([entry], rows, 356, 356)
                rows[3363]["verified_scan"] = 151
                publish.validate([entry], rows, 356, 356)
                html = publish.render_article(entry, rows, {})
                self.assertIn('id="entry-3361"', html)
                self.assertIn('id="p-00"', html)
                self.assertIn("新刊吾妻鏡卷第四", html)
                self.assertIn("正月大", html)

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
