#!/usr/bin/env python3
"""
fill_story.py: fill the numbers of a write-up from JSON files, so no number in it is typed.

A draft (Markdown or HTML) names each number as a slot:

    Conversion rose to {{metrics.conversion.after|.1%}} from {{metrics.conversion.before|.1%}}.

`metrics` is the name of a JSON file given with --numbers (metrics.json), the rest is the path inside it
(list items by index: results.0.lift), and the part after | is a Python format spec. A slot with no format
inserts the value as it is, which is how text fields are bound. A number that comes from no file, such as
an interval level or a date range a person chose, is declared with its reason:

    a {{=95%|interval level, the team's standard}} interval

Usage:
    uv run "${CLAUDE_SKILL_DIR}/scripts/fill_story.py" draft.md --numbers metrics.json impact-range.json --out story.md
                                                [--strict] [--json report.json]
    uv run "${CLAUDE_SKILL_DIR}/scripts/fill_story.py" draft.md --numbers metrics.json impact-range.json --check story.md

--out     write the filled write-up
--strict  fail when the draft holds a typed number (one that is neither a slot nor declared)
--check   fill the draft again and compare it with an existing write-up: fails when a number was edited
          by hand or a numbers file changed since it was filled
--json    also write the report (each slot, its value and its source file) as JSON

Exit code 0 on success, 1 when a slot cannot be filled or a check fails, 2 on a usage error.

Known answer:
    numbers m.json = {"conv": {"after": 0.0531, "n": 22717}}
    draft "Rose to {{m.conv.after|.1%}} on {{m.conv.n|,d}} sessions, {{=95%|level}} interval, in 2026."
    fills to "Rose to 5.3% on 22,717 sessions, 95% interval, in 2026." and reports one typed number: 2026.
"""
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///

from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape
from pathlib import Path

SLOT_RE = re.compile(r"\{\{\s*(.+?)\s*\}\}", re.DOTALL)
NUMBER_RE = re.compile(r"(?<![\w.])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?![\w])")
# Text where a digit is not a reported number: code, links, dates, list markers, markup.
SKIP = (
    re.compile(r"```.*?```", re.DOTALL),
    re.compile(r"`[^`\n]*`"),
    re.compile(r"<(style|script)\b.*?</\1>", re.DOTALL | re.IGNORECASE),
    re.compile(r"<!--.*?-->", re.DOTALL),
    re.compile(r"<[^>]+>"),
    re.compile(r"&#?\w+;"),
    re.compile(r"\]\([^)]*\)"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}(?:T[\d:.]+Z?)?\b"),
    re.compile(r"^\s*\d+[.)]\s", re.MULTILINE),
)


class Fail(Exception):
    pass


def lookup(numbers: dict, ref: str):
    stem, _, path = ref.partition(".")
    if stem not in numbers:
        raise Fail(
            f"{{{{{ref}}}}}: no numbers file named `{stem}.json` was given. Files given: {', '.join(sorted(numbers)) or 'none'}."
        )
    node = numbers[stem]
    for part in filter(None, path.split(".")):
        if (
            isinstance(node, list)
            and part.lstrip("-").isdigit()
            and -len(node) <= int(part) < len(node)
        ):
            node = node[int(part)]
        elif isinstance(node, dict) and part in node:
            node = node[part]
        else:
            have = (
                ", ".join(map(str, node))
                if isinstance(node, dict)
                else f"{len(node)} items"
                if isinstance(node, list)
                else "a single value"
            )
            raise Fail(
                f"{{{{{ref}}}}}: `{part}` is not in {stem}.json at that point (there: {have}). Produce the number, or take the sentence out."
            )
    return node


def fill(draft: str, numbers: dict, as_html: bool) -> tuple[str, list[dict]]:
    slots = []

    def one(m: re.Match) -> str:
        body = m.group(1)
        line = draft.count("\n", 0, m.start()) + 1
        if body.startswith("="):
            text, _, why = body[1:].partition("|")
            if not why.strip():
                raise Fail(
                    f"line {line}: {{{{{body}}}}} declares a typed number, so it needs a reason after `|`."
                )
            slots.append({"line": line, "declared": text.strip(), "why": why.strip()})
            return escape(text.strip()) if as_html else text.strip()
        ref, _, spec = body.partition("|")
        value = lookup(numbers, ref.strip())
        if value is None or isinstance(value, (dict, list)):
            raise Fail(
                f"line {line}: {{{{{ref.strip()}}}}} is {'empty' if value is None else 'not a single value'} in its file."
            )
        try:
            text = format(value, spec.strip()) if spec.strip() else str(value)
        except (ValueError, TypeError):
            raise Fail(
                f"line {line}: cannot write {value!r} with the format `{spec.strip()}`."
            ) from None
        slots.append({"line": line, "ref": ref.strip(), "value": value, "text": text})
        return escape(text) if as_html else text

    return SLOT_RE.sub(one, draft), slots


def typed_numbers(draft: str) -> list[dict]:
    """Digits in the draft's prose that are neither a slot nor declared."""
    text = SLOT_RE.sub(lambda m: " " * len(m.group(0)), draft)
    for pattern in SKIP:
        text = pattern.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    return [
        {"line": text.count("\n", 0, m.start()) + 1, "text": m.group(0)}
        for m in NUMBER_RE.finditer(text)
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description="Fill a write-up's number slots from JSON files.")
    ap.add_argument("draft", type=Path)
    ap.add_argument("--numbers", type=Path, nargs="+", required=True, metavar="FILE.json")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--check", type=Path, metavar="STORY")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", type=Path, metavar="REPORT")
    a = ap.parse_args()
    if bool(a.out) == bool(a.check):
        ap.print_usage(sys.stderr)
        print("Give --out to fill, or --check to compare with a filled write-up.", file=sys.stderr)
        return 2
    try:
        if not a.draft.is_file():
            raise Fail(f"Draft not found: {a.draft}")
        numbers = {}
        for path in a.numbers:
            if not path.is_file():
                raise Fail(
                    f"Numbers file not found: {path}. Run the query or script that writes it."
                )
            if path.stem in numbers:
                raise Fail(
                    f"Two numbers files are named {path.stem}.json. Rename one so a slot says which it reads."
                )
            try:
                numbers[path.stem] = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                raise Fail(f"{path.name} is not valid JSON: {e}") from e
        draft = a.draft.read_text(encoding="utf-8")
        story, slots = fill(draft, numbers, as_html=a.draft.suffix.lower() in (".html", ".htm"))
        typed = typed_numbers(draft)
        bound = [s for s in slots if "ref" in s]
        errors = []
        if not bound:
            errors.append(
                "The draft has no {{slots}}. Every reported number is a slot bound to a numbers file."
            )
        if a.strict and typed:
            errors.append(
                f"{len(typed)} typed number(s) in the draft. Bind each to a file, or declare it as {{{{=value|reason}}}}."
            )
        if a.check:
            if not a.check.is_file():
                raise Fail(f"Not found: {a.check}")
            if a.check.read_text(encoding="utf-8") != story:
                errors.append(
                    f"{a.check} differs from the draft filled now. A number was edited by hand, or a numbers file changed. Fill it again."
                )
        elif not errors:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(story, encoding="utf-8")
    except Fail as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    print(
        f"{len(bound)} slot(s) filled from {', '.join(p.name for p in a.numbers)}; {len(slots) - len(bound)} declared."
    )
    for s in slots:
        print(
            f"  line {s['line']:>4}  "
            + (
                f"{s['ref']} = {s['text']}"
                if "ref" in s
                else f"declared {s['declared']} ({s['why']})"
            )
        )
    if typed:
        print(f"{len(typed)} typed number(s) left in the draft:")
        for t in typed:
            print(f"  line {t['line']:>4}  {t['text']}")
    if a.json:
        a.json.write_text(
            json.dumps({"slots": slots, "typed": typed, "errors": errors}, indent=2) + "\n",
            encoding="utf-8",
        )
    for e in errors:
        print(f"FAILED: {e}", file=sys.stderr)
    if not errors:
        print(f"OK: {a.check} matches its numbers files." if a.check else f"Wrote {a.out}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
