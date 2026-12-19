#!/usr/bin/env python3
"""
chart.py: a starting point for one chart that says one thing. Copy it next to the analysis, edit the
CHART block, and keep it: the figure is regenerated from the data by running this file.

    uv run chart.py --data data/conversion_weekly.csv --out figures/conversion

Writes <out>-light.png, <out>-dark.png and <out>.svg. Reads a tidy CSV: one row per x value and series.

It draws the most common case, change over time with one series that carries the claim: that series in
colour, the others grey, every line named at its end, the event annotated, the takeaway as the title.
For another form (see ../references/chart-choice.md) keep style(), label_ends() and save(), and replace
the drawing in draw().

Known answer for label_ends(): ends at y = 10.0, 10.2 and 30.0 on a 0 to 40 axis with a 2.0 gap come
back as 10.0, 12.0 and 30.0. The two that collide are pushed apart; the third stays where it is.
"""
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8"]
# ///

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

# ---------- CHART: edit this block ----------
X, Y, SERIES = "week", "conversion", "platform"  # columns of the CSV; SERIES may be None
HIGHLIGHT = "app"  # the series the title is about; the others are drawn grey
# The takeaway, as a sentence the picture proves.
TITLE = "App conversion rose after the checkout redesign while web stayed flat"
SUBTITLE = "Paid orders / checkout sessions, weekly, 2026-09-07 to 2026-12-13 (UTC). Source: queries/conversion_weekly.sql"
EVENTS = {"2026-11-23": "Redesign shipped"}  # x value: label. The event that explains the move
Y_FORMAT = "{:.1%}"  # how a y value is written on the axis and at the line ends
Y_FROM_ZERO = False  # True for totals and anything read as a length; a rate may use a narrower axis
LOW, HIGH = None, None  # columns holding an interval around Y, drawn as a band when both are set
# ---------- end of CHART ----------

# Okabe-Ito: distinguishable with the common forms of colour blindness.
ACCENT = {"light": "#0072B2", "dark": "#56B4E9"}
THEME = {
    "light": {
        "bg": "#ffffff",
        "ink": "#1d1c1a",
        "muted": "#6a665e",
        "rule": "#dcd8cf",
        "grey": "#a8a399",
    },
    "dark": {
        "bg": "#151514",
        "ink": "#ebe8e1",
        "muted": "#a09b90",
        "rule": "#34322e",
        "grey": "#6f6b63",
    },
}


def style(theme: str) -> dict:
    t = THEME[theme]
    plt.rcParams.update(
        {
            "figure.facecolor": t["bg"],
            "axes.facecolor": t["bg"],
            "savefig.facecolor": t["bg"],
            "text.color": t["ink"],
            "axes.labelcolor": t["muted"],
            "xtick.color": t["muted"],
            "ytick.color": t["muted"],
            "axes.edgecolor": t["rule"],
            "grid.color": t["rule"],
            "font.family": "sans-serif",
            "font.size": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "svg.fonttype": "none",
        }
    )
    return t


def label_ends(
    ends: list[tuple[float, str, str]], lo: float, hi: float, gap: float
) -> list[tuple[float, str, str]]:
    """Move end-of-line labels apart so none overlap. ends: (y, text, colour). Returns them with adjusted y."""
    out, last = [], lo - gap
    for y, text, colour in sorted(ends):
        y = max(y, last + gap)
        out.append((y, text, colour))
        last = y
    over = out[-1][0] - hi if out else 0
    return [(y - over, s, c) for y, s, c in out] if over > 0 else out


def read(path: Path) -> dict[str, list[dict]]:
    if not path.is_file():
        sys.exit(f"Data file not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    wanted = [c for c in (X, Y, SERIES, LOW, HIGH) if c]
    missing = [c for c in wanted if not rows or c not in rows[0]]
    if missing:
        sys.exit(
            f"{path.name} has no column {', '.join(missing)}. Columns there: {', '.join(rows[0]) if rows else 'none'}."
        )
    series: dict[str, list[dict]] = defaultdict(list)
    for n, r in enumerate(rows, start=2):
        try:
            point = {"x": date.fromisoformat(r[X][:10]), "y": float(r[Y])}
            if LOW and HIGH:
                point |= {"lo": float(r[LOW]), "hi": float(r[HIGH])}
        except ValueError:
            sys.exit(
                f"{path.name} row {n}: {X} has to be an ISO date and {Y} a number. Got {r[X]!r}, {r[Y]!r}."
            )
        series[r[SERIES] if SERIES else Y].append(point)
    for pts in series.values():
        pts.sort(key=lambda p: p["x"])
    if SERIES and HIGHLIGHT not in series:
        sys.exit(f"HIGHLIGHT is {HIGHLIGHT!r} but {SERIES} holds {', '.join(sorted(series))}.")
    return series


def draw(series: dict[str, list[dict]], theme: str):
    t = style(theme)
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
    ends = []
    for name, pts in series.items():
        main = not SERIES or name == HIGHLIGHT
        colour = ACCENT[theme] if main else t["grey"]
        xs, ys = [p["x"] for p in pts], [p["y"] for p in pts]
        if main and LOW and HIGH:
            ax.fill_between(
                xs,
                [p["lo"] for p in pts],
                [p["hi"] for p in pts],
                color=colour,
                alpha=0.18,
                linewidth=0,
            )
        ax.plot(
            xs,
            ys,
            color=colour,
            linewidth=2.6 if main else 1.4,
            zorder=3 if main else 2,
            solid_capstyle="round",
        )
        ax.scatter(xs[-1:], ys[-1:], color=colour, s=22, zorder=4)
        ends.append(
            (
                ys[-1],
                f"{name}  {Y_FORMAT.format(ys[-1])}" if SERIES else Y_FORMAT.format(ys[-1]),
                colour,
            )
        )
    if Y_FROM_ZERO:
        ax.set_ylim(bottom=0)
    lo, hi = ax.get_ylim()
    last_x = max(p["x"] for pts in series.values() for p in pts)
    for y, text, colour in label_ends(ends, lo, hi, gap=(hi - lo) * 0.06):
        ax.annotate(
            text,
            (last_x, y),
            xytext=(8, 0),
            textcoords="offset points",
            va="center",
            color=colour,
            fontweight="bold",
            annotation_clip=False,
        )
    first_x = min(p["x"] for pts in series.values() for p in pts)
    for when, text in EVENTS.items():
        at = date.fromisoformat(when)
        late = (at - first_x) > (last_x - first_x) / 2  # label on the side with room
        ax.axvline(at, color=t["muted"], linewidth=1, linestyle=(0, (4, 3)), zorder=1)
        ax.annotate(
            text,
            (at, hi),
            xytext=(-5 if late else 5, -4),
            textcoords="offset points",
            va="top",
            ha="right" if late else "left",
            color=t["ink"],
            fontsize=10,
        )
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: Y_FORMAT.format(v)))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=6))
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
    ax.tick_params(length=0)
    fig.subplots_adjust(left=0.09, right=0.84, top=0.80, bottom=0.10)
    fig.text(0.02, 0.955, TITLE, fontsize=14, fontweight="bold", va="top")
    fig.text(0.02, 0.875, SUBTITLE, fontsize=9, color=t["muted"], va="top", wrap=True)
    return fig


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Draw the chart described in the CHART block from a tidy CSV."
    )
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="output path without extension")
    a = ap.parse_args()
    series = read(a.data)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        fig = draw(series, theme)
        fig.savefig(f"{a.out}-{theme}.png")
        if theme == "light":
            fig.savefig(f"{a.out}.svg")
        plt.close(fig)
    n = sum(len(p) for p in series.values())
    print(
        f"Wrote {a.out}-light.png, {a.out}-dark.png and {a.out}.svg from {n} rows in {len(series)} series of {a.data}."
    )
    print(
        "Look at both PNGs before sharing: read the title, then check the picture says the same thing."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
