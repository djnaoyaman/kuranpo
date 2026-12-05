#!/usr/bin/env python3
"""Check that each essay has a review of its current prose and voice guide.

This checks the review record, not literary quality. It never creates reviews.
"""
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[1]
PROFILE = 'kuranpock-essay-v1'
GUIDE = Path('notes/essays/STYLE.md')
OBSERVATIONS = ('opening', 'concrete_detail', 'humor', 'restraint', 'ending',
                'factual_boundary')


def failure(path, reason):
    return ValueError(
        f'{path.name}: {reason}。{GUIDE.as_posix()} と基準作を読み、'
        '本文の文体を再確認して voice-reviews の記録を更新してください。')


def check_reviews(root, manuscripts):
    """Validate (source_path, slug, parsed_data) tuples before rendering any file."""
    root = Path(root)
    manuscripts = list(manuscripts)
    if not manuscripts:
        raise ValueError('notes/essays: 確認する随筆原稿がありません。')
    try:
        guide_hash = hashlib.sha256((root/GUIDE).read_bytes()).hexdigest()
    except OSError as exc:
        raise failure(manuscripts[0][0], '文体ガイドを読めません') from exc
    seen = set()
    for path, slug, data in manuscripts:
        if slug in seen:
            raise failure(path, '同じ公開先の原稿が重複しています')
        seen.add(slug)
        prose = data.get('prose')
        if not isinstance(prose, str) or not prose.strip():
            raise failure(path, '本文 prose がありません')
        review_path = root/'notes/essays/voice-reviews'/f'{slug}.json'
        try:
            review = json.loads(review_path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise failure(path, f'文体確認記録 {review_path.name} を読めません') from exc
        if not isinstance(review, dict):
            raise failure(path, '文体確認記録はJSONオブジェクトで記してください')
        if type(review.get('schema')) is not int or review['schema'] != 1:
            raise failure(path, '文体確認記録の schema は 1 にしてください')
        if review.get('slug') != slug or review.get('profile') != PROFILE:
            raise failure(path, '文体確認記録の対象記事または文体の版が異なります')
        if review.get('guide_sha256') != guide_hash:
            raise failure(path, '文体ガイドが確認記録の版から変わっています')
        if review.get('prose_sha256') != hashlib.sha256(prose.encode('utf-8')).hexdigest():
            raise failure(path, '本文が文体確認後に変わっています')
        reviewed_on = review.get('reviewed_on')
        try:
            if not isinstance(reviewed_on, str) or date.fromisoformat(reviewed_on).isoformat() != reviewed_on:
                raise ValueError
        except ValueError as exc:
            raise failure(path, 'reviewed_on は確認した日を YYYY-MM-DD で記してください') from exc
        observations = review.get('observations')
        if not isinstance(observations, dict):
            raise failure(path, '本文に即した文体確認の所見がありません')
        for key in OBSERVATIONS:
            value = observations.get(key)
            if not isinstance(value, str) or not value.strip():
                raise failure(path, f'文体確認の所見 {key} が空です')
    return len(manuscripts)


def main():
    manuscripts = []
    for path in sorted((ROOT/'notes/essays').glob('*.toml')):
        match = re.fullmatch(r'\d+-(essay-[a-z0-9]+(?:-[a-z0-9]+)*)', path.stem)
        if not match:
            raise failure(path, '原稿名を通番と essay- で始まる公開先に合わせてください')
        try:
            data = tomllib.loads(path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
            raise failure(path, '原稿のTOMLを読めません') from exc
        manuscripts.append((path, match[1], data))
    count = check_reviews(ROOT, manuscripts)
    print(f'OK: {count}篇の文体確認記録が、現在の本文と文体ガイドに一致しています')


if __name__ == '__main__':
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc))
