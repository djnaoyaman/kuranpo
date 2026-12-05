"""Review records must follow the current prose; failed preflight writes nothing."""
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import check_essay_voice as voice
import render_essays as renderer


class EssayVoice(unittest.TestCase):
    def setUp(self):
        self.work = TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        self.folder = self.root/'notes/essays'
        (self.folder/'voice-reviews').mkdir(parents=True)
        self.guide = self.folder/'STYLE.md'
        self.guide.write_text('第一篇を読み、具体物から語り始める。\n', encoding='utf-8')
        self.manuscripts = []
        for number, slug in [(1, 'essay-first'), (2, 'essay-second')]:
            path = self.folder/f'{number:03}-{slug}.toml'
            data = {'title': slug, 'summary': '石碑から始まる話。',
                    'description': '道の石碑を読む随筆。',
                    'prose': f'<p>{slug} の<strong>石碑</strong>を読む。</p>\n',
                    'walk': '<p><a href="course.html">この道を歩く</a></p>',
                    'sources': '<li><a href="https://example.org">碑文の出典</a></li>'}
            path.write_text('\n'.join(f'{key} = {json.dumps(value, ensure_ascii=False)}'
                                      for key, value in data.items())+'\npublished = 2026-12-05\n',
                            encoding='utf-8')
            data['published'] = date(2026, 12, 5)
            self.manuscripts.append((path, slug, data))
            self.save_review(slug, self.review(slug, data))

    def review(self, slug, data):
        return {'schema': 1, 'slug': slug, 'profile': 'kuranpock-essay-v1',
                'guide_sha256': hashlib.sha256(self.guide.read_bytes()).hexdigest(),
                'prose_sha256': hashlib.sha256(data['prose'].encode('utf-8')).hexdigest(),
                'reviewed_on': '2026-12-05',
                'observations': {key: '道の石碑という本文の具体物を確認した。'
                                 for key in voice.OBSERVATIONS}}

    def save_review(self, slug, review):
        (self.folder/'voice-reviews'/f'{slug}.json').write_text(
            json.dumps(review, ensure_ascii=False), encoding='utf-8')

    def test_current_reviews_pass(self):
        self.assertEqual(voice.check_reviews(self.root, self.manuscripts), 2)

    def test_prose_change_invalidates_review(self):
        self.manuscripts[0][2]['prose'] += '<p>確認後に加えた段落。</p>'
        with self.assertRaisesRegex(ValueError, '001-essay-first.toml.*本文が文体確認後'):
            voice.check_reviews(self.root, self.manuscripts)

    def test_guide_change_invalidates_reviews(self):
        self.guide.write_text('新たな基準を加えた。\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '文体ガイドが確認記録の版から'):
            voice.check_reviews(self.root, self.manuscripts)

    def test_incomplete_or_wrong_records_are_rejected(self):
        path, slug, data = self.manuscripts[0]
        for kind in ['missing', 'slug', 'profile', 'date', 'observation']:
            with self.subTest(kind=kind):
                review = self.review(slug, data)
                if kind == 'missing':
                    (self.folder/'voice-reviews'/f'{slug}.json').unlink()
                else:
                    if kind == 'observation':
                        review['observations']['ending'] = '  \n'
                    else:
                        review[{'slug': 'slug', 'profile': 'profile', 'date': 'reviewed_on'}[kind]] = 'wrong'
                    self.save_review(slug, review)
                with self.assertRaisesRegex(ValueError, '001-essay-first.toml.*STYLE.md'):
                    voice.check_reviews(self.root, self.manuscripts)
                self.save_review(slug, self.review(slug, data))

    def test_all_reviews_are_checked_before_any_render_write(self):
        # The first source rendered is 002; omit 001's review to fail later.
        (self.folder/'voice-reviews/essay-first.json').unlink()
        template = self.root/'scripts/templates/essay.tmpl'
        template.parent.mkdir(parents=True)
        template.write_text('<html></html>', encoding='utf-8')
        (self.root/'page-updates.json').write_text('{"pages":{}}', encoding='utf-8')
        for options in [[], ['--check']]:
            with self.subTest(options=options), patch.object(renderer, 'ROOT', self.root), \
                    patch.object(sys, 'argv', ['render_essays.py', *options]), \
                    patch.object(renderer, 'sharing_card') as card, \
                    patch.object(renderer, 'save_text') as save:
                with self.assertRaisesRegex(ValueError, '001-essay-first.toml'):
                    renderer.main()
                card.assert_not_called()
                save.assert_not_called()


if __name__ == '__main__':
    unittest.main()
