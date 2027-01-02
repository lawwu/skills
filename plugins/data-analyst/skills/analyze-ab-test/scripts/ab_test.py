# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "scipy>=1.10", "pandas>=2.0"]
# ///
"""Two-arm A/B test: SRM check, arm estimates, absolute and relative lift with intervals.

Methods:

  SRM            Chi-square goodness of fit (1 df) of randomization units per arm
                 against the planned split. Untrustworthy when p < 0.001.
                 --control-n and --treatment-n alone run this check only.
  Counts input   p-value: two-proportion z-test, pooled variance.
                 Absolute lift interval: Wald, unpooled variance.
  CSV input      One row per randomization unit, or finer rows plus --cluster-col.
                 Rows are summed to the randomization unit; each arm's estimate is
                 sum(value) / sum(denominator) (denominator = row count unless
                 --denominator-col is given). Variance by the delta method:
                   Var(R) = var(y_i - R*d_i, ddof=1) / (k * dbar^2),  k units.
                 With one row per unit and no denominator this is Welch's t-test.
                 p-value and intervals use Student t with Welch-Satterthwaite df.
  Relative lift  Delta method on the log ratio (Katz interval for proportions):
                   log(R_t/R_c) +- q * sqrt(V_t/R_t^2 + V_c/R_c^2), exponentiated, minus 1.
                 Needs both arm estimates > 0.
  --bootstrap B  Percentile intervals, resampling randomization units within arm.
  Detectable     (q_(1-alpha/2) + z_0.80) * SE of the absolute lift, from the observed SE.

Worked case (checked by hand):

  uv run ab_test.py --control-n 10000 --control-x 1000 --treatment-n 10000 --treatment-x 1100
    rates 10.00% vs 11.00%; absolute lift +1.00 points
    pooled p = 0.105, SE0 = sqrt(0.105*0.895*2/10000) = 0.0043353, z = 2.3066, p = 0.02107
    Wald SE = sqrt(0.09/10000 + 0.0979/10000) = 0.0043347
      95% CI = 0.01 +- 1.95996*0.0043347 = [+0.150, +1.850] points
    relative lift +10.0%; SE(log) = sqrt(0.9/1000 + 0.89/1100) = 0.041341
      95% CI = exp(0.09531 +- 0.08103) - 1 = [+1.44%, +19.28%]
    SRM chi-square = 0, p = 1
    detectable at 80% power: (1.95996 + 0.84162)*0.0043347 = 1.214 points

  SRM: 50,000 vs 51,000 on a planned 50/50 split
    chi-square = 2 * 500^2 / 50500 = 9.901, p = 0.00165 (suspicious, above the 0.001 line)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass

import numpy as np
from scipy import stats

SRM_THRESHOLD = 0.001


def fail(msg: str) -> None:
    sys.exit(f"error: {msg}")


@dataclass
class Arm:
    label: str
    units: int  # randomization units
    denom: float  # analysis units (rows or summed denominator)
    estimate: float
    variance: float  # variance of the estimate
    df: float  # degrees of freedom behind the variance (inf for counts)
    y: np.ndarray | None = None  # per-unit numerator sums
    d: np.ndarray | None = None  # per-unit denominator sums


def arm_from_counts(label: str, n: int, x: int) -> Arm:
    if n <= 0:
        fail(f"{label}: n must be positive")
    if not 0 <= x <= n:
        fail(f"{label}: conversions must be between 0 and n")
    if x == 0 or x == n:
        fail(
            f"{label}: {x} conversions of {n}. The normal approximation does not apply to an "
            "arm with no conversions or no non-conversions; use an exact test"
        )
    p = x / n
    return Arm(label, n, float(n), p, p * (1 - p) / n, math.inf)


def arm_from_units(label: str, y: np.ndarray, d: np.ndarray) -> Arm:
    k = len(y)
    if k < 2:
        fail(f"{label}: needs at least 2 randomization units, found {k}")
    dsum = d.sum()
    if dsum <= 0:
        fail(f"{label}: the denominator sums to {dsum:g}; it must be positive")
    r = y.sum() / dsum
    lin = (y - r * d) / d.mean()
    var = lin.var(ddof=1) / k
    if var == 0:
        fail(f"{label}: the metric has no variation across units; nothing to test")
    return Arm(label, k, float(dsum), float(r), float(var), k - 1, y, d)


def srm(units_c: int, units_t: int, split: float) -> dict:
    total = units_c + units_t
    exp_c, exp_t = total * split, total * (1 - split)
    chi2 = (units_c - exp_c) ** 2 / exp_c + (units_t - exp_t) ** 2 / exp_t
    p = float(stats.chi2.sf(chi2, 1))
    return {
        "planned_control_share": split,
        "observed_control_share": units_c / total,
        "expected_control": exp_c,
        "expected_treatment": exp_t,
        "chi2": chi2,
        "p_value": p,
        "threshold": SRM_THRESHOLD,
        "mismatch": p < SRM_THRESHOLD,
    }


def p_from_stat(stat: float, df: float, alternative: str) -> float:
    dist = stats.norm if math.isinf(df) else stats.t(df)
    if alternative == "greater":
        return float(dist.sf(stat))
    if alternative == "less":
        return float(dist.cdf(stat))
    return float(2 * dist.sf(abs(stat)))


def compare(c: Arm, t: Arm, conf: float, alternative: str, counts: bool) -> dict:
    alpha = 1 - conf
    diff = t.estimate - c.estimate
    se = math.sqrt(c.variance + t.variance)
    if counts:
        df = math.inf
        x_c, x_t = c.estimate * c.units, t.estimate * t.units
        pool = (x_c + x_t) / (c.units + t.units)
        se_test = math.sqrt(pool * (1 - pool) * (1 / c.units + 1 / t.units))
        test = "two-proportion z-test, pooled variance"
        ci_method = "Wald, unpooled variance, normal quantile"
    else:
        df = (c.variance + t.variance) ** 2 / (c.variance**2 / c.df + t.variance**2 / t.df)
        se_test = se
        test = "Welch t-test on delta-method (linearized) unit values"
        ci_method = "delta-method variance per arm, Student t quantile, Welch-Satterthwaite df"
    stat = diff / se_test
    q = float(stats.norm.ppf(1 - alpha / 2) if math.isinf(df) else stats.t.ppf(1 - alpha / 2, df))
    out = {
        "test": test,
        "alternative": alternative,
        "statistic": stat,
        "df": None if math.isinf(df) else df,
        "p_value": p_from_stat(stat, df, alternative),
        "confidence": conf,
        "absolute_lift": diff,
        "absolute_se": se,
        "absolute_ci": [diff - q * se, diff + q * se],
        "absolute_ci_method": ci_method,
        "relative_lift": None,
        "relative_ci": None,
        "relative_ci_method": None,
    }
    if c.estimate > 0 and t.estimate > 0:
        log_ratio = math.log(t.estimate / c.estimate)
        se_log = math.sqrt(t.variance / t.estimate**2 + c.variance / c.estimate**2)
        out.update(
            relative_lift=math.expm1(log_ratio),
            relative_ci=[
                math.expm1(log_ratio - q * se_log),
                math.expm1(log_ratio + q * se_log),
            ],
            relative_ci_method="delta method on the log ratio" + (" (Katz)" if counts else ""),
        )
    elif c.estimate != 0:
        out["relative_lift"] = diff / c.estimate
        out["relative_ci_method"] = (
            "not computed: the log-ratio interval needs both arm estimates > 0; "
            "use --bootstrap, or report the absolute lift only"
        )
    z_power = float(stats.norm.ppf(0.8))
    mde = (q + z_power) * se
    out["detectable_at_80_power"] = {
        "absolute": mde,
        "relative": mde / abs(c.estimate) if c.estimate else None,
        "method": f"(q + z_0.80) * observed SE, two-sided alpha {alpha:.3g}",
    }
    return out


def bootstrap(c: Arm, t: Arm, conf: float, reps: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)

    def draws(a: Arm) -> np.ndarray:
        assert a.y is not None and a.d is not None  # --bootstrap reads rows, never counts
        out = np.empty(reps)
        for i in range(reps):
            idx = rng.integers(0, a.units, a.units)
            out[i] = a.y[idx].sum() / a.d[idx].sum()
        return out

    bc, bt = draws(c), draws(t)
    lo, hi = 100 * (1 - conf) / 2, 100 * (1 + conf) / 2
    res = {
        "reps": reps,
        "seed": seed,
        "method": "percentile bootstrap, randomization units resampled within arm",
        "absolute_ci": [float(v) for v in np.percentile(bt - bc, [lo, hi])],
        "relative_ci": None,
    }
    if (bc > 0).all():
        res["relative_ci"] = [float(v) for v in np.percentile(bt / bc - 1, [lo, hi])]
    return res


def load_csv(a: argparse.Namespace) -> tuple[Arm, Arm, list[str]]:
    import pandas as pd

    notes: list[str] = []
    df = pd.read_csv(a.csv)
    needed = [a.arm_col, a.value_col] + [col for col in (a.cluster_col, a.denominator_col) if col]
    missing = [col for col in needed if col not in df.columns]
    if missing:
        fail(f"column(s) {missing} not in {a.csv}; found {list(df.columns)}")
    df[a.arm_col] = df[a.arm_col].astype(str)
    arms = sorted(df[a.arm_col].unique())
    for lab in (a.control, a.treatment):
        if lab not in arms:
            fail(
                f"arm '{lab}' not found in column '{a.arm_col}'; found {arms}. "
                "Set --control and --treatment"
            )
    if a.control == a.treatment:
        fail("--control and --treatment are the same arm")
    extra = [x for x in arms if x not in (a.control, a.treatment)]
    if extra:
        notes.append(
            f"arms {extra} ignored. SRM is tested on the two compared arms only: "
            "pass their planned split relative to each other, and test the full "
            "allocation separately"
        )
    df = df[df[a.arm_col].isin([a.control, a.treatment])]
    for col in (a.value_col, a.denominator_col):
        if col:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            bad = int(df[col].isna().sum())
            if bad:
                fail(
                    f"{bad} rows have a missing or non-numeric '{col}'. Decide what a "
                    "missing value means (0 for no conversion, or drop) before the test"
                )
    df["_d"] = df[a.denominator_col] if a.denominator_col else 1.0
    if (df["_d"] < 0).any():
        fail(f"negative values in '{a.denominator_col}'")
    if a.cluster_col:
        if df[a.cluster_col].isna().any():
            fail(f"{int(df[a.cluster_col].isna().sum())} rows have no '{a.cluster_col}'")
        both = df.groupby(a.cluster_col)[a.arm_col].nunique()
        crossed = int((both > 1).sum())
        if crossed:
            fail(
                f"{crossed} of {len(both)} '{a.cluster_col}' values appear in both arms. "
                "Assignment is not clean: find out why before any analysis"
            )
        g = (
            df.groupby([a.arm_col, a.cluster_col], sort=False)
            .agg(_y=(a.value_col, "sum"), _d=("_d", "sum"))
            .reset_index()
        )
    else:
        g = df.rename(columns={a.value_col: "_y"})
        notes.append(
            "no --cluster-col: each row is taken as one independent randomization unit. "
            "If a unit can have several rows, the interval is too narrow"
        )
    out = []
    for lab in (a.control, a.treatment):
        sub = g[g[a.arm_col] == lab]
        out.append(arm_from_units(lab, sub["_y"].to_numpy(float), sub["_d"].to_numpy(float)))
    for arm in out:
        if arm.units < 30:
            notes.append(
                f"{arm.label}: {arm.units} randomization units. Cluster-robust intervals "
                "undercover with few clusters; prefer a permutation test on unit totals"
            )
    return out[0], out[1], notes


def parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--control-n", type=int)
    p.add_argument("--control-x", type=int, help="control conversions")
    p.add_argument("--treatment-n", type=int)
    p.add_argument("--treatment-x", type=int, help="treatment conversions")
    p.add_argument("--csv", help="per-unit (or finer) rows")
    p.add_argument("--arm-col", default="arm")
    p.add_argument("--value-col", default="value")
    p.add_argument("--cluster-col", help="randomization unit id when rows are finer than it")
    p.add_argument(
        "--denominator-col",
        help="denominator of a ratio metric (sessions for clicks per session)",
    )
    p.add_argument("--control", default="control", help="control label in --arm-col")
    p.add_argument("--treatment", default="treatment", help="treatment label in --arm-col")
    p.add_argument(
        "--planned-split",
        type=float,
        default=0.5,
        help="planned control share of the two compared arms",
    )
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument(
        "--alternative",
        choices=["two-sided", "greater", "less"],
        default="two-sided",
        help="p-value direction for treatment minus control; intervals stay two-sided",
    )
    p.add_argument("--bootstrap", type=int, default=0, help="bootstrap replicates (CSV input)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--json", help="write the result as JSON to this path")
    return p.parse_args()


def pct(x: float) -> str:
    return f"{x * 100:+.2f}%"


def srm_lines(units_c: int, units_t: int, s: dict) -> list[str]:
    lines = []
    if s["mismatch"]:
        lines += [
            "UNTRUSTWORTHY: sample ratio mismatch. The arms are not comparable.",
            "Find the cause before reading any lift.",
            "",
        ]
    return lines + [
        "Sample ratio mismatch (chi-square, 1 df, randomization units)",
        (
            f"  control {units_c:,} (expected {s['expected_control']:,.1f}), "
            f"treatment {units_t:,} (expected {s['expected_treatment']:,.1f})"
        ),
        (
            f"  planned control share {s['planned_control_share']:.4g}, "
            f"observed {s['observed_control_share']:.4f}"
        ),
        (
            f"  chi-square {s['chi2']:.4f}, p = {s['p_value']:.4g} "
            f"-> {'MISMATCH (p < 0.001)' if s['mismatch'] else 'no mismatch at p < 0.001'}"
        ),
    ]


def render(o: dict) -> str:
    c, t, s, r = o["control"], o["treatment"], o["srm"], o["result"]
    is_rate = o["input"] == "counts"

    def est(v: float) -> str:
        return f"{v:.4%}" if is_rate else f"{v:.6g}"

    def eff(v: float) -> str:
        return f"{v * 100:+.3f} points" if is_rate else f"{v:+.6g}"

    lines = srm_lines(c["units"], t["units"], s)
    lines += [
        "",
        "Arms",
    ]
    for a in (c, t):
        extra = (
            "" if a["denominator"] == a["units"] else f", {a['denominator']:,.0f} analysis units"
        )
        lines.append(
            f"  {a['label']}: {est(a['estimate'])}  ({a['units']:,} randomization units{extra})"
        )
    mark = "" if o["trustworthy"] else "  [UNTRUSTWORTHY]"
    conf = f"{r['confidence']:.0%}"
    lines += [
        "",
        f"Lift, treatment minus control{mark}",
        (
            f"  absolute: {eff(r['absolute_lift'])}, {conf} CI "
            f"[{eff(r['absolute_ci'][0])}, {eff(r['absolute_ci'][1])}]"
        ),
        f"    method: {r['absolute_ci_method']}",
    ]
    if r["relative_ci"]:
        lines += [
            (
                f"  relative: {pct(r['relative_lift'])}, {conf} CI "
                f"[{pct(r['relative_ci'][0])}, {pct(r['relative_ci'][1])}]"
            ),
            f"    method: {r['relative_ci_method']}",
        ]
    elif r["relative_lift"] is not None:
        lines += [
            f"  relative: {pct(r['relative_lift'])}, no interval",
            f"    {r['relative_ci_method']}",
        ]
    else:
        lines.append("  relative: undefined, the control estimate is 0")
    df = "" if r["df"] is None else f", df = {r['df']:.1f}"
    lines += [
        (
            f"  p-value: {r['p_value']:.4g} ({r['alternative']}; {r['test']}; "
            f"statistic {r['statistic']:.4f}{df})"
        ),
    ]
    b = o.get("bootstrap")
    if b:
        lines.append(
            f"  bootstrap ({b['reps']} reps, seed {b['seed']}): absolute "
            f"[{eff(b['absolute_ci'][0])}, {eff(b['absolute_ci'][1])}]"
            + (
                f", relative [{pct(b['relative_ci'][0])}, {pct(b['relative_ci'][1])}]"
                if b["relative_ci"]
                else ", relative not computed (a resampled control estimate was <= 0)"
            )
        )
        lines.append(f"    method: {b['method']}")
    m = r["detectable_at_80_power"]
    rel = f" ({m['relative']:.2%} of control)" if m["relative"] is not None else ""
    lines += [
        "",
        "Smallest true effect this test had 80% power to detect",
        f"  {eff(m['absolute']).lstrip('+')}{rel}",
        f"    method: {m['method']}",
    ]
    for n in o["notes"]:
        lines.append(f"note: {n}")
    return "\n".join(lines)


def main() -> None:
    a = parse()
    if not 0 < a.planned_split < 1:
        fail("--planned-split is the control share, strictly between 0 and 1")
    if not 0.5 <= a.confidence < 1:
        fail("--confidence must be in [0.5, 1), for example 0.95")
    counts = [a.control_n, a.control_x, a.treatment_n, a.treatment_x]
    has_counts = any(v is not None for v in counts)
    if has_counts and a.csv:
        fail("give counts or --csv, not both")
    if not has_counts and not a.csv:
        fail(
            "give --control-n --control-x --treatment-n --treatment-x, or --csv with "
            "--arm-col and --value-col"
        )
    notes: list[str] = []
    if (
        a.control_n is not None
        and a.treatment_n is not None
        and a.control_x is None
        and a.treatment_x is None
    ):
        if a.control_n <= 0 or a.treatment_n <= 0:
            fail("--control-n and --treatment-n must be positive")
        s = srm(a.control_n, a.treatment_n, a.planned_split)
        print("\n".join(srm_lines(a.control_n, a.treatment_n, s)))
        if a.json:
            with open(a.json, "w") as f:
                json.dump(
                    {"input": "srm_only", "trustworthy": not s["mismatch"], "srm": s}, f, indent=2
                )
        return
    if has_counts:
        if any(v is None for v in counts):
            fail("counts input needs all four: --control-n --control-x --treatment-n --treatment-x")
        if a.bootstrap:
            fail("--bootstrap needs --csv")
        c = arm_from_counts("control", a.control_n, a.control_x)
        t = arm_from_counts("treatment", a.treatment_n, a.treatment_x)
        small = min(
            a.control_x,
            a.treatment_x,
            a.control_n - a.control_x,
            a.treatment_n - a.treatment_x,
        )
        if small < 10:
            notes.append(
                f"smallest cell has {small} events: Wald and Katz intervals are unreliable "
                "here; use Fisher's exact test and a score interval"
            )
        notes.append(
            "counts input assumes each of the n units was randomized independently; "
            "if n counts sessions or events under user randomization, use --csv with --cluster-col"
        )
    else:
        c, t, notes = load_csv(a)
    s = srm(c.units, t.units, a.planned_split)
    out = {
        "input": "counts" if has_counts else "csv",
        "trustworthy": not s["mismatch"],
        "srm": s,
        "control": {
            "label": c.label,
            "units": c.units,
            "denominator": c.denom,
            "estimate": c.estimate,
            "se": math.sqrt(c.variance),
        },
        "treatment": {
            "label": t.label,
            "units": t.units,
            "denominator": t.denom,
            "estimate": t.estimate,
            "se": math.sqrt(t.variance),
        },
        "result": compare(c, t, a.confidence, a.alternative, has_counts),
        "notes": notes,
    }
    if a.bootstrap:
        if a.bootstrap < 1000:
            fail("--bootstrap needs at least 1000 replicates for a 95% percentile interval")
        out["bootstrap"] = bootstrap(c, t, a.confidence, a.bootstrap, a.seed)
    print(render(out))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
