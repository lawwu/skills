# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Compare logical and physical storage billing per BigQuery dataset.

Reads a CSV extract of INFORMATION_SCHEMA.TABLE_STORAGE (one row per table) and
prices each dataset under both billing models at the rates given.

    uv run storage_billing.py extract.csv \
        --active-logical-rate R --long-term-logical-rate R \
        --active-physical-rate R --long-term-physical-rate R \
        [--time-travel-hours CURRENT NEW] [--json out.json]

Rates are per GiB per month, from the user's contract or the pricing page for
their region. There are no defaults.

Method:
  logical  = active_logical * AL + long_term_logical * LL      (deleted tables excluded)
  physical = (active_physical + fail_safe_physical) * AP + long_term_physical * LP
active_physical_bytes already contains time_travel_physical_bytes. A deleted
table is free under logical billing and still billed under physical billing.
With --time-travel-hours, time travel bytes are scaled by NEW / CURRENT, which
assumes churn is even across the window.

Known-answer case (rates AL 0.02, LL 0.01, AP 0.04, LP 0.02; sizes in GiB):
  dataset a: t1 active_logical 100, long_term_logical 300, active_physical 30,
             long_term_physical 60, time_travel 5, fail_safe 2
             t2 (deleted) active_logical 50, active_physical 10, time_travel 10,
             fail_safe 4
    logical 5.00, physical 3.04, difference +1.96 (physical cheaper),
    compression 400 / 85 = 4.71, overhead 21 / 106 = 0.198,
    with --time-travel-hours 168 48: physical 2.61
  dataset b: t3 active_logical 200, active_physical 150, time_travel 40,
             fail_safe 30
    logical 4.00, physical 7.20, difference -3.20 (logical cheaper),
    compression 200 / 110 = 1.82, overhead 70 / 180 = 0.389,
    with --time-travel-hours 168 48: physical 6.06
  total: logical 9.00, physical 10.24, difference -1.24
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from typing import Any

GIB = 1024**3
BYTE_COLUMNS = (
    "active_logical_bytes",
    "long_term_logical_bytes",
    "active_physical_bytes",
    "long_term_physical_bytes",
    "time_travel_physical_bytes",
    "fail_safe_physical_bytes",
)


def fail(message: str) -> None:
    sys.exit(f"storage_billing: {message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare logical and physical storage billing per dataset."
    )
    parser.add_argument("csv_path", help="CSV extract of TABLE_STORAGE, one row per table")
    for name in ("active-logical", "long-term-logical", "active-physical", "long-term-physical"):
        parser.add_argument(
            f"--{name}-rate",
            type=float,
            required=True,
            help=f"{name.replace('-', ' ')} price per GiB per month",
        )
    parser.add_argument(
        "--time-travel-hours",
        type=float,
        nargs=2,
        metavar=("CURRENT", "NEW"),
        help="also price physical billing with the time travel window changed",
    )
    parser.add_argument("--json", dest="json_path", help="write the result as JSON to this path")
    args = parser.parse_args()
    for name in (
        "active_logical_rate",
        "long_term_logical_rate",
        "active_physical_rate",
        "long_term_physical_rate",
    ):
        if getattr(args, name) < 0:
            fail(f"--{name.replace('_', '-')} is negative. Pass the price per GiB per month.")
    if args.time_travel_hours:
        current, new = args.time_travel_hours
        if current <= 0 or new < 0:
            fail("--time-travel-hours needs CURRENT above zero and NEW at or above zero.")
    return args


def read_rows(path: str) -> list[dict]:
    try:
        handle = open(path, newline="", encoding="utf-8-sig")  # noqa: SIM115 - the with below closes it
    except OSError as error:
        fail(f"cannot read {path}: {error.strerror}")
    with handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        missing = [c for c in ("table_schema", *BYTE_COLUMNS) if c not in columns]
        if missing:
            fail(
                f"{path} is missing column(s): {', '.join(missing)}. "
                "Export them from INFORMATION_SCHEMA.TABLE_STORAGE."
            )
        rows = []
        for line, raw in enumerate(reader, start=2):
            row: dict[str, Any] = {"table_schema": (raw["table_schema"] or "").strip()}
            if not row["table_schema"]:
                fail(f"{path} line {line}: table_schema is empty.")
            for column in BYTE_COLUMNS:
                text = (raw[column] or "").strip()
                try:
                    value = int(text) if text else 0
                except ValueError:
                    fail(f"{path} line {line}: {column} is not a whole number of bytes: {text!r}.")
                if value < 0:
                    fail(f"{path} line {line}: {column} is negative.")
                row[column] = value
            if row["time_travel_physical_bytes"] > row["active_physical_bytes"]:
                fail(
                    f"{path} line {line}: time_travel_physical_bytes exceeds "
                    "active_physical_bytes, which contains it in TABLE_STORAGE. "
                    "Check that the columns were exported unchanged."
                )
            deleted = (raw.get("deleted") or "false").strip().lower()
            if deleted not in ("true", "false"):
                fail(f"{path} line {line}: deleted must be true or false, got {deleted!r}.")
            row["deleted"] = deleted == "true"
            rows.append(row)
    if not rows:
        fail(
            f"{path} has no rows. Zero rows from TABLE_STORAGE means the wrong region, "
            "the wrong project or no native tables. It does not mean zero storage."
        )
    return rows


def price(totals: dict, args: argparse.Namespace) -> dict:
    logical = (
        totals["active_logical_bytes"] / GIB * args.active_logical_rate
        + totals["long_term_logical_bytes"] / GIB * args.long_term_logical_rate
    )
    billable_active_physical = totals["active_physical_bytes"] + totals["fail_safe_physical_bytes"]
    long_term_physical_cost = (
        totals["long_term_physical_bytes"] / GIB * args.long_term_physical_rate
    )
    physical = billable_active_physical / GIB * args.active_physical_rate + long_term_physical_cost
    stored_physical = (
        totals["active_physical_bytes"]
        + totals["long_term_physical_bytes"]
        - totals["time_travel_physical_bytes"]
    )
    overhead = totals["time_travel_physical_bytes"] + totals["fail_safe_physical_bytes"]
    billable_physical = billable_active_physical + totals["long_term_physical_bytes"]
    logical_bytes = totals["active_logical_bytes"] + totals["long_term_logical_bytes"]
    result = {
        "tables": totals["tables"],
        "deleted_tables": totals["deleted_tables"],
        "logical_gib": round(logical_bytes / GIB, 2),
        "physical_gib": round(billable_physical / GIB, 2),
        "logical_monthly_cost": round(logical, 2),
        "physical_monthly_cost": round(physical, 2),
        "difference": round(logical - physical, 2),
        "cheaper": "physical" if physical < logical else "logical",
        "compression_ratio": round(logical_bytes / stored_physical, 2) if stored_physical else None,
        "time_travel_fail_safe_share": round(overhead / billable_physical, 3)
        if billable_physical
        else None,
    }
    if args.time_travel_hours:
        current, new = args.time_travel_hours
        removed = totals["time_travel_physical_bytes"] * (1 - new / current)
        adjusted = physical - removed / GIB * args.active_physical_rate
        result["physical_monthly_cost_new_window"] = round(adjusted, 2)
        result["cheaper_new_window"] = "physical" if adjusted < logical else "logical"
    return result


def main() -> None:
    args = parse_args()
    rows = read_rows(args.csv_path)

    def empty() -> dict:
        return {**dict.fromkeys(BYTE_COLUMNS, 0), "tables": 0, "deleted_tables": 0}

    datasets: dict[str, dict] = defaultdict(empty)
    overall = empty()
    for row in rows:
        for totals in (datasets[row["table_schema"]], overall):
            totals["tables"] += 1
            totals["deleted_tables"] += row["deleted"]
            for column in BYTE_COLUMNS:
                if row["deleted"] and column.endswith("logical_bytes"):
                    continue
                totals[column] += row[column]

    priced = {name: price(totals, args) for name, totals in datasets.items()}
    ordered = sorted(priced.items(), key=lambda item: -abs(item[1]["difference"]))
    total = price(overall, args)
    new_window = bool(args.time_travel_hours)

    header = f"{'dataset':<32}{'logical':>11}{'physical':>11}{'diff':>10}{'ratio':>7}{'tt+fs':>7}"
    if new_window:
        header += f"{'phys@new':>11}"
    header += "  cheaper"
    print("Monthly storage cost per dataset at the rates given (difference = logical - physical)")
    print(header)
    for name, result in [*ordered, ("TOTAL", total)]:
        ratio = result["compression_ratio"]
        share = result["time_travel_fail_safe_share"]
        line = (
            f"{name[:31]:<32}"
            f"{result['logical_monthly_cost']:>11,.2f}"
            f"{result['physical_monthly_cost']:>11,.2f}"
            f"{result['difference']:>+10,.2f}"
            f"{(f'{ratio:.2f}' if ratio is not None else '-'):>7}"
            f"{(f'{share:.0%}' if share is not None else '-'):>7}"
        )
        if new_window:
            line += f"{result['physical_monthly_cost_new_window']:>11,.2f}"
        cheaper = result["cheaper_new_window"] if new_window else result["cheaper"]
        if name == "TOTAL":
            cheaper = ""
        print(f"{line}  {cheaper}")
    print()
    print("ratio = logical bytes / physical bytes stored, time travel excluded.")
    print("tt+fs = share of billable physical bytes that is time travel and fail-safe.")
    if new_window:
        current, new = args.time_travel_hours
        print(
            f"phys@new = physical cost with time travel at {new:g}h, down from {current:g}h, "
            "assuming even churn."
        )
    print("The billing model is set per dataset. TOTAL is for size, not a decision.")
    print("These are estimates from one snapshot. Churn changes time travel and fail-safe daily.")

    if args.json_path:
        payload = {
            "rates_per_gib_month": {
                "active_logical": args.active_logical_rate,
                "long_term_logical": args.long_term_logical_rate,
                "active_physical": args.active_physical_rate,
                "long_term_physical": args.long_term_physical_rate,
            },
            "time_travel_hours": args.time_travel_hours,
            "datasets": dict(ordered),
            "total": total,
        }
        with open(args.json_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")


if __name__ == "__main__":
    main()
