#!/usr/bin/env python3
"""Validate an unpublished Azumakagami work-batch draft without declaring editorial PASS."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys


EPISODE_RE = re.compile(
    r"^## 第(?P<number>\d+)話[^\n]*\n\n"
    r"(?P<era>[^｜\n]+)｜ID(?P<start>\d+)〜(?P<end>\d+)[^\n]*\n\n"
    r"(?P<body>.*?)(?=^## 第\d+話|^## 次回範囲|\Z)",
    re.MULTILINE | re.DOTALL,
)


class RubyParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ruby_depth = 0
        self.rt_depth = 0
        self.rt_text: list[str] = []
        self.empty_rt = 0
        self.orphan_rt = 0
        self.unclosed_ruby = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "ruby":
            self.ruby_depth += 1
        elif tag == "rt":
            if self.ruby_depth < 1:
                self.orphan_rt += 1
            self.rt_depth += 1
            self.rt_text.append("")

    def handle_data(self, data: str) -> None:
        if self.rt_depth and self.rt_text:
            self.rt_text[-1] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "rt":
            if self.rt_text and not self.rt_text.pop().strip():
                self.empty_rt += 1
            self.rt_depth = max(0, self.rt_depth - 1)
        elif tag == "ruby":
            self.ruby_depth -= 1
            if self.ruby_depth < 0:
                self.unclosed_ruby += 1
                self.ruby_depth = 0

    def close(self) -> None:
        super().close()
        self.unclosed_ruby += self.ruby_depth


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--first", type=int, required=True)
    parser.add_argument("--last", type=int, required=True)
    args = parser.parse_args()

    draft = args.draft.read_text(encoding="utf-8")
    source = json.loads(args.source.read_text(encoding="utf-8"))
    episodes = {int(m["number"]): m for m in EPISODE_RE.finditer(draft)}
    expected = set(range(args.first, args.last + 1))
    failures: list[str] = []

    if set(episodes) != expected:
        failures.append(
            f"episode headers mismatch: missing={sorted(expected-set(episodes))} "
            f"extra={sorted(set(episodes)-expected)}"
        )

    ranges = {int(k): tuple(v) for k, v in source["ranges"].items()}
    row_ids = [int(row["id"]) for row in source["rows"]]
    if row_ids != list(range(min(row_ids), max(row_ids) + 1)):
        failures.append("official source row IDs are not consecutive")

    total_ruby = 0
    ruby_by_episode: dict[int, int] = {}
    for number in sorted(expected & set(episodes)):
        match = episodes[number]
        actual_range = (int(match["start"]), int(match["end"]))
        if ranges.get(number) != actual_range:
            failures.append(
                f"episode {number}: draft range {actual_range} != source {ranges.get(number)}"
            )
        html = match["body"]
        rp = RubyParser()
        rp.feed(html)
        rp.close()
        count = html.count("<ruby>")
        total_ruby += count
        ruby_by_episode[number] = count
        if rp.empty_rt or rp.orphan_rt or rp.unclosed_ruby:
            failures.append(
                f"episode {number}: ruby structure empty_rt={rp.empty_rt} "
                f"orphan_rt={rp.orphan_rt} unclosed={rp.unclosed_ruby}"
            )

    result = {
        "episodes": len(episodes),
        "expected_episodes": len(expected),
        "official_source_rows": len(row_ids),
        "official_source_first_id": min(row_ids),
        "official_source_last_id": max(row_ids),
        "ruby_elements": total_ruby,
        "ruby_by_episode": ruby_by_episode,
        "structural_result": "PASS" if not failures else "FAIL",
        "editorial_result": "PENDING",
        "note": "This checker validates ranges and HTML ruby structure only. It does not verify readings, translation accuracy, bottom images, or Q01-Q10.",
        "failures": failures,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
