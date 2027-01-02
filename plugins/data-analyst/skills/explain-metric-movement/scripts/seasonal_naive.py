# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Seasonal naive on one regular series: the benchmark, the expected range for
each past point, and a short forecast with an interval.

Expected value of y[t] is y[t - m], the value one season (m periods) earlier.
The seasonal difference e[t] = y[t] - y[t - m] is the error of that guess.

Benchmark  mean absolute error of seasonal naive against plain naive (y[t-1])
           over the same points. Any other method has to beat the lower of the two.
Anomalies  a point is flagged when e[t] is more than --z robust standard
           deviations from the median of e, where the robust standard deviation
           is 1.4826 * MAD. The median carries steady growth, so a trend alone
           is not flagged. A flagged point is the base for the point one season
           later, so that later point is marked as an echo when it is flagged
           the other way.
Forecast   h steps ahead = y[T + h - m*k], k = ceil(h / m).
           With --drift, add k * mean(e).
           Interval = point +/- q * s * sqrt(k), q the normal quantile for
           --level, s = sqrt(mean(e^2)) without drift, or the sample standard
           deviation of e with drift. Approximate: it treats the errors as
           normal and independent.

Usage:
    uv run seasonal_naive.py series.csv --date month --value revenue --season 12 \
        [--horizon 3] [--drift] [--level 0.95] [--z 3] [--json out.json]

Input: CSV, one row per period, complete periods only, no gaps. --season is the
number of rows in one cycle: 7 for daily data with a weekly pattern, 12 for
monthly, 52 for weekly, 1 for no seasonality.

Worked case (quarterly, m = 4, checked by hand):
    y = 10 20 30 40 | 11 23 32 42 | 14 24 34 62
    e = 1 3 2 2 3 1 2 20                       (8 seasonal differences)
    MAE seasonal naive = 34 / 8 = 4.25
    MAE naive, same points = (29+12+9+10+28+10+10+28) / 8 = 17.0     ratio 0.25
    median(e) = 2, MAD = 1, robust sd = 1.4826, z = 3 -> band +/- 4.4478
    last point: expected 42 + 2 = 44, range 39.55 to 48.45, actual 62 -> flagged
    forecast, no drift: s = sqrt(432 / 8) = 7.3485, q = 1.95996
        h1 = 14 +/- 14.403    h4 = 62 +/- 14.403    h5 = 14 +/- 20.369 (k = 2)
    forecast, --drift: mean(e) = 4.25, s = sqrt(287.5 / 7) = 6.4087
        h1 = 18.25 +/- 12.561    h5 = 22.5 +/- 17.764

Method after Hyndman and Athanasopoulos, Forecasting: Principles and Practice
(seasonal naive and its prediction interval). The idea of a z-score check on a
metric stream comes from ts_analyzer.py in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher);
this script scores the seasonal difference with a robust spread instead of the raw level.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import sys
from datetime import date
from statistics import NormalDist, mean, median, stdev


def die(message: str) -> None:
    sys.exit(f"seasonal_naive.py: {message}")


def load(path: str, date_col: str, value_col: str) -> tuple[list[str], list[float]]:
    try:
        handle = open(path, newline="", encoding="utf-8-sig")  # noqa: SIM115 - the with below closes it
    except OSError as exc:
        die(f"cannot read {path}: {exc}")
    with handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [c for c in [date_col, value_col] if c not in header]
        if missing:
            die(f"column(s) {missing} not in {path}. Columns found: {header}")
        rows = []
        for line, row in enumerate(reader, start=2):
            label = (row[date_col] or "").strip()
            raw = (row[value_col] or "").strip()
            if not raw:
                die(
                    f"line {line}: {value_col} is empty. Fill the gap on purpose (zero or missing?) before running"
                )
            try:
                x = float(raw)
            except ValueError:
                die(f"line {line}: {value_col}={raw!r} is not a number")
            if not math.isfinite(x):
                die(f"line {line}: {value_col}={raw!r} is not finite")
            rows.append((label, x))
    rows.sort(key=lambda r: r[0])
    labels = [r[0] for r in rows]
    if len(set(labels)) != len(labels):
        dup = next(x for x in labels if labels.count(x) > 1)
        die(f"{date_col}={dup!r} appears more than once; aggregate to one row per period first")
    check_spacing(labels, date_col)
    return labels, [r[1] for r in rows]


def check_spacing(labels: list[str], date_col: str) -> None:
    """Stop on a gap when the labels are ISO dates. Other labels are taken as given."""
    try:
        days = [date.fromisoformat(x[:10] if len(x) >= 10 else x + "-01") for x in labels]
    except ValueError:
        return
    gaps = [(b - a).days for a, b in itertools.pairwise(days)]
    if not gaps:
        return
    regular = (
        len(set(gaps)) == 1 or all(28 <= g <= 31 for g in gaps) or all(89 <= g <= 92 for g in gaps)
    )
    if not regular:
        usual = max(set(gaps), key=gaps.count)
        i = gaps.index(max(gaps))
        die(
            f"uneven spacing in {date_col}: {labels[i]} to {labels[i + 1]} is {gaps[i]} days, the usual step is {usual}. "
            "Add the missing periods with an explicit value before running"
        )


def analyse(
    labels: list[str], y: list[float], m: int, horizon: int, drift: bool, level: float, z: float
) -> dict:
    n = len(y)
    if n < 2 * m or n - m < 4:
        die(
            f"{n} periods is too few for --season {m}: need at least {max(2 * m, m + 4)} (two full cycles)"
        )
    e = [y[t] - y[t - m] for t in range(m, n)]
    mae_seasonal = mean(abs(x) for x in e)
    mae_naive = mean(abs(y[t] - y[t - 1]) for t in range(m, n))

    centre = median(e)
    robust_sd = 1.4826 * median(abs(x - centre) for x in e)
    band = z * robust_sd
    points = []
    flagged_sign: dict[int, int] = {}
    for i, t in enumerate(range(m, n)):
        expected = y[t - m] + centre
        deviation = e[i] - centre
        flagged = robust_sd > 0 and abs(deviation) > band
        if flagged:
            flagged_sign[t] = 1 if deviation > 0 else -1
        echo = flagged and flagged_sign.get(t - m) == -flagged_sign[t]
        points.append(
            {
                "period": labels[t],
                "actual": y[t],
                "expected": expected,
                "low": expected - band,
                "high": expected + band,
                "robust_z": deviation / robust_sd if robust_sd > 0 else None,
                "flagged": flagged,
                "echo_of": labels[t - m] if echo else None,
            }
        )

    step = mean(e) if drift else 0.0
    spread = stdev(e) if drift else math.sqrt(mean(x * x for x in e))
    q = NormalDist().inv_cdf(0.5 + level / 2)
    forecast = []
    for h in range(1, horizon + 1):
        k = math.ceil(h / m)
        source = n - 1 + h - m * k
        point = y[source] + k * step
        half = q * spread * math.sqrt(k)
        forecast.append(
            {
                "step": h,
                "based_on": labels[source],
                "point": point,
                "low": point - half,
                "high": point + half,
                "base_flagged": source in flagged_sign,
            }
        )
    return {
        "periods": n,
        "season": m,
        "first": labels[0],
        "last": labels[-1],
        "mae_seasonal_naive": mae_seasonal,
        "mae_naive": mae_naive,
        "mae_ratio": mae_seasonal / mae_naive if mae_naive else None,
        "median_seasonal_difference": centre,
        "robust_sd": robust_sd,
        "z": z,
        "points": points,
        "drift": drift,
        "level": level,
        "forecast_spread": spread,
        "forecast": forecast,
    }


def fmt(x: float | None) -> str:
    return "-" if x is None else f"{x:.5g}"


def render(r: dict) -> str:
    m = r["season"]
    out = [
        f"{r['periods']} periods, {r['first']} to {r['last']}, season = {m}.",
        "",
        "Benchmark (mean absolute error over the same points)",
        f"  seasonal naive  {fmt(r['mae_seasonal_naive'])}",
        f"  naive           {fmt(r['mae_naive'])}",
    ]
    ratio = r["mae_ratio"]
    if m == 1:
        out.append("  With --season 1 the two are the same method.")
    elif ratio is not None and ratio >= 1:
        out.append(
            f"  Ratio {ratio:.2f}: seasonal naive does not beat naive. The cycle of {m} is weak or wrong here;"
        )
        out.append("  rerun with --season 1 and read the ranges below with that in mind.")
    elif ratio is not None:
        out.append(f"  Ratio {ratio:.2f}: seasonal naive is the benchmark to beat.")
    out += [
        "",
        f"Expected range: same period one season earlier + median change ({fmt(r['median_seasonal_difference'])}),",
        f"+/- {r['z']:g} robust sd ({fmt(r['robust_sd'])}).",
    ]
    flagged = [p for p in r["points"] if p["flagged"]]
    if r["robust_sd"] == 0:
        out.append(
            "  The seasonal differences barely vary (MAD = 0), so no range can be set. Nothing flagged."
        )
    elif not flagged:
        out.append(f"  No point of the {len(r['points'])} checked falls outside its range.")
    else:
        out.append(f"  Points checked: {len(r['points'])}. Outside their range: {len(flagged)}.")
        for p in flagged:
            note = (
                f"  (echo of {p['echo_of']}: its base was itself flagged)" if p["echo_of"] else ""
            )
            out.append(
                f"  {p['period']}  actual {fmt(p['actual'])}  expected {fmt(p['low'])} to {fmt(p['high'])}"
                f"  robust z {p['robust_z']:+.1f}{note}"
            )
    if r["forecast"]:
        kind = "seasonal naive with drift" if r["drift"] else "seasonal naive"
        out += [
            "",
            f"Forecast ({kind}, {r['level']:.0%} interval, error spread {fmt(r['forecast_spread'])})",
        ]
        for f in r["forecast"]:
            mark = "  <- repeats a flagged point" if f["base_flagged"] else ""
            out.append(
                f"  +{f['step']:<3} {fmt(f['point']):>10}  [{fmt(f['low'])}, {fmt(f['high'])}]  from {f['based_on']}{mark}"
            )
        out.append(
            "  The interval is approximate (normal, independent errors) and widens each full season ahead."
        )
        if any(f["base_flagged"] for f in r["forecast"]):
            out.append(
                "  A forecast built on a flagged point carries that point's cause forward. Decide whether it repeats."
            )
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser(
        description="Seasonal naive benchmark, expected ranges and a simple forecast."
    )
    p.add_argument("csv", help="CSV with one row per period")
    p.add_argument("--date", required=True, help="period column (sorts as text: use ISO dates)")
    p.add_argument("--value", required=True, help="metric column")
    p.add_argument(
        "--season", type=int, required=True, help="rows per cycle: 7, 12, 52; 1 for none"
    )
    p.add_argument("--horizon", type=int, default=0, help="periods to forecast (default 0: none)")
    p.add_argument(
        "--drift",
        action="store_true",
        help="add the mean season-over-season change to the forecast",
    )
    p.add_argument("--level", type=float, default=0.95, help="interval level (default 0.95)")
    p.add_argument(
        "--z", type=float, default=3.0, help="robust sds for the expected range (default 3)"
    )
    p.add_argument("--json", help="also write the result to this path")
    a = p.parse_args()

    if a.season < 1:
        die("--season must be 1 or more")
    if a.horizon < 0:
        die("--horizon must be zero or more")
    if not 0 < a.level < 1:
        die("--level must be between 0 and 1, for example 0.95")
    if a.z <= 0:
        die("--z must be positive")
    labels, y = load(a.csv, a.date, a.value)
    result = analyse(labels, y, a.season, a.horizon, a.drift, a.level, a.z)
    print(render(result))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)


if __name__ == "__main__":
    main()
