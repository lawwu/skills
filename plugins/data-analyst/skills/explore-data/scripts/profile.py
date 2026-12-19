# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb>=1.0"]
# ///
"""Profile a CSV or Parquet file: columns, candidate keys, date coverage, duplicates.

Usage:
    uv run profile.py data.csv
    uv run profile.py data.parquet --key order_id,line_no --top 10 --json profile.json

Known-answer case (kept as the check for this script):

    order_id,line_no,order_date,status,amount
    1,1,2026-01-01,shipped,10.0
    1,2,2026-01-01,shipped,5.0
    2,1,2026-01-02,Shipped,7.5
    3,1,2026-01-03,shipped,
    4,1,2026-01-04,N/A,-3.0
    5,1,2026-01-07,shipped,8.0
    5,1,2026-01-07,shipped,8.0
    6,1,2026-01-08,pending,
    7,1,2026-01-09,shipped,2.0
    8,1,2026-01-10,shipped,4.0
    9,1,2026-01-10,shipped,6.0

    Expected: 11 rows, 5 columns. 1 duplicate row (10 distinct rows). No single-column
    key; the only unique pair is (order_id, line_no). amount: 2 nulls (18.2%), 1 negative.
    status: 4 distinct values that collapse to 3 ignoring case, 1 placeholder (N/A).
    order_date: 2026-01-01 to 2026-01-10, 8 of 10 days present, daily cadence, one gap
    of 2 missing days (2026-01-05 to 2026-01-06). --key order_id gives 2 duplicated keys.

Adapted in part from the profiling scripts in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import sys
from itertools import combinations
from pathlib import Path

import duckdb

PLACEHOLDERS = (
    "n/a",
    "na",
    "null",
    "none",
    "nan",
    "tbd",
    "unknown",
    "test",
    "-",
    "?",
    "undefined",
    "missing",
)
NUMERIC = ("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "FLOAT", "DOUBLE", "DECIMAL")
NOT_KEY_TYPES = ("FLOAT", "DOUBLE", "DECIMAL", "STRUCT", "MAP", "JSON", "BLOB")
MAX_PAIR_COLUMNS = 12


def fail(message: str) -> None:
    sys.exit(f"error: {message}")


def q(name: str) -> str:
    """Quote an identifier for DuckDB."""
    return '"' + name.replace('"', '""') + '"'


def load(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    literal = "'" + str(path).replace("'", "''") + "'"
    suffix = "".join(path.suffixes).lower()
    if suffix.endswith(".parquet"):
        con.execute(f"CREATE VIEW t AS SELECT * FROM read_parquet({literal})")
    elif suffix.endswith((".csv", ".tsv", ".csv.gz", ".tsv.gz")):
        con.execute(f"CREATE TABLE t AS SELECT * FROM read_csv({literal}, sample_size=-1)")
    else:
        fail(f"{path.name} is neither CSV nor Parquet. Convert it, or profile it in the warehouse.")


def is_type(col_type: str, families: tuple[str, ...]) -> bool:
    upper = col_type.upper()
    return upper.startswith(families) or upper.startswith("U") and upper[1:].startswith(families)


def show(value: object) -> object:
    """Make a value safe for JSON and short enough to print."""
    if value is None or isinstance(value, bool | int | float):
        return value
    text = str(value)
    return text if len(text) <= 60 else text[:57] + "..."


def profile_column(con, name: str, col_type: str, rows: int, top: int) -> dict:
    c = q(name)
    out: dict = {"name": name, "type": col_type}
    nulls, distinct = con.execute(
        f"SELECT count(*) - count({c}), count(DISTINCT {c}) FROM t"
    ).fetchone()
    out["nulls"] = nulls
    out["null_rate"] = round(nulls / rows, 4)
    out["distinct"] = distinct
    try:
        lo, hi = con.execute(f"SELECT min({c}), max({c}) FROM t").fetchone()
        out["min"], out["max"] = show(lo), show(hi)
    except duckdb.Error:
        out["min"] = out["max"] = None

    non_null = rows - nulls
    if 0 < distinct < non_null:
        top_rows = con.execute(
            f"SELECT {c}, count(*) AS n FROM t WHERE {c} IS NOT NULL "
            f"GROUP BY 1 ORDER BY n DESC, CAST({c} AS VARCHAR) LIMIT {top}"
        ).fetchall()
        out["top_values"] = [
            {"value": show(v), "count": n, "share": round(n / rows, 4)} for v, n in top_rows
        ]

    flags: list[str] = []
    if non_null == 0:
        flags.append("all null")
    elif distinct == 1:
        flags.append("constant: one value in every non-null row")
    if is_type(col_type, NUMERIC):
        negative, zero = con.execute(
            f"SELECT count(*) FILTER ({c} < 0), count(*) FILTER ({c} = 0) FROM t"
        ).fetchone()
        out["negative"], out["zero"] = negative, zero
        if negative:
            flags.append(f"{negative} negative")
    if col_type.upper() == "VARCHAR":
        placeholder_list = ", ".join("'" + p + "'" for p in PLACEHOLDERS)
        blank, padded, placeholder, folded = con.execute(
            f"SELECT count(*) FILTER (trim({c}) = ''), "
            f"count(*) FILTER ({c} <> trim({c}) AND trim({c}) <> ''), "
            f"count(*) FILTER (lower(trim({c})) IN ({placeholder_list})), "
            f"count(DISTINCT lower(trim({c}))) FROM t"
        ).fetchone()
        if blank:
            flags.append(f"{blank} empty or blank strings (not counted as null)")
        if padded:
            flags.append(f"{padded} with leading or trailing whitespace")
        if placeholder:
            flags.append(f"{placeholder} placeholder values such as N/A, unknown, test")
        if folded < distinct:
            flags.append(
                f"{distinct} distinct values collapse to {folded} ignoring case and whitespace"
            )
    out["flags"] = flags
    return out


def candidate_keys(con, columns: list[dict]) -> dict:
    """Unique columns and unique pairs, searched over distinct rows."""
    con.execute("CREATE TEMP TABLE k AS SELECT DISTINCT * FROM t")
    n = con.execute("SELECT count(*) FROM k").fetchone()[0]
    usable = [
        c
        for c in columns
        if c["nulls"] == 0 and not is_type(c["type"], NOT_KEY_TYPES) and not c["type"].endswith("]")
    ]
    singles = [c["name"] for c in usable if c["distinct"] == n]
    rest = sorted(
        (c for c in usable if c["name"] not in singles and c["distinct"] > 1),
        key=lambda c: -c["distinct"],
    )
    skipped = max(0, len(rest) - MAX_PAIR_COLUMNS)
    rest = rest[:MAX_PAIR_COLUMNS]
    pairs: list[list[str]] = []
    for a, b in combinations(rest, 2):
        if a["distinct"] * b["distinct"] < n:
            continue
        found = con.execute(
            f"SELECT count(*) FROM (SELECT DISTINCT {q(a['name'])}, {q(b['name'])} FROM k)"
        ).fetchone()[0]
        if found == n:
            pairs.append([a["name"], b["name"]])
    return {"single": singles, "pairs": pairs, "pair_columns_skipped": skipped}


def check_key(con, key: list[str], known: set[str]) -> dict:
    missing = [k for k in key if k not in known]
    if missing:
        fail(f"--key names columns the file does not have: {', '.join(missing)}")
    cols = ", ".join(q(k) for k in key)
    duplicated, extra = con.execute(
        f"SELECT count(*), coalesce(sum(n - 1), 0) FROM "
        f"(SELECT count(*) AS n FROM t GROUP BY {cols} HAVING count(*) > 1)"
    ).fetchone()
    null_rows = con.execute(
        "SELECT count(*) FROM t WHERE " + " OR ".join(f"{q(k)} IS NULL" for k in key)
    ).fetchone()[0]
    examples = con.execute(
        f"SELECT {cols}, count(*) AS n FROM t GROUP BY {cols} HAVING count(*) > 1 "
        f"ORDER BY n DESC LIMIT 5"
    ).fetchall()
    return {
        "key": key,
        "unique": duplicated == 0 and null_rows == 0,
        "duplicated_keys": duplicated,
        "extra_rows": int(extra),
        "rows_with_null_in_key": null_rows,
        "examples": [[show(v) for v in row] for row in examples],
    }


def date_coverage(con, name: str) -> dict | None:
    c = q(name)
    days = con.execute(
        f"SELECT CAST({c} AS DATE) AS d, count(*) FROM t WHERE {c} IS NOT NULL GROUP BY 1 ORDER BY 1"
    ).fetchall()
    if not days:
        return None
    dates = [d for d, _ in days]
    counts = [n for _, n in days]
    first, last = dates[0], dates[-1]
    out: dict = {
        "column": name,
        "first": first.isoformat(),
        "last": last.isoformat(),
        "days_present": len(dates),
        "days_in_span": (last - first).days + 1,
        "future_rows": sum(n for d, n in days if d > dt.date.today()),
        "cadence_days": None,
        "weekdays_only": False,
        "gaps": [],
        "thin_days": [],
    }
    if len(dates) < 3:
        return out
    steps = [(b - a).days for a, b in zip(dates, dates[1:], strict=False)]
    cadence = statistics.median(steps)
    out["cadence_days"] = cadence
    weekdays_only = cadence == 1 and len(dates) >= 10 and all(d.weekday() < 5 for d in dates)
    out["weekdays_only"] = weekdays_only
    for a, step in zip(dates, steps, strict=False):
        if step <= 1.5 * cadence:
            continue
        gap_start = a + dt.timedelta(days=1)
        gap_end = a + dt.timedelta(days=step - 1)
        if weekdays_only:
            missing = sum(1 for i in range(1, step) if (a + dt.timedelta(days=i)).weekday() < 5)
            if missing == 0:
                continue
        else:
            missing = step - 1
        out["gaps"].append(
            {"from": gap_start.isoformat(), "to": gap_end.isoformat(), "missing_days": missing}
        )
    out["gaps"].sort(key=lambda g: -g["missing_days"])
    typical = statistics.median(counts)
    if typical >= 10:
        thin = [(d, n) for d, n in days if n < 0.5 * typical]
        out["thin_days"] = [{"date": d.isoformat(), "rows": n} for d, n in thin[:10]]
        out["thin_day_count"] = len(thin)
        out["median_rows_per_day"] = typical
    return out


def render(p: dict) -> str:
    lines = [f"File: {p['file']}", f"Rows: {p['rows']:,}   Columns: {len(p['columns'])}", ""]
    dup = p["duplicate_rows"]
    lines.append(
        f"Duplicate rows: {dup:,} beyond the first copy ({p['distinct_rows']:,} distinct rows)"
        if dup
        else "Duplicate rows: none"
    )
    keys = p["candidate_keys"]
    scope = " (searched over distinct rows)" if dup else ""
    lines.append(f"Candidate keys{scope}:")
    lines.append("  single column: " + (", ".join(keys["single"]) or "none"))
    pairs = ", ".join(f"({a}, {b})" for a, b in keys["pairs"]) or "none"
    lines.append("  column pair:   " + pairs)
    if keys["pair_columns_skipped"]:
        lines.append(
            f"  ({keys['pair_columns_skipped']} low-cardinality columns left out of pairs)"
        )
    if not keys["single"] and not keys["pairs"]:
        lines.append("  No column or pair is unique. The grain needs three or more columns,")
        lines.append("  a column with nulls, or the file has near-duplicates. Ask the owner.")
    if p.get("key_check"):
        k = p["key_check"]
        name = ", ".join(k["key"])
        if k["unique"]:
            lines.append(f"Key check ({name}): unique, no nulls")
        else:
            lines.append(
                f"Key check ({name}): NOT unique. {k['duplicated_keys']:,} duplicated keys, "
                f"{k['extra_rows']:,} extra rows, {k['rows_with_null_in_key']:,} rows with a null"
            )
            for row in k["examples"]:
                lines.append(f"    {row[:-1]} appears {row[-1]} times")
    lines.append("")
    lines.append("Columns:")
    for c in p["columns"]:
        lines.append(
            f"  {c['name']}  [{c['type']}]  null {c['null_rate']:.1%} ({c['nulls']:,})  "
            f"distinct {c['distinct']:,}  min {c['min']}  max {c['max']}"
        )
        if c.get("top_values"):
            tops = ", ".join(f"{v['value']} ({v['share']:.1%})" for v in c["top_values"])
            lines.append(f"      top: {tops}")
        for flag in c["flags"]:
            lines.append(f"      ! {flag}")
    if p["dates"]:
        lines.append("")
        lines.append("Date coverage:")
    for d in p["dates"]:
        cadence = d["cadence_days"]
        lines.append(
            f"  {d['column']}: {d['first']} to {d['last']}, {d['days_present']:,} of "
            f"{d['days_in_span']:,} days present"
            + (f", typical step {cadence:g} day(s)" if cadence else "")
            + (", weekdays only" if d["weekdays_only"] else "")
        )
        if d["future_rows"]:
            lines.append(f"      ! {d['future_rows']:,} rows dated after today")
        if d["gaps"]:
            total = sum(g["missing_days"] for g in d["gaps"])
            lines.append(f"      ! {len(d['gaps'])} gap(s), {total:,} missing days:")
            for g in d["gaps"][:10]:
                lines.append(f"          {g['from']} to {g['to']} ({g['missing_days']} days)")
        elif cadence:
            lines.append("      no gaps at this cadence")
        if d["thin_days"]:
            lines.append(
                f"      ! {d['thin_day_count']} day(s) under half the median "
                f"{d['median_rows_per_day']:g} rows/day:"
            )
            for t in d["thin_days"]:
                lines.append(f"          {t['date']}: {t['rows']:,} rows")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", type=Path, help="CSV, TSV or Parquet file")
    parser.add_argument("--key", help="comma-separated columns to test as the key")
    parser.add_argument("--top", type=int, default=5, help="top values per column (default 5)")
    parser.add_argument("--json", type=Path, dest="json_path", help="also write JSON here")
    args = parser.parse_args()

    if not args.file.is_file():
        fail(f"{args.file} does not exist or is not a file.")
    if args.top < 1:
        fail("--top must be at least 1.")
    con = duckdb.connect()
    try:
        load(con, args.file)
    except duckdb.Error as exc:
        fail(f"could not read {args.file.name}: {exc}")
    rows = con.execute("SELECT count(*) FROM t").fetchone()[0]
    if rows == 0:
        fail(f"{args.file.name} has a header and no rows. There is nothing to profile.")

    described = con.execute("DESCRIBE t").fetchall()
    columns = [
        profile_column(con, name, col_type, rows, args.top) for name, col_type, *_ in described
    ]
    keys = candidate_keys(con, columns)
    distinct_rows = con.execute("SELECT count(*) FROM k").fetchone()[0]
    result = {
        "file": str(args.file),
        "rows": rows,
        "distinct_rows": distinct_rows,
        "duplicate_rows": rows - distinct_rows,
        "candidate_keys": keys,
        "columns": columns,
        "dates": [
            cov
            for c in columns
            if c["type"].upper().startswith(("DATE", "TIMESTAMP"))
            and (cov := date_coverage(con, c["name"]))
        ],
    }
    if args.key:
        key = [k.strip() for k in args.key.split(",") if k.strip()]
        result["key_check"] = check_key(con, key, {c["name"] for c in columns})

    print(render(result))
    if args.json_path:
        args.json_path.write_text(json.dumps(result, indent=2, default=str) + "\n")
        print(f"\nJSON written to {args.json_path}")


if __name__ == "__main__":
    main()
