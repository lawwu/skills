#!/usr/bin/env python3
"""
build_dashboard.py: fill the dashboard template from a spec and the data file a saved query produced.

The spec names fields; it holds no metric values. Every number on the page is computed here from the
data file and recomputed in the browser from the same embedded rows, so no number is typed.

Usage:
    uv run "${CLAUDE_SKILL_DIR}/scripts/build_dashboard.py" --spec spec.json --out dashboard.html
                                                     [--template T.html] [--json report.json]
    uv run "${CLAUDE_SKILL_DIR}/scripts/build_dashboard.py" --check dashboard.html [--data FILE] [--json report.json]

--spec      the dashboard spec (see ../references/spec.md); paths inside it are relative to the spec
--out       the page to write
--template  a copy of ../assets/dashboard.html with edited colour tokens (default: the bundled one)
--check     re-read a built page: recompute its numbers from the rows it embeds, compare them with the
            numbers it shows, confirm it loads nothing from outside, and with --data confirm the data
            file is the one the page was built from
--json      also write the report as JSON

Exit code 0 on success, 1 when the build or the check fails, 2 on a usage error.

Known answer (kept as the test case for the arithmetic):
    date,region,sessions,orders
    2026-01-01,north,100,10
    2026-01-01,south,300,6
    2026-01-02,north,100,12
    2026-01-02,south,300,12
  conversion = orders / sessions, window 1 day, no filter:
    latest  = (12 + 12) / (100 + 300) = 0.0600   (the mean of the row ratios, 0.08, is the wrong answer)
    prior   = (10 + 6) / 400          = 0.0400   so the change is +2.0 pp
    orders  = 24, prior 16, change +50.0%
"""
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

TOKENS = (
    "title",
    "kicker",
    "purpose",
    "filters",
    "headline",
    "lead_chart",
    "drivers",
    "charts",
    "table",
    "footer",
    "payload",
)
FORMAT_RE = re.compile(r"^(,?)(?:\.(\d+))?([fd%])$")
PAYLOAD_RE = re.compile(r'<script type="application/json" id="dashboard-data">(.*?)</script>', re.S)
TILE_RE = re.compile(r'data-measure="([^"]+)".*?<p class="t-value" data-v>(.*?)</p>', re.S)
MAX_DRIVERS, MAX_CHARTS, MAX_FILTERS, MAX_ROWS, WARN_ROWS = 6, 4, 4, 50_000, 10_000
# Anything that would make the page fetch a file. A page that opens from disk and from a review surface has none.
LOADS = (
    (r"<(?:link|iframe|img|object|embed|video|audio|base)\b", "an element that loads a file"),
    (r"<script\b[^>]*\bsrc\s*=", "a script loaded from a file"),
    (r"@import\b", "a CSS import"),
    (r"url\(\s*[\"']?(?!#|data:)", "a CSS url()"),
    (
        r"(?:src|href|action|poster|srcset)\s*=\s*[\"']?\s*(?:https?:)?//",
        "an attribute pointing at another host",
    ),
    (
        r"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts)\s*\(",
        "a network call",
    ),
)


class Fail(Exception):
    """A problem the person building the dashboard has to fix."""


def need(obj: dict, key: str, where: str):
    if key not in obj or obj[key] in (None, "", []):
        raise Fail(f"{where} needs `{key}`.")
    return obj[key]


# ---------- arithmetic (mirrored by the script in the template) ----------


def value(m: dict, rows: list[dict]) -> float | None:
    """Sum for a total; sum of numerators over sum of denominators for a ratio. None when nothing to count."""
    if not rows:
        return None
    if m["agg"] == "ratio":
        den = sum(r[m["den"]] for r in rows)
        return None if den == 0 else sum(r[m["num"]] for r in rows) / den
    return sum(r[m["field"]] for r in rows)


def window(dates: list[str], size: int, k: int) -> list[str] | None:
    """The k-th window back from the latest date (k = 0 is the latest). None when the data does not reach."""
    w = size or len(dates)
    end = len(dates) - k * w
    return None if end - w < 0 else dates[end - w : end]


def change(m: dict, cur: float | None, prev: float | None) -> tuple[float, str] | None:
    """Percentage points for a rate, percent of the prior value for everything else."""
    if cur is None or prev is None:
        return None
    if m["agg"] == "ratio" and m["format"].endswith("%"):
        return (cur - prev) * 100, " pp"
    if prev == 0:
        return None
    return (cur / prev - 1) * 100, "%"


def num(x: float, spec: str) -> tuple[str, bool]:
    kind = spec[-1]
    body = format(abs(x), spec if kind != "d" else spec[:-1] + ".0f")
    return body, float(body.replace(",", "").rstrip("%")) == 0


def fmt(v: float | None, m: dict) -> str:
    if v is None:
        return "n/a"
    body, zero = num(v, m["format"])
    return ("-" if v < 0 and not zero else "") + m.get("prefix", "") + body + m.get("suffix", "")


def signed(d: float, unit: str) -> str:
    body, zero = num(d, ".1f")
    return ("" if zero else "+" if d > 0 else "-") + body + unit


def stamp(text: str) -> str:
    """An ISO timestamp as a person reads it: 2026-12-18 06:00 UTC."""
    if len(text) <= 10:
        return text
    at = datetime.fromisoformat(text.replace("Z", "+00:00"))
    zone = "" if at.tzinfo is None else " UTC" if not at.utcoffset() else at.strftime(" %z")
    return at.strftime("%Y-%m-%d %H:%M") + zone


def count(v: float) -> str:
    return format(v, ",.0f") if float(v).is_integer() else format(v, ",.2f")


# ---------- reading the spec and the data ----------


def read_rows(path: Path) -> list[dict]:
    if not path.is_file():
        raise Fail(f"Data file not found: {path}. Run the saved query and write its result there.")
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("rows") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise Fail(
                f"{path.name} must hold a list of row objects, or an object with a `rows` list."
            )
        return rows
    raise Fail(f"{path.name}: export the query result as .csv or .json.")


def check_measures(spec: dict) -> dict:
    measures = need(spec, "measures", "The spec")
    for mid, m in measures.items():
        where = f"Measure `{mid}`"
        need(m, "label", where)
        need(m, "definition", where)
        if m.get("agg") not in ("sum", "ratio"):
            raise Fail(
                f"{where}: `agg` is `sum` or `ratio`. A distinct count or a median does not add up across "
                "filters; compute it in the warehouse per filter value, or leave it off the dashboard."
            )
        for key in ("num", "den") if m["agg"] == "ratio" else ("field",):
            need(m, key, where)
        if not FORMAT_RE.match(str(need(m, "format", where))) or (
            m["format"][-1] != "d" and "." not in m["format"]
        ):
            raise Fail(
                f"{where}: `format` is one of `,d`, `,.0f`, `.2f`, `.1%` (optional comma, a precision, then f, d or %)."
            )
        if m.get("good") not in (None, "up", "down"):
            raise Fail(
                f"{where}: `good` is `up` or `down`, or is left out when neither direction is better."
            )
        if "target" in m:
            t = m["target"]
            if (
                not isinstance(t, dict)
                or not isinstance(t.get("value"), (int, float))
                or not t.get("source")
            ):
                raise Fail(
                    f"{where}: a target is a typed number, so it needs `value` and `source` (who set it, and where)."
                )
    return measures


def load(spec_path: Path) -> dict:
    """Read and validate the spec and its data. Returns everything the page is built from."""
    if not spec_path.is_file():
        raise Fail(f"Spec not found: {spec_path}")
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise Fail(f"{spec_path.name} is not valid JSON: {e}") from e
    base = spec_path.parent
    for key in ("title", "purpose", "owner", "refresh"):
        need(spec, key, "The spec")
    ds = need(spec, "dataset", "The spec")
    for key in ("file", "date", "grain", "as_of", "complete_through", "timezone"):
        need(ds, key, "`dataset`")
    if not ds.get("query") and not ds.get("origin"):
        raise Fail(
            "`dataset` needs `query` (the saved query that produced the file) or `origin` (one sentence on where the file came from)."
        )
    if ds.get("query") and not (base / ds["query"]).is_file():
        raise Fail(
            f"`dataset.query` points at {ds['query']}, which does not exist. Save the query before building the page."
        )
    measures = check_measures(spec)
    dims = list(ds.get("dimensions", []))

    headline = need(spec, "headline", "The spec")
    drivers, charts, filters = (
        spec.get("drivers", []),
        spec.get("charts", []),
        spec.get("filters", []),
    )
    if not isinstance(headline, str):
        raise Fail("`headline` is the id of one measure. A dashboard with two headlines has none.")
    if len(drivers) > MAX_DRIVERS:
        raise Fail(
            f"{len(drivers)} driver tiles. Keep at most {MAX_DRIVERS} and move the rest to the detail table, or split the dashboard by audience."
        )
    if len(charts) > MAX_CHARTS:
        raise Fail(
            f"{len(charts)} charts. Keep at most {MAX_CHARTS}; a chart nobody decides from goes to the detail table."
        )
    if len(filters) > MAX_FILTERS:
        raise Fail(
            f"{len(filters)} filters. Keep at most {MAX_FILTERS}; more usually means two audiences and two dashboards."
        )
    table = spec.get("table")
    used = [
        headline,
        *drivers,
        *(c.get("measure") for c in charts),
        *(table or {}).get("measures", []),
    ]
    for mid in used:
        if mid not in measures:
            raise Fail(f"`{mid}` is shown on the page but is not defined under `measures`.")
    for i, c in enumerate(charts):
        where = f"Chart {i + 1}"
        need(c, "title", where)
        if c.get("type") not in ("line", "bars"):
            raise Fail(f"{where}: `type` is `line` (over time) or `bars` (ranked by a dimension).")
        if c["type"] == "bars":
            need(c, "by", where)
        c.setdefault("id", f"c{i + 1}")
    for f in filters:
        need(f, "field", "A filter")
        f.setdefault("label", f["field"])
    wanted_dims = [f["field"] for f in filters] + [
        c[k] for c in charts for k in ("split", "by") if c.get(k)
    ]
    if table:
        wanted_dims.append(need(table, "by", "`table`"))
        need(table, "measures", "`table`")
    for d in wanted_dims:
        if d not in dims:
            raise Fail(
                f"`{d}` is used as a filter or a breakdown but is not listed in `dataset.dimensions`."
            )

    # Data: every field a tile or chart needs has to be there, as a number, once per date and dimension value.
    data_path = base / ds["file"]
    raw = read_rows(data_path)
    if not raw:
        raise Fail(f"{ds['file']} has no rows.")
    have = set(raw[0])
    fields = sorted({m[k] for m in measures.values() for k in ("field", "num", "den") if k in m})
    for mid, m in measures.items():
        for k in ("field", "num", "den"):
            if k in m and m[k] not in have:
                raise Fail(
                    f"Measure `{mid}` reads the field `{m[k]}`, which is not in {ds['file']}. Columns there: {', '.join(sorted(have))}."
                )
    for col in (ds["date"], *dims):
        if col not in have:
            raise Fail(
                f"`{col}` is not a column of {ds['file']}. Columns there: {', '.join(sorted(have))}."
            )
    rows = []
    for n, r in enumerate(raw, start=2):
        try:
            row = {ds["date"]: date.fromisoformat(str(r[ds["date"]])[:10]).isoformat()}
        except ValueError:
            raise Fail(
                f"{ds['file']} row {n}: `{r[ds['date']]}` is not an ISO date (YYYY-MM-DD)."
            ) from None
        for d in dims:
            row[d] = "" if r[d] is None else str(r[d])
        for f in fields:
            try:
                row[f] = float(r[f])
            except (TypeError, ValueError):
                raise Fail(
                    f"{ds['file']} row {n}: `{f}` is `{r[f]}`, not a number. Fix the query (a NULL is usually a join that found nothing)."
                ) from None
            if row[f] != row[f] or row[f] in (float("inf"), float("-inf")):
                raise Fail(f"{ds['file']} row {n}: `{f}` is not a finite number.")
            if row[f].is_integer():
                row[f] = int(row[f])
        rows.append(row)

    seen: dict[tuple, int] = {}
    for n, r in enumerate(rows, start=2):
        key = (r[ds["date"]], *(r[d] for d in dims))
        if key in seen:
            raise Fail(
                f"{ds['file']} rows {seen[key]} and {n} share {ds['date']} and {', '.join(dims) or 'no dimensions'}. "
                "The query fanned out, or a dimension is missing from `dataset.dimensions`. Totals would double count."
            )
        seen[key] = n

    try:
        through = date.fromisoformat(ds["complete_through"]).isoformat()
        as_of = datetime.fromisoformat(str(ds["as_of"]).replace("Z", "+00:00"))
    except ValueError as e:
        raise Fail(
            f"`dataset.complete_through` is a date and `dataset.as_of` a timestamp, both ISO 8601: {e}"
        ) from None
    if as_of.date().isoformat() < through:
        raise Fail(
            f"`as_of` ({ds['as_of']}) is earlier than `complete_through` ({through}). Data cannot be complete past when it was read."
        )
    dropped = sum(r[ds["date"]] > through for r in rows)
    rows = sorted((r for r in rows if r[ds["date"]] <= through), key=lambda r: r[ds["date"]])
    if not rows:
        raise Fail(f"No rows on or before `complete_through` ({through}).")
    if len(rows) > MAX_ROWS:
        raise Fail(
            f"{len(rows):,} rows. Aggregate in the warehouse to the grain the dashboard shows (under {MAX_ROWS:,} rows)."
        )

    dates = sorted({r[ds["date"]] for r in rows})
    warnings = []
    if ds["grain"] == "day":
        all_days = {
            (date.fromisoformat(dates[0]) + timedelta(days=i)).isoformat()
            for i in range((date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days + 1)
        }
        gaps = sorted(all_days - set(dates))
        if gaps:
            warnings.append(
                f"{len(gaps)} day(s) have no rows (first: {gaps[0]}). A window of N days then covers more than N calendar days."
            )
    if len(rows) > WARN_ROWS:
        warnings.append(
            f"{len(rows):,} rows are embedded. The page will be slow on a phone; aggregate further if you can."
        )
    if dropped:
        warnings.append(f"{dropped} row(s) after {through} were left out as incomplete.")

    windows = [int(w) for w in spec.get("windows", [])]
    default = int(spec.get("default_window", windows[0] if windows else 0))
    if default and default not in windows:
        raise Fail(f"`default_window` ({default}) is not one of `windows` {windows}.")
    if default > len(dates):
        raise Fail(f"`default_window` is {default} {ds['grain']}s but the data has {len(dates)}.")
    return {
        "spec": spec,
        "ds": ds,
        "measures": measures,
        "dims": dims,
        "fields": fields,
        "rows": rows,
        "dates": dates,
        "windows": windows,
        "default": default,
        "tiles": list(dict.fromkeys([headline, *drivers])),
        "warnings": warnings,
        "dropped": dropped,
        "data_path": data_path,
        "sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
    }


# ---------- rendering ----------


def tile_html(
    mid: str, d: dict, cur: list[str], prev: list[str] | None, headline: bool
) -> tuple[str, dict]:
    m, ds = d["measures"][mid], d["ds"]
    by_date = d["by_date"]
    cur_rows = [r for day in cur for r in by_date[day]]
    v = value(m, cur_rows)
    pv = value(m, [r for day in prev for r in by_date[day]]) if prev else None
    ch = change(m, v, pv)
    grain = f"{len(cur)} {ds['grain']}{'' if len(cur) == 1 else 's'}"
    if not prev:
        delta = "No earlier period of this length in the data"
    elif ch is None:
        delta = "No comparison: one period has no rows"
    else:
        text = signed(*ch)
        arrow = {"+": "\u25b2 ", "-": "\u25bc "}.get(text[0], "")
        delta = f"{arrow}{text} vs prior {grain}"
    counts = ""
    if m["agg"] == "ratio":
        a, b = sum(r[m["num"]] for r in cur_rows), sum(r[m["den"]] for r in cur_rows)
        small = a < 30
        counts = (
            f'<p class="t-counts{" small" if small else ""}" data-c>{count(a)} {escape(m["num"])} / {count(b)} {escape(m["den"])}'
            f"{', small sample' if small else ''}</p>"
        )
    html = (
        f'<article class="tile{" headline" if headline else ""}" data-measure="{escape(mid)}">'
        f"<h3>{escape(m['label'])}</h3>"
        f'<p class="t-value" data-v>{escape(fmt(v, m))}</p>'
        f'<p class="t-delta" data-d>{escape(delta)}</p>{counts}'
        f'<p class="t-meta"><span data-p>{cur[0]} to {cur[-1]}</span> · as of {escape(stamp(str(ds["as_of"])))}</p>'
        f"<details><summary>Definition</summary><p>{escape(m['definition'])}</p></details>"
        "</article>"
    )
    return html, {"value": v, "prior": pv, "text": fmt(v, m)}


def chart_html(c: dict, m: dict) -> str:
    return (
        f'<figure id="chart-{escape(c["id"])}"><h3>{escape(c["title"])}</h3><p class="f-sub"></p>'
        f'<div class="plot"><noscript><p class="empty">This chart of {escape(m["label"])} is drawn by the page\'s own script.</p></noscript></div></figure>'
    )


def formula(m: dict) -> str:
    if m["agg"] == "ratio":
        return f"<code>{escape(m['num'])}</code> summed, divided by <code>{escape(m['den'])}</code> summed"
    return f"sum of <code>{escape(m['field'])}</code>"


def build(d: dict, template: str) -> tuple[str, dict]:
    spec, ds, measures, dims = d["spec"], d["ds"], d["measures"], d["dims"]
    for t in TOKENS:
        if "{{" + t + "}}" not in template:
            raise Fail(
                f"The template has no {{{{{t}}}}} slot. Start again from the bundled assets/dashboard.html."
            )
    d["by_date"] = {day: [] for day in d["dates"]}
    for r in d["rows"]:
        d["by_date"][r[ds["date"]]].append(r)
    cur = window(d["dates"], d["default"], 0) or d["dates"]
    prev = window(d["dates"], d["default"], 1) if d["default"] else None

    tiles, expected = {}, {}
    for i, mid in enumerate(d["tiles"]):
        tiles[mid], expected[mid] = tile_html(mid, d, cur, prev, headline=i == 0)
    charts = spec.get("charts", [])
    lead = chart_html(charts[0], measures[charts[0]["measure"]]) if charts else ""
    rest = "".join(chart_html(c, measures[c["measure"]]) for c in charts[1:])
    drivers = "".join(tiles[mid] for mid in d["tiles"][1:])

    values = {dim: sorted({r[dim] for r in d["rows"]}) for dim in dims}
    controls = "".join(
        f'<label>{escape(f["label"])}<select data-filter="{escape(f["field"])}"><option value="">All</option>'
        + "".join(f'<option value="{escape(v)}">{escape(v)}</option>' for v in values[f["field"]])
        + "</select></label>"
        for f in spec.get("filters", [])
    )
    if d["windows"]:
        controls += (
            '<div class="seg" role="group" aria-label="Period">'
            + "".join(
                f'<button type="button" data-window="{w}" aria-pressed="{str(w == d["default"]).lower()}">Last {w} {escape(ds["grain"])}s</button>'
                for w in d["windows"]
            )
            + "</div>"
        )
    if controls:
        controls += '<button type="button" id="reset">Reset</button>'

    table = spec.get("table")
    shown = list(
        dict.fromkeys(
            [*d["tiles"], *(c["measure"] for c in charts), *(table or {}).get("measures", [])]
        )
    )
    defs = "".join(
        f"<dt>{escape(measures[mid]['label'])}</dt><dd>{escape(measures[mid]['definition'])} Computed as {formula(measures[mid])}."
        + (
            f" Target {escape(fmt(measures[mid]['target']['value'], measures[mid]))}: {escape(measures[mid]['target']['source'])}."
            if "target" in measures[mid]
            else ""
        )
        + "</dd>"
        for mid in shown
    )
    src = f"<code>{escape(ds['query'])}</code>" if ds.get("query") else escape(ds["origin"])
    checks = [
        f"Rows are unique per {escape(ds['date'])}"
        + (f" and {escape(', '.join(dims))}" if dims else "")
        + ", so totals do not double count.",
        "Every number above is computed from the embedded rows; none was typed.",
        *(escape(w) for w in d["warnings"]),
    ]
    footer = (
        f"<h2>Definitions</h2><dl>{defs}</dl>"
        "<h2>Data</h2><dl>"
        f"<dt>As of</dt><dd>{escape(stamp(str(ds['as_of'])))}. Complete through {escape(ds['complete_through'])} ({escape(ds['timezone'])}); later rows are not shown.</dd>"
        f"<dt>Source</dt><dd>{src}, result saved as <code>{escape(ds['file'])}</code> ({len(d['rows']):,} rows, sha256 <code>{d['sha256'][:12]}</code>).</dd>"
        f"<dt>Grain</dt><dd>One row per {escape(ds['grain'])}"
        + (f" and {escape(', '.join(dims))}" if dims else "")
        + ".</dd>"
        f"<dt>Owner</dt><dd>{escape(spec['owner'])}. Refreshed {escape(spec['refresh'])}.</dd>"
        "</dl>"
        f"<h2>Checked at build</h2><ul>{''.join(f'<li>{c}</li>' for c in checks)}</ul>"
    )
    payload = {
        "date": ds["date"],
        "grain": ds["grain"],
        "dates": d["dates"],
        "cols": {col: [r[col] for r in d["rows"]] for col in (ds["date"], *dims, *d["fields"])},
        "values": values,
        "measures": {mid: measures[mid] for mid in shown},
        "filters": spec.get("filters", []),
        "charts": charts,
        "table": table,
        "window": d["default"],
        "expected": {mid: e["value"] for mid, e in expected.items()},
        "source": {
            "file": ds["file"],
            "sha256": d["sha256"],
            "rows": len(d["rows"]),
            "as_of": str(ds["as_of"]),
        },
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    slots = {
        "title": escape(spec["title"]),
        "kicker": f"{escape(spec['owner'])} · refreshed {escape(spec['refresh'])} · data as of {escape(stamp(str(ds['as_of'])))}",
        "purpose": escape(spec["purpose"]),
        "filters": controls,
        "headline": tiles[d["tiles"][0]],
        "lead_chart": lead,
        "drivers": f'<h2>Drivers</h2><section class="drivers" aria-label="Drivers">{drivers}</section>'
        if drivers
        else "",
        "charts": f'<h2>Breakdowns</h2><section class="charts">{rest}</section>' if rest else "",
        "table": f'<h2>Detail</h2><details><summary>By {escape(table["by"])}, for the period and filters above</summary><div class="scroll" id="detail"></div></details>'
        if table
        else "",
        "footer": footer,
        "payload": json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029"),
    }
    page = template
    for name, html in slots.items():
        page = page.replace("{{" + name + "}}", html)
    report = {
        "tiles": {mid: {**e, "label": measures[mid]["label"]} for mid, e in expected.items()},
        "period": [cur[0], cur[-1]],
        "rows": len(d["rows"]),
        "dates": len(d["dates"]),
        "sha256": d["sha256"],
        "warnings": d["warnings"],
        "bytes": len(page.encode()),
    }
    return page, report


def outside_loads(page: str) -> list[str]:
    visible = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    return [why for pattern, why in LOADS if re.search(pattern, visible, re.I)]


def check(page_path: Path, data: Path | None) -> tuple[list[str], dict]:
    """Recompute a built page's numbers from the rows it embeds and compare them with what it shows."""
    if not page_path.is_file():
        raise Fail(f"Page not found: {page_path}")
    page = page_path.read_text(encoding="utf-8")
    found = PAYLOAD_RE.search(page)
    if not found:
        raise Fail("No embedded data block. This page was not written by build_dashboard.py.")
    p = json.loads(found.group(1))
    cols, n = p["cols"], len(p["cols"][p["date"]])
    cur = set(window(p["dates"], p["window"], 0) or p["dates"])
    rows = [{c: cols[c][i] for c in cols} for i in range(n) if cols[p["date"]][i] in cur]
    shown = dict(TILE_RE.findall(page))
    errors, tiles = [f"The page has {why}." for why in outside_loads(page)], {}
    if re.search(r"\{\{[a-z_]+\}\}", page):
        errors.append("An unfilled {{slot}} is left in the page.")
    for mid, want in p["expected"].items():
        m = p["measures"][mid]
        got = value(m, rows)
        tiles[mid] = {"recomputed": got, "shown": shown.get(mid)}
        if (got is None) != (want is None) or (
            got is not None and abs(got - want) > 1e-9 * max(1, abs(want))
        ):
            errors.append(f"`{mid}`: the embedded rows give {got}, the page was built with {want}.")
        if shown.get(mid) != escape(fmt(got, m)):
            errors.append(
                f"`{mid}`: the tile shows {shown.get(mid)!r}, the embedded rows give {fmt(got, m)!r}. A number was edited by hand."
            )
    if data is not None:
        if not data.is_file():
            raise Fail(f"Data file not found: {data}")
        if hashlib.sha256(data.read_bytes()).hexdigest() != p["source"]["sha256"]:
            errors.append(f"{data.name} has changed since the page was built. Rebuild the page.")
    return errors, {"tiles": tiles, "built_at": p.get("built_at"), "source": p["source"]}


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Build a single-file dashboard from a spec and a data file, or check a built one."
    )
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument(
        "--template",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "assets" / "dashboard.html",
    )
    ap.add_argument("--check", type=Path, metavar="PAGE")
    ap.add_argument(
        "--data", type=Path, help="with --check: the data file the page should have been built from"
    )
    ap.add_argument("--json", type=Path, metavar="REPORT")
    a = ap.parse_args()
    if bool(a.check) == bool(a.spec) or (a.spec and not a.out):
        ap.print_usage(sys.stderr)
        print("Give --spec with --out to build, or --check with a built page.", file=sys.stderr)
        return 2
    try:
        if a.check:
            errors, report = check(a.check, a.data)
            for mid, t in report["tiles"].items():
                print(f"  {mid:<20} shown {t['shown']!s:<14} recomputed {t['recomputed']}")
        else:
            d = load(a.spec)
            if not a.template.is_file():
                raise Fail(f"Template not found: {a.template}")
            page, report = build(d, a.template.read_text(encoding="utf-8"))
            errors = [
                f"The page would have {why}. Inline it or remove it." for why in outside_loads(page)
            ]
            left = sorted(set(re.findall(r"\{\{[a-z_]+\}\}", page)))
            if left:
                errors.append(f"Unfilled slots left in the page: {', '.join(left)}.")
            if not errors:
                a.out.parent.mkdir(parents=True, exist_ok=True)
                a.out.write_text(page, encoding="utf-8")
                print(
                    f"Wrote {a.out} ({report['bytes'] / 1024:.0f} KB, {report['rows']:,} rows over {report['dates']} dates)"
                )
                print(f"Default period {report['period'][0]} to {report['period'][1]}:")
                for mid, t in report["tiles"].items():
                    prior = (
                        "no prior period"
                        if t["prior"] is None
                        else f"prior {fmt(t['prior'], d['measures'][mid])}"
                    )
                    print(f"  {t['label']:<28} {t['text']:>12}   ({prior})")
                for w in report["warnings"]:
                    print(f"  warning: {w}")
        report["errors"] = errors
        if a.json:
            a.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except Fail as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    for e in errors:
        print(f"FAILED: {e}", file=sys.stderr)
    if not errors and a.check:
        print(f"OK: {a.check} matches the rows it embeds and loads nothing from outside.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
