#!/usr/bin/env python3
"""
impact_range.py: turn a chain of inputs into a low / base / high impact, and say which input matters most.

The impact is the product of the inputs (an input with "op": "divide" divides). Each input carries its own
low, base and high, whether it was measured or assumed, and where it came from.

Usage:
    uv run "${CLAUDE_SKILL_DIR}/scripts/impact_range.py" impact.json [--json impact-range.json]

impact.json:
    {
      "name": "Annual revenue from the app checkout redesign",
      "unit": "USD per year",
      "inputs": [
        {"name": "App checkout sessions per month", "low": 9000, "base": 10000, "high": 11000,
         "basis": "measured", "source": "queries/app_sessions.sql, last 3 complete months"},
        {"name": "Lift in conversion", "low": 0.01, "base": 0.02, "high": 0.03,
         "basis": "measured", "source": "A/B test, 95% interval"},
        {"name": "Net revenue per order", "low": 50, "base": 50, "high": 50,
         "basis": "measured", "source": "queries/aov.sql"},
        {"name": "Months the lift persists", "low": 12, "base": 12, "high": 12,
         "basis": "assumed", "source": "No decay assumed; nobody has measured it"}
      ]
    }

Prints the range, the swing each input causes alone, and the assumed inputs. --json writes the same as JSON.
Exit code 0 on success, 1 when an input is missing or outside what the method covers, 2 on a usage error.

Known answer (the example above):
    base = 10000 * 0.02 * 50 * 12 = 120,000
    low  =  9000 * 0.01 * 50 * 12 =  54,000
    high = 11000 * 0.03 * 50 * 12 = 198,000
    alone, the lift moves the result from 60,000 to 180,000 (swing 120,000); sessions from 108,000 to
    132,000 (swing 24,000). The lift is the input the answer is most sensitive to.
"""
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


class Fail(Exception):
    pass


def check(spec: dict) -> list[dict]:
    inputs = spec.get("inputs")
    if not isinstance(inputs, list) or not inputs:
        raise Fail("`inputs` has to be a list with at least one input.")
    crossing = []
    for i, x in enumerate(inputs, start=1):
        name = x.get("name") or f"input {i}"
        for key in ("low", "base", "high"):
            v = x.get(key)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                raise Fail(
                    f"`{name}` needs a number for `{key}`. A fixed input repeats one value three times."
                )
        if not x["low"] <= x["base"] <= x["high"]:
            raise Fail(
                f"`{name}`: low, base and high have to be in order (got {x['low']}, {x['base']}, {x['high']})."
            )
        if x.get("basis") not in ("measured", "assumed"):
            raise Fail(
                f"`{name}` needs `basis`: `measured` (a query or a test produced it) or `assumed`."
            )
        if not x.get("source"):
            raise Fail(
                f"`{name}` needs `source`: the query, test or person behind the numbers, or why the assumption is reasonable."
            )
        if x.get("op", "multiply") not in ("multiply", "divide"):
            raise Fail(f"`{name}`: `op` is `multiply` or `divide`.")
        if x.get("op") == "divide" and x["low"] <= 0:
            raise Fail(f"`{name}` divides, so its low has to be above zero.")
        if x["low"] < 0:
            crossing.append(name)
    if len(crossing) > 1:
        raise Fail(
            f"{', '.join(crossing)} can each be negative. A product of two signed inputs has no simple low and high; "
            "combine them into one input first, or simulate."
        )
    return inputs


def product(inputs: list[dict], pick: list[str]) -> float:
    out = 1.0
    for x, key in zip(inputs, pick, strict=False):
        out = out / x[key] if x.get("op") == "divide" else out * x[key]
    return out


def worst_best(x: dict) -> tuple[str, str]:
    """Which end of an input lowers the result and which raises it."""
    return ("high", "low") if x.get("op") == "divide" else ("low", "high")


def run(spec: dict) -> dict:
    inputs = check(spec)
    n = len(inputs)
    base = product(inputs, ["base"] * n)
    # A signed input (a lift whose interval crosses zero) flips which end of the others is the bad one.
    signed = next((x for x in inputs if x["low"] < 0), None)
    ends = {}
    for label, sign_key in (("low", "low"), ("high", "high")):
        pick = []
        for x in inputs:
            worst, best = worst_best(x)
            if x is signed:
                pick.append(sign_key)
            elif signed is not None and signed[sign_key] < 0:
                # A negative result is pushed further from zero by the other inputs' large ends.
                pick.append(best if label == "low" else worst)
            else:
                pick.append(worst if label == "low" else best)
        ends[label] = product(inputs, pick)
    sens = []
    for i, x in enumerate(inputs):
        a = product(inputs, ["base"] * i + ["low"] + ["base"] * (n - i - 1))
        b = product(inputs, ["base"] * i + ["high"] + ["base"] * (n - i - 1))
        sens.append(
            {
                "name": x["name"],
                "basis": x["basis"],
                "source": x["source"],
                "low": min(a, b),
                "high": max(a, b),
                "swing": abs(b - a),
            }
        )
    sens.sort(key=lambda s: -s["swing"])
    return {
        "name": spec.get("name", "Impact"),
        "unit": spec.get("unit", ""),
        "low": ends["low"],
        "base": base,
        "high": ends["high"],
        "crosses_zero": ends["low"] < 0 < ends["high"],
        "most_sensitive": sens[0]["name"] if sens[0]["swing"] > 0 else None,
        "sensitivity": sens,
        "assumed": [x["name"] for x in inputs if x["basis"] == "assumed"],
        "inputs": inputs,
        "note": "Low and high set every input to its bad or good end at once. They bound the result; they are not a confidence interval.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Low / base / high impact from a chain of inputs, with one-at-a-time sensitivity."
    )
    ap.add_argument("spec", type=Path)
    ap.add_argument("--json", type=Path, metavar="OUT")
    a = ap.parse_args()
    try:
        if not a.spec.is_file():
            raise Fail(f"Not found: {a.spec}")
        try:
            r = run(json.loads(a.spec.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            raise Fail(f"{a.spec.name} is not valid JSON: {e}") from e
    except Fail as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    unit = f" {r['unit']}" if r["unit"] else ""
    print(f"{r['name']}{unit}")
    print(f"  low {r['low']:>16,.2f}\n  base {r['base']:>15,.2f}\n  high {r['high']:>15,.2f}")
    if r["crosses_zero"]:
        print("  The range crosses zero: the data does not show which direction the impact has.")
    print("\nSwing from each input alone, others at base:")
    for s in r["sensitivity"]:
        print(f"  {s['name']:<40} {s['low']:>14,.2f} to {s['high']:>14,.2f}   ({s['basis']})")
    if r["most_sensitive"]:
        print(f"\nMost sensitive to: {r['most_sensitive']}")
    print(f"Assumed, not measured: {', '.join(r['assumed']) or 'none'}")
    print(r["note"])
    if a.json:
        a.json.write_text(json.dumps(r, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
