# /// script
# requires-python = ">=3.10"
# dependencies = ["scipy>=1.10"]
# ///
"""Sample size, detectable effect, power and duration for a two-arm experiment.

Methods (normal approximation, fixed horizon, one look):

  proportion  Two-proportion z-test with the pooled variance under the null:
                n_c = [ z_a*sqrt(pbar*qbar*(1 + 1/r)) + z_b*sqrt(p1*q1 + p2*q2/r) ]^2 / d^2
              p1 = baseline, p2 = p1 + d, r = n_treatment / n_control,
              pbar = (p1 + r*p2) / (1 + r), z_a = z(1 - alpha/sides), z_b = z(power).
  mean        Two-sample z-test, one standard deviation for both arms:
                n_c = (z_a + z_b)^2 * sd^2 * (1 + 1/r) / d^2

  Every n is then multiplied by design_effect * (1 - cuped_rho^2).
  Design effect for cluster randomization: 1 + ((1 + cv^2)*m - 1)*icc, with m the
  mean cluster size and cv the coefficient of variation of cluster size.

Worked case (checked by hand and against
statsmodels.stats.proportion.power_proportions_2indep):

  uv run sample_size.py --metric proportion --baseline 0.10 --mde-abs 0.02
    pbar = 0.11, z_a = 1.959964, z_b = 0.841621
    n = (1.959964*sqrt(0.1958) + 0.841621*sqrt(0.1956))^2 / 0.02^2 = 3840.8
    -> 3,841 per arm
  (The unpooled shortcut (z_a + z_b)^2*(p1*q1 + p2*q2)/d^2 gives 3,839.)

  uv run sample_size.py --metric mean --baseline 50 --sd 60 --mde-abs 3
    n = 2*(1.959964 + 0.841621)^2 * 60^2 / 3^2 = 6279.1 -> 6,280 per arm

Usage:
  sample size   --mde-abs D | --mde-rel R
  detectable    --n-control N | --days D --daily-traffic T
  power         an MDE together with an n
"""

from __future__ import annotations

import argparse
import json
import math
import sys

from scipy.optimize import brentq
from scipy.stats import norm


def fail(msg: str) -> None:
    sys.exit(f"error: {msg}")


def z_crit(alpha: float, sides: int) -> float:
    return float(norm.ppf(1 - alpha / sides))


def variance_multiplier(a: argparse.Namespace) -> tuple[float, float, float]:
    """Return (design_effect, cuped_factor, product)."""
    deff = 1.0
    if a.design_effect is not None:
        if a.icc is not None or a.cluster_size is not None:
            fail("give --design-effect, or --icc with --cluster-size, not both")
        if a.design_effect < 1:
            fail("--design-effect must be >= 1 (use --cuped-rho for variance reduction)")
        deff = a.design_effect
    elif a.icc is not None or a.cluster_size is not None:
        if a.icc is None or a.cluster_size is None:
            fail("--icc and --cluster-size go together")
        if not 0 <= a.icc <= 1:
            fail("--icc must be between 0 and 1")
        if a.cluster_size < 1:
            fail("--cluster-size must be >= 1")
        deff = 1 + ((1 + a.cluster_size_cv**2) * a.cluster_size - 1) * a.icc
    cuped = 1.0
    if a.cuped_rho is not None:
        if not -1 < a.cuped_rho < 1:
            fail("--cuped-rho is a correlation strictly between -1 and 1")
        cuped = 1 - a.cuped_rho**2
    return deff, cuped, deff * cuped


def n_control_proportion(
    p1: float, d: float, r: float, alpha: float, power: float, sides: int
) -> float:
    p2 = p1 + d
    pbar = (p1 + r * p2) / (1 + r)
    za, zb = z_crit(alpha, sides), float(norm.ppf(power))
    num = za * math.sqrt(pbar * (1 - pbar) * (1 + 1 / r)) + zb * math.sqrt(
        p1 * (1 - p1) + p2 * (1 - p2) / r
    )
    return num**2 / d**2


def power_proportion(p1: float, d: float, n_c: float, r: float, alpha: float, sides: int) -> float:
    """Power of the pooled z-test in the direction of d (far tail ignored)."""
    p2 = p1 + d
    pbar = (p1 + r * p2) / (1 + r)
    se0 = math.sqrt(pbar * (1 - pbar) * (1 / n_c + 1 / (r * n_c)))
    se1 = math.sqrt(p1 * (1 - p1) / n_c + p2 * (1 - p2) / (r * n_c))
    return float(norm.cdf((abs(d) - z_crit(alpha, sides) * se0) / se1))


def mde_proportion(
    p1: float,
    n_c: float,
    r: float,
    alpha: float,
    power: float,
    sides: int,
    direction: int,
) -> float | None:
    """Smallest |d| in one direction reaching the target power, or None."""
    eps = 1e-9
    hi = (1 - p1 - eps) if direction > 0 else (p1 - eps)

    def gap(x: float) -> float:
        return power_proportion(p1, direction * x, n_c, r, alpha, sides) - power

    if gap(hi) < 0:
        return None
    return direction * float(brentq(gap, 1e-12, hi, xtol=1e-12))


def n_control_mean(sd: float, d: float, r: float, alpha: float, power: float, sides: int) -> float:
    za, zb = z_crit(alpha, sides), float(norm.ppf(power))
    return (za + zb) ** 2 * sd**2 * (1 + 1 / r) / d**2


def power_mean(sd: float, d: float, n_c: float, r: float, alpha: float, sides: int) -> float:
    se = sd * math.sqrt((1 + 1 / r) / n_c)
    return float(norm.cdf(abs(d) / se - z_crit(alpha, sides)))


def mde_mean(sd: float, n_c: float, r: float, alpha: float, power: float, sides: int) -> float:
    return (z_crit(alpha, sides) + float(norm.ppf(power))) * sd * math.sqrt((1 + 1 / r) / n_c)


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--metric", choices=["proportion", "mean"], required=True)
    p.add_argument(
        "--baseline",
        type=float,
        required=True,
        help="control rate (0-1) or control mean",
    )
    p.add_argument(
        "--sd",
        type=float,
        help="standard deviation per randomization unit (mean metric)",
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--mde-abs",
        type=float,
        help="absolute effect, signed (0.02 = +2 points on a rate)",
    )
    g.add_argument(
        "--mde-rel",
        type=float,
        help="relative effect, signed (0.05 = +5%% of baseline)",
    )
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--power", type=float, default=0.8)
    p.add_argument("--sides", type=int, choices=[1, 2], default=2)
    p.add_argument(
        "--comparisons",
        type=int,
        default=1,
        help="Bonferroni: test at alpha / comparisons",
    )
    p.add_argument(
        "--ratio",
        type=float,
        default=1.0,
        help="n_treatment / n_control for each treatment arm",
    )
    p.add_argument(
        "--treatment-arms",
        type=int,
        default=1,
        help="number of treatment arms (affects totals and duration only)",
    )
    p.add_argument(
        "--design-effect",
        type=float,
        help="variance inflation from cluster randomization",
    )
    p.add_argument("--icc", type=float, help="intracluster correlation of the metric")
    p.add_argument("--cluster-size", type=float, help="mean analysis units per cluster")
    p.add_argument(
        "--cluster-size-cv",
        type=float,
        default=0.0,
        help="coefficient of variation of cluster size",
    )
    p.add_argument(
        "--cuped-rho",
        type=float,
        help="correlation of the pre-period covariate with the metric; variance x (1 - rho^2)",
    )
    p.add_argument("--n-control", type=float, help="control units available (inverse mode)")
    p.add_argument("--days", type=int, help="fixed duration in days (inverse mode)")
    p.add_argument(
        "--daily-traffic",
        type=float,
        help="new eligible randomization units entering per day, all arms",
    )
    p.add_argument(
        "--traffic-share",
        type=float,
        default=1.0,
        help="share of eligible traffic in the experiment",
    )
    p.add_argument("--json", help="write the result as JSON to this path")
    return p.parse_args(argv)


def validate(a: argparse.Namespace) -> None:
    if not 0 < a.alpha < 1:
        fail("--alpha must be between 0 and 1")
    if not 0.5 <= a.power < 1:
        fail("--power must be in [0.5, 1)")
    if a.comparisons < 1:
        fail("--comparisons must be >= 1")
    if a.ratio <= 0:
        fail("--ratio must be positive")
    if a.treatment_arms < 1:
        fail("--treatment-arms must be >= 1")
    if not 0 < a.traffic_share <= 1:
        fail("--traffic-share must be in (0, 1]")
    if a.cluster_size_cv < 0:
        fail("--cluster-size-cv must be >= 0")
    if a.metric == "proportion":
        if not 0 < a.baseline < 1:
            fail("--baseline for a proportion must be strictly between 0 and 1 (0.10, not 10)")
        if a.sd is not None:
            fail("--sd applies to --metric mean only")
    else:
        if a.sd is None or a.sd <= 0:
            fail("--metric mean needs --sd > 0, measured per randomization unit")
        if a.mde_rel is not None and a.baseline == 0:
            fail("a relative MDE needs a non-zero baseline mean; use --mde-abs")
    if a.days is not None and a.days < 1:
        fail("--days must be >= 1")
    if a.days is not None and a.daily_traffic is None:
        fail("--days needs --daily-traffic")
    if a.daily_traffic is not None and a.daily_traffic <= 0:
        fail("--daily-traffic must be positive")
    if a.n_control is not None and a.days is not None:
        fail("give --n-control or --days, not both")
    if a.n_control is not None and a.n_control <= 1:
        fail("--n-control must be > 1")
    has_mde = a.mde_abs is not None or a.mde_rel is not None
    if not has_mde and a.n_control is None and a.days is None:
        fail("give an MDE (--mde-abs or --mde-rel), an n (--n-control or --days), or both")
    if has_mde and (a.mde_abs == 0 or a.mde_rel == 0):
        fail("the MDE must be non-zero")


def run(a: argparse.Namespace) -> dict:
    validate(a)
    deff, cuped, k = variance_multiplier(a)
    alpha = a.alpha / a.comparisons
    r, arms = a.ratio, a.treatment_arms
    per_day = a.daily_traffic * a.traffic_share if a.daily_traffic else None
    is_prop = a.metric == "proportion"

    d = None
    if a.mde_abs is not None:
        d = a.mde_abs
    elif a.mde_rel is not None:
        d = a.mde_rel * a.baseline
    if d is not None and is_prop and not 0 < a.baseline + d < 1:
        fail(f"baseline + MDE = {a.baseline + d:g} is outside (0, 1)")

    n_given = a.n_control
    if a.days is not None:
        n_given = per_day * a.days / (1 + arms * r)

    out: dict = {
        "metric": a.metric,
        "method": (
            "two-proportion z-test, pooled variance under the null, normal approximation"
            if is_prop
            else "two-sample z-test, equal standard deviations, normal approximation"
        ),
        "baseline": a.baseline,
        "sd": a.sd,
        "alpha": a.alpha,
        "alpha_per_comparison": alpha,
        "comparisons": a.comparisons,
        "sides": a.sides,
        "power_target": a.power,
        "ratio_treatment_to_control": r,
        "treatment_arms": arms,
        "control_share": 1 / (1 + arms * r),
        "design_effect": deff,
        "cuped_variance_factor": cuped,
        "variance_multiplier": k,
        "notes": [],
    }

    if d is not None and n_given is None:
        out["mode"] = "sample_size"
        raw = (
            n_control_proportion(a.baseline, d, r, alpha, a.power, a.sides)
            if is_prop
            else n_control_mean(a.sd, d, r, alpha, a.power, a.sides)
        )
        n_c = math.ceil(raw * k)
        n_t = math.ceil(raw * k * r)
        out.update(
            mde_abs=d,
            mde_rel=d / a.baseline if a.baseline else None,
            n_control_unadjusted=raw,
            n_control=n_c,
            n_per_treatment_arm=n_t,
            n_total=n_c + arms * n_t,
        )
        if a.cluster_size:
            out["clusters_control"] = math.ceil(n_c / a.cluster_size)
            out["clusters_per_treatment_arm"] = math.ceil(n_t / a.cluster_size)
        if is_prop:
            events = min(
                n_c * a.baseline,
                n_t * (a.baseline + d),
                n_c * (1 - a.baseline),
                n_t * (1 - a.baseline - d),
            )
            if events < 10:
                out["notes"].append(
                    f"about {events:.1f} expected events in the smallest cell: the normal "
                    "approximation is poor, size this with an exact method or by simulation"
                )
        elif n_c < 30:
            out["notes"].append(
                "n under 30 per arm: the z approximation understates n, use a t-based calculation"
            )
        if per_day:
            days = math.ceil(out["n_total"] / per_day)
            weeks = max(1, math.ceil(days / 7))
            out.update(
                units_entering_per_day=per_day,
                days_to_reach_n=days,
                run_days=weeks * 7,
                run_weeks=weeks,
            )
            if weeks > 8:
                out["notes"].append(
                    "over 8 weeks: identity churn and seasonality erode a test this long, "
                    "reduce variance or change the design"
                )
    else:
        n_c = n_given
        n_eff = n_c / k
        out.update(
            n_control=n_c,
            n_per_treatment_arm=n_c * r,
            n_total=n_c * (1 + arms * r),
            n_control_effective=n_eff,
        )
        if a.days is not None:
            out.update(units_entering_per_day=per_day, run_days=a.days)
            if a.days % 7:
                out["notes"].append(
                    f"{a.days} days is not a whole number of weeks: weekdays are unevenly represented"
                )
        if d is not None:
            out["mode"] = "power"
            pw = (
                power_proportion(a.baseline, d, n_eff, r, alpha, a.sides)
                if is_prop
                else power_mean(a.sd, d, n_eff, r, alpha, a.sides)
            )
            out.update(mde_abs=d, mde_rel=d / a.baseline if a.baseline else None, power=pw)
        else:
            out["mode"] = "detectable_effect"
            if is_prop:
                up = mde_proportion(a.baseline, n_eff, r, alpha, a.power, a.sides, +1)
                down = mde_proportion(a.baseline, n_eff, r, alpha, a.power, a.sides, -1)
            else:
                up = mde_mean(a.sd, n_eff, r, alpha, a.power, a.sides)
                down = -up
            out.update(
                mde_abs_increase=up,
                mde_abs_decrease=down,
                mde_rel_increase=up / a.baseline if up and a.baseline else None,
                mde_rel_decrease=down / a.baseline if down and a.baseline else None,
            )
    return out


def fmt_effect(abs_: float | None, rel: float | None, is_prop: bool) -> str:
    if abs_ is None:
        return "not detectable at this n"
    a = f"{abs_ * 100:+.3f} points" if is_prop else f"{abs_:+.4g}"
    return f"{a} absolute" + (f" ({rel:+.2%} relative)" if rel is not None else "")


def render(o: dict) -> str:
    is_prop = o["metric"] == "proportion"
    base = f"{o['baseline']:.4%}" if is_prop else f"mean {o['baseline']:g}, sd {o['sd']:g}"
    alpha = f"alpha {o['alpha']:g} {o['sides']}-sided"
    if o["comparisons"] > 1:
        alpha += f" / {o['comparisons']} comparisons (Bonferroni) = {o['alpha_per_comparison']:.4g}"
    lines = [
        f"Method: {o['method']}",
        f"Baseline: {base}",
        (
            f"{alpha}; power {o['power_target']:.0%}; n_treatment/n_control = "
            f"{o['ratio_treatment_to_control']:g}; treatment arms = {o['treatment_arms']} "
            f"(control share {o['control_share']:.1%})"
        ),
    ]
    if o["variance_multiplier"] != 1:
        lines.append(
            f"Variance multiplier {o['variance_multiplier']:.4g} = design effect "
            f"{o['design_effect']:.4g} x CUPED factor {o['cuped_variance_factor']:.4g}"
        )
    lines.append("")
    if o["mode"] == "sample_size":
        lines += [
            f"MDE: {fmt_effect(o['mde_abs'], o['mde_rel'], is_prop)}",
            f"n control:            {o['n_control']:,}",
            f"n per treatment arm:  {o['n_per_treatment_arm']:,}",
            f"n total:              {o['n_total']:,}",
        ]
        if "clusters_control" in o:
            lines.append(
                f"clusters:             {o['clusters_control']:,} control, "
                f"{o['clusters_per_treatment_arm']:,} per treatment arm"
            )
        if "run_days" in o:
            lines.append(
                f"duration:             {o['days_to_reach_n']} days to reach n at "
                f"{o['units_entering_per_day']:,.0f} new units/day -> run {o['run_days']} days "
                f"({o['run_weeks']} whole week{'s' if o['run_weeks'] != 1 else ''})"
            )
    else:
        lines += [
            f"n control:            {o['n_control']:,.0f}"
            + (f" over {o['run_days']} days" if "run_days" in o else ""),
            f"n per treatment arm:  {o['n_per_treatment_arm']:,.0f}",
        ]
        if o["variance_multiplier"] != 1:
            lines.append(f"effective n control:  {o['n_control_effective']:,.0f}")
        if o["mode"] == "power":
            lines.append(
                f"power to detect {fmt_effect(o['mde_abs'], o['mde_rel'], is_prop)}: {o['power']:.1%}"
            )
        else:
            lines += [
                f"detectable increase at {o['power_target']:.0%} power: "
                + fmt_effect(o["mde_abs_increase"], o["mde_rel_increase"], is_prop),
                f"detectable decrease at {o['power_target']:.0%} power: "
                + fmt_effect(o["mde_abs_decrease"], o["mde_rel_decrease"], is_prop),
            ]
    for n in o["notes"]:
        lines.append(f"note: {n}")
    return "\n".join(lines)


def main() -> None:
    a = parse()
    o = run(a)
    print(render(o))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(o, f, indent=2)


if __name__ == "__main__":
    main()
