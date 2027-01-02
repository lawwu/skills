# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Split a metric's change between two periods into per-segment effects that
sum exactly to the total change.

rate mode   metric = sum(numerator) / sum(denominator)   (conversion, churn, AOV)
            w = segment share of the denominator, r = segment rate, R = total rate
            rate effect_i = (r_after - r_before) * (w_before + w_after) / 2
            mix effect_i  = (w_after - w_before) * ((r_before + r_after) / 2 - R_mid)
            R_mid = (R_before + R_after) / 2

total mode  metric = sum(value)                           (revenue, orders)
            with --count: n = units, v = value per unit
            volume effect_i = (n_after - n_before) * (v_before + v_after) / 2
            value effect_i  = (v_after - v_before) * (n_before + n_after) / 2
            without --count: each segment's change and its share only

Interaction term: the midpoint weights give half of (change in weight x change in
rate) to each effect, so nothing is left over and the answer does not depend on
which period is called the base. Centring the mix effect on R_mid changes no
total (the weight changes sum to zero); it makes a growing below-average segment
show a negative mix effect. A segment present in one period only has no rate
change to measure: its one observed rate is used for both periods, so its whole
contribution is mix (rate mode) or volume (total mode).

Usage:
    uv run decompose.py data.csv --mode rate --segment channel --period month \
        --before 2024-01 --after 2024-02 --numerator conversions --denominator sessions
    uv run decompose.py data.csv --mode total --segment region --period month \
        --before 2024-01 --after 2024-02 --value revenue --count orders

Input: CSV with one or more rows per segment and period; rows are summed.

Worked case 1 (rate mode, checked by hand; Simpson's paradox):
    segment,period,conv,sessions
    A,before,100,1000      rate 0.10, weight 0.5
    B,before,400,1000      rate 0.40, weight 0.5     total 500/2000 = 0.25
    A,after,198,1800       rate 0.11, weight 0.9
    B,after,82,200         rate 0.41, weight 0.1     total 280/2000 = 0.14
    R_mid = 0.195, change = -0.11
    A: rate = 0.01 * 0.7 = +0.007   mix = +0.4 * (0.105 - 0.195) = -0.036   total -0.029 (26.4%)
    B: rate = 0.01 * 0.3 = +0.003   mix = -0.4 * (0.405 - 0.195) = -0.084   total -0.081 (73.6%)
    sum: rate +0.010 (-9.1%), mix -0.120 (109.1%), total -0.110
    Both segment rates rose and the total fell: the script must flag Simpson's paradox.

Worked case 2 (total mode with --count, checked by hand):
    X: 100 orders, 1000 revenue -> 120 orders, 1440 revenue   (v 10 -> 12)
    Y:  50 orders, 1000 revenue ->  40 orders,  720 revenue   (v 20 -> 18)
    total 2000 -> 2160, change +160
    X: volume = 20 * 11 = +220   value = 2 * 110 = +220   total +440 (275%)
    Y: volume = -10 * 19 = -190  value = -2 * 45 = -90    total -280 (-175%)
    sum: volume +30, value +130, total +160

Adapted from metric_decomposition.py in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher):
the same midpoint decomposition, rewritten without pandas, with the Simpson's
paradox check, the exact-sum check and input validation added.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from typing import Any

RATE_FORMULA = (
    "rate effect = (r_after - r_before) * (w_before + w_after) / 2; "
    "mix effect = (w_after - w_before) * ((r_before + r_after) / 2 - (R_before + R_after) / 2); "
    "the interaction term is split equally between the two"
)
TOTAL_FORMULA = (
    "volume effect = (n_after - n_before) * (v_before + v_after) / 2; "
    "value effect = (v_after - v_before) * (n_before + n_after) / 2; "
    "the interaction term is split equally between the two"
)


def die(message: str) -> None:
    sys.exit(f"decompose.py: {message}")


def read_sums(
    path: str, segment: str, period: str, before: str, after: str, cols: list[str]
) -> dict:
    """Sum each column per segment for the two periods. Returns {segment: {(col, 'a'|'b'): sum}}."""
    try:
        handle = open(path, newline="", encoding="utf-8-sig")  # noqa: SIM115 - the with below closes it
    except OSError as exc:
        die(f"cannot read {path}: {exc}")
    with handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [c for c in [segment, period, *cols] if c not in header]
        if missing:
            die(f"column(s) {missing} not in {path}. Columns found: {header}")
        sums: dict = defaultdict(lambda: defaultdict(float))
        seen = {before: 0, after: 0}
        periods_found = set()
        for line, row in enumerate(reader, start=2):
            p = (row[period] or "").strip()
            periods_found.add(p)
            if p not in seen:
                continue
            seen[p] += 1
            side = "a" if p == before else "b"
            seg = (row[segment] or "").strip() or "(blank)"
            for c in cols:
                raw = (row[c] or "").strip()
                try:
                    x = float(raw) if raw else 0.0
                except ValueError:
                    die(f"line {line}: {c}={raw!r} is not a number")
                if not math.isfinite(x):
                    die(f"line {line}: {c}={raw!r} is not finite")
                sums[seg][(c, side)] += x
    if before == after:
        die("--before and --after name the same period")
    for p, n in seen.items():
        if n == 0:
            die(f"no rows with {period}={p!r}. Values found: {sorted(periods_found)[:20]}")
    return sums


def decompose_rate(sums: dict, num: str, den: str) -> dict:
    for seg, s in sums.items():
        for side in "ab":
            if s[(den, side)] < 0:
                die(f"segment {seg!r} has a negative {den}; a denominator must be zero or more")
    den_a = sum(s[(den, "a")] for s in sums.values())
    den_b = sum(s[(den, "b")] for s in sums.values())
    if den_a <= 0 or den_b <= 0:
        die(f"total {den} is zero in one period; the rate is undefined there")
    total_a = sum(s[(num, "a")] for s in sums.values()) / den_a
    total_b = sum(s[(num, "b")] for s in sums.values()) / den_b
    mid = (total_a + total_b) / 2
    rows: list[dict[str, Any]] = []
    for seg, s in sums.items():
        da, db = s[(den, "a")], s[(den, "b")]
        wa, wb = da / den_a, db / den_b
        ra = s[(num, "a")] / da if da > 0 else None
        rb = s[(num, "b")] / db if db > 0 else None
        in_both = ra is not None and rb is not None
        ra_used = ra if ra is not None else rb
        rb_used = rb if rb is not None else ra
        if ra_used is None or rb_used is None:  # the segment is empty in both periods
            continue
        rate_effect = (rb_used - ra_used) * (wa + wb) / 2
        mix_effect = (wb - wa) * ((ra_used + rb_used) / 2 - mid)
        rows.append(
            {
                "segment": seg,
                "weight_before": wa,
                "weight_after": wb,
                "rate_before": ra,
                "rate_after": rb,
                "in_both_periods": in_both,
                "rate_effect": rate_effect,
                "mix_effect": mix_effect,
                "effect": rate_effect + mix_effect,
            }
        )
    change = total_b - total_a
    moves = [r["rate_after"] - r["rate_before"] for r in rows if r["in_both_periods"]]
    simpson = None
    if moves and change != 0:
        if change < 0 and all(m >= 0 for m in moves) and any(m > 0 for m in moves):
            simpson = "every segment's rate rose or held, and the total rate fell"
        elif change > 0 and all(m <= 0 for m in moves) and any(m < 0 for m in moves):
            simpson = "every segment's rate fell or held, and the total rate rose"
    return {
        "mode": "rate",
        "formula": RATE_FORMULA,
        "total_before": total_a,
        "total_after": total_b,
        "change": change,
        "effects": {
            "rate_effect": sum(r["rate_effect"] for r in rows),
            "mix_effect": sum(r["mix_effect"] for r in rows),
        },
        "simpsons_paradox": simpson,
        "segments": rows,
    }


def decompose_total(sums: dict, value: str, count: str | None) -> dict:
    total_a = sum(s[(value, "a")] for s in sums.values())
    total_b = sum(s[(value, "b")] for s in sums.values())
    rows: list[dict[str, Any]] = []
    for seg, s in sums.items():
        va, vb = s[(value, "a")], s[(value, "b")]
        row: dict[str, Any] = {
            "segment": seg,
            "value_before": va,
            "value_after": vb,
            "effect": vb - va,
        }
        if count:
            na, nb = s[(count, "a")], s[(count, "b")]
            if na < 0 or nb < 0:
                die(f"segment {seg!r} has a negative {count}; a count must be zero or more")
            if (na == 0 and va != 0) or (nb == 0 and vb != 0):
                die(
                    f"segment {seg!r} has {value} with zero {count} in one period; fix the count or drop --count"
                )
            if na == 0 and nb == 0:
                continue
            ua = va / na if na > 0 else None
            ub = vb / nb if nb > 0 else None
            ua_used = ua if ua is not None else ub
            ub_used = ub if ub is not None else ua
            assert ua_used is not None and ub_used is not None  # na or nb is above zero
            row |= {
                "count_before": na,
                "count_after": nb,
                "unit_value_before": ua,
                "unit_value_after": ub,
                "in_both_periods": ua is not None and ub is not None,
                "volume_effect": (nb - na) * (ua_used + ub_used) / 2,
                "value_effect": (ub_used - ua_used) * (na + nb) / 2,
            }
        rows.append(row)
    effects = {}
    if count:
        effects = {
            "volume_effect": sum(r["volume_effect"] for r in rows),
            "value_effect": sum(r["value_effect"] for r in rows),
        }
    return {
        "mode": "total",
        "formula": TOTAL_FORMULA if count else "effect = value_after - value_before per segment",
        "total_before": total_a,
        "total_after": total_b,
        "change": total_b - total_a,
        "effects": effects,
        "simpsons_paradox": None,
        "segments": rows,
    }


def check_exact(result: dict) -> None:
    """The decomposition is an identity. A residual means a bug or bad input, so stop."""
    change = result["change"]
    scale = max(abs(result["total_before"]), abs(result["total_after"]), 1e-12)
    by_segment = sum(r["effect"] for r in result["segments"])
    if abs(by_segment - change) > 1e-9 * scale:
        die(
            f"segment effects sum to {by_segment!r}, total change is {change!r}; this is a bug, report it"
        )
    if result["effects"]:
        by_effect = sum(result["effects"].values())
        if abs(by_effect - change) > 1e-9 * scale:
            die(
                f"effects sum to {by_effect!r}, total change is {change!r}; this is a bug, report it"
            )
    for r in result["segments"]:
        r["share_of_change"] = r["effect"] / change if change else None


def num(x: float | None, signed: bool = False) -> str:
    if x is None:
        return "-"
    text = f"{x:+.5g}" if signed else f"{x:.5g}"
    return "0" if text in ("-0", "+0") else text


def share(x: float | None) -> str:
    if x is None:
        return "n/a"
    return f"{x + 0.0 if abs(x) >= 5e-4 else 0.0:.1%}"


def table(header: list[str], body: list[list[str]]) -> str:
    widths = [max(len(str(r[i])) for r in [header, *body]) for i in range(len(header))]
    lines = []
    for r in [header, *body]:
        cells = [
            str(c).ljust(w) if i == 0 else str(c).rjust(w)
            for i, (c, w) in enumerate(zip(r, widths, strict=False))
        ]
        lines.append("  ".join(cells).rstrip())
    return "\n".join(lines)


def render(result: dict, label: str, before: str, after: str) -> str:
    change = result["change"]
    base = result["total_before"]
    relative = f", {change / base:+.1%}" if base else ""
    out = [
        f"{label}",
        f"{before} -> {after}: {num(base)} -> {num(result['total_after'])}  (change {num(change, True)}{relative})",
        "",
    ]
    for name, value in result["effects"].items():
        out.append(
            f"  {name.replace('_', ' '):<14}{num(value, True):>12}  {share(value / change if change else None):>8} of change"
        )
    if result["effects"]:
        out.append("")
    rows = sorted(result["segments"], key=lambda r: abs(r["effect"]), reverse=True)
    if result["mode"] == "rate":
        header = [
            "segment",
            "w_before",
            "w_after",
            "r_before",
            "r_after",
            "rate_effect",
            "mix_effect",
            "effect",
            "share",
        ]
        body = [
            [
                r["segment"],
                f"{r['weight_before']:.1%}",
                f"{r['weight_after']:.1%}",
                num(r["rate_before"]),
                num(r["rate_after"]),
                num(r["rate_effect"], True),
                num(r["mix_effect"], True),
                num(r["effect"], True),
                share(r["share_of_change"]),
            ]
            for r in rows
        ]
    elif result["effects"]:
        header = [
            "segment",
            "n_before",
            "n_after",
            "v_before",
            "v_after",
            "volume_effect",
            "value_effect",
            "effect",
            "share",
        ]
        body = [
            [
                r["segment"],
                num(r["count_before"]),
                num(r["count_after"]),
                num(r["unit_value_before"]),
                num(r["unit_value_after"]),
                num(r["volume_effect"], True),
                num(r["value_effect"], True),
                num(r["effect"], True),
                share(r["share_of_change"]),
            ]
            for r in rows
        ]
    else:
        header = ["segment", "before", "after", "effect", "share"]
        body = [
            [
                r["segment"],
                num(r["value_before"]),
                num(r["value_after"]),
                num(r["effect"], True),
                share(r["share_of_change"]),
            ]
            for r in rows
        ]
    out.append(table(header, body))
    out.append("")
    out.append(
        f"Check: segment effects sum to {num(sum(r['effect'] for r in rows), True)} = total change."
    )
    if not change:
        out.append(
            "No net change: shares are undefined. Read the effects, which offset each other."
        )
    elif any(abs(r["share_of_change"]) > 1 for r in rows):
        out.append(
            "A share over 100% means other segments moved the other way and offset part of it."
        )
    one_sided = [r["segment"] for r in rows if r.get("in_both_periods") is False]
    if one_sided:
        kind = "mix" if result["mode"] == "rate" else "volume"
        out.append(f"Present in one period only, counted wholly as {kind}: {', '.join(one_sided)}.")
    if result["simpsons_paradox"]:
        out.append("")
        out.append(f"SIMPSON'S PARADOX: {result['simpsons_paradox']}.")
        out.append(
            "The move is a change in mix. Report the segment rates and the shift in weights,"
        )
        out.append("and do not describe the total as a change in how any segment performs.")
    if result["mode"] == "total" and not result["effects"]:
        out.append("Pass --count to split each segment's change into volume and value.")
    out.append("")
    out.append(f"Formula: {result['formula']}.")
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser(
        description="Decompose a metric's change into per-segment effects that sum to the total."
    )
    p.add_argument("csv", help="CSV with a segment column, a period column and the measure columns")
    p.add_argument("--mode", choices=["rate", "total"], required=True)
    p.add_argument("--segment", required=True, help="segment column")
    p.add_argument("--period", required=True, help="period column")
    p.add_argument("--before", required=True, help="period value to compare from")
    p.add_argument("--after", required=True, help="period value to compare to")
    p.add_argument("--numerator", help="rate mode: numerator column")
    p.add_argument("--denominator", help="rate mode: denominator column")
    p.add_argument("--value", help="total mode: the summed value column")
    p.add_argument(
        "--count", help="total mode, optional: unit count column, to split volume from value"
    )
    p.add_argument("--json", help="also write the result to this path")
    a = p.parse_args()

    if a.mode == "rate":
        if not (a.numerator and a.denominator):
            die("rate mode needs --numerator and --denominator")
        if a.value or a.count:
            die("--value and --count belong to total mode")
        sums = read_sums(
            a.csv, a.segment, a.period, a.before, a.after, [a.numerator, a.denominator]
        )
        result = decompose_rate(sums, a.numerator, a.denominator)
        label = f"Rate: sum({a.numerator}) / sum({a.denominator}) by {a.segment}"
    else:
        if not a.value:
            die("total mode needs --value")
        if a.numerator or a.denominator:
            die("--numerator and --denominator belong to rate mode")
        cols = [a.value] + ([a.count] if a.count else [])
        sums = read_sums(a.csv, a.segment, a.period, a.before, a.after, cols)
        result = decompose_total(sums, a.value, a.count)
        label = f"Total: sum({a.value}) by {a.segment}"

    check_exact(result)
    result |= {"before": a.before, "after": a.after, "segment_column": a.segment}
    print(render(result, label, a.before, a.after))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)


if __name__ == "__main__":
    main()
