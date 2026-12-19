# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Build a cohort x age retention matrix from an events file, with cohort sizes,
and mark the cells that are too young to read.

Cohort   the calendar period (day, ISO week starting Monday, or month) of the
         user's signup date, or of their first event when no --signup column is given.
Age      whole calendar periods between the cohort period and the event's period.
         Age 0 is the cohort period itself.
bounded  (default, "classic") retained at age k = at least one event in period k.
unbounded ("rolling") retained at age k = at least one event in period k or any
         later period up to --horizon. It needs --horizon so that every cohort is
         watched for the same length of time; without that, older cohorts look
         better only because they had longer to come back.
Mature   a cell is complete when its last period has ended on or before --as-of
         (the last date with complete data; default: the latest event date in the
         file). An immature cell prints as "..", never as a rate. Pass
         --show-partial to print the count so far with a trailing "*".

Usage:
    uv run retention.py events.csv --user user_id --date event_date \
        [--signup signup_date] [--period month] [--as-of 2024-03-31] \
        [--mode unbounded --horizon 3] [--counts] [--min-cohort 30] [--json out.json]

Input: CSV, one row per event. Dates are ISO (YYYY-MM-DD, a time part is ignored).
A user with a signup date and no events is not in an events file: join signups
first, or the cohort sizes are too small.

Worked case (monthly, checked by hand):
    user,date        user,date        user,date
    u1,2024-01-05    u2,2024-01-20    u5,2024-02-02
    u1,2024-02-10    u2,2024-02-01    u5,2024-03-01
    u1,2024-03-03    u3,2024-01-25    u6,2024-02-14
    u4,2024-01-31    u3,2024-03-15    u7,2024-03-10

    --as-of 2024-03-31 (March complete), bounded:
        cohort    size  age0   age1   age2
        2024-01   4     100%   50%    50%     (age1: u1,u2; age2: u1,u3)
        2024-02   2     100%   50%    ..      (age1: u5)
        2024-03   1     100%   ..     ..
    --as-of 2024-03-20 (March partial), bounded:
        2024-01 age2, 2024-02 age1 and 2024-03 age0 all turn immature.
    --as-of 2024-03-31 --mode unbounded --horizon 2:
        2024-01   4     100%   75%    50%     (age1: u1,u2,u3 active in ages 1-2)
        2024-02 and 2024-03 are immature in every cell: fewer than 2 complete ages.

Adapted from the idea of retention_matrix.py and cohort_builder.py in
nimrodfisher/data-analytics-skills (https://github.com/nimrodfisher/data-analytics-skills,
MIT, (c) 2026 Nimrod Fisher). Rewritten without pandas; the maturity marking,
the unbounded mode with a fixed horizon and the input checks are new.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta


def die(message: str) -> None:
    sys.exit(f"retention.py: {message}")


def parse_date(raw: str, what: str) -> date:
    try:
        return date.fromisoformat(raw.strip()[:10])
    except ValueError:
        die(f"{what}: {raw!r} is not an ISO date (YYYY-MM-DD)")


def period_index(d: date, period: str) -> int:
    """An integer that rises by one per calendar period."""
    if period == "day":
        return d.toordinal()
    if period == "week":
        return (d.toordinal() - 1) // 7  # ordinal 1 was a Monday
    return d.year * 12 + d.month - 1


def period_end(index: int, period: str) -> date:
    """Last day of the period."""
    if period == "day":
        return date.fromordinal(index)
    if period == "week":
        return date.fromordinal(index * 7 + 7)
    year, month = divmod(index + 1, 12)
    return date(year, month + 1, 1) - timedelta(days=1)


def period_label(index: int, period: str) -> str:
    if period == "day":
        return date.fromordinal(index).isoformat()
    if period == "week":
        return date.fromordinal(index * 7 + 1).isoformat()  # the Monday
    year, month = divmod(index, 12)
    return f"{year}-{month + 1:02d}"


def load(path: str, user: str, when: str, signup: str | None, period: str, as_of: date | None):
    try:
        handle = open(path, newline="", encoding="utf-8-sig")
    except OSError as exc:
        die(f"cannot read {path}: {exc}")
    with handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [c for c in [user, when, signup] if c and c not in header]
        if missing:
            die(f"column(s) {missing} not in {path}. Columns found: {header}")
        active: dict[str, set[int]] = defaultdict(set)
        signups: dict[str, date] = {}
        first_event: dict[str, date] = {}
        latest = None
        rows = 0
        for line, row in enumerate(reader, start=2):
            uid = (row[user] or "").strip()
            if not uid:
                die(f"line {line}: empty {user}")
            d = parse_date(row[when] or "", f"line {line}, {when}")
            rows += 1
            latest = d if latest is None or d > latest else latest
            if signup:
                s = parse_date(row[signup] or "", f"line {line}, {signup}")
                if signups.setdefault(uid, s) != s:
                    die(
                        f"user {uid!r} has two signup dates ({signups[uid]} and {s}); one row per user must win upstream"
                    )
            if uid not in first_event or d < first_event[uid]:
                first_event[uid] = d
            active[uid].add(period_index(d, period))
    if rows == 0:
        die(f"{path} has no rows")
    as_of = as_of or latest
    cohort_of = {u: period_index(signups[u] if signup else first_event[u], period) for u in active}
    before_signup = 0
    if signup:
        before_signup = sum(1 for u in active if first_event[u] < signups[u])
    return active, cohort_of, as_of, latest, rows, before_signup


def build(
    active, cohort_of, as_of: date, period: str, mode: str, horizon: int | None, max_age: int | None
):
    last_complete = period_index(as_of, period)
    if period_end(last_complete, period) > as_of:
        last_complete -= 1  # the period holding as_of is still open
    members: dict[int, list[str]] = defaultdict(list)
    for u, c in cohort_of.items():
        members[c].append(u)
    if not members:
        die("no cohorts found")
    newest_period = period_index(as_of, period)
    oldest = min(members)
    ages = horizon if mode == "unbounded" else newest_period - oldest
    if max_age is not None:
        ages = min(ages, max_age)
    ages = max(ages, 0)
    cohorts = []
    for c in sorted(members):
        users = members[c]
        size = len(users)
        cells = []
        for k in range(ages + 1):
            if mode == "bounded":
                target = {c + k}
                complete = c + k <= last_complete
                started = c + k <= newest_period
            else:
                target = set(range(c + k, c + horizon + 1))
                complete = c + horizon <= last_complete
                started = c + k <= newest_period
            retained = sum(1 for u in users if active[u] & target)
            cells.append(
                {
                    "age": k,
                    "complete": complete,
                    "retained": retained if started else None,
                    "rate": retained / size if complete else None,
                }
            )
        cohorts.append({"cohort": period_label(c, period), "size": size, "cells": cells})
    return cohorts, ages, period_label(last_complete, period)


def render(cohorts, ages: int, counts: bool, show_partial: bool, min_cohort: int) -> str:
    header = ["cohort", "size"] + [f"age{k}" for k in range(ages + 1)]
    body = []
    for c in cohorts:
        small = c["size"] < min_cohort
        row = [c["cohort"], f"{c['size']}{'!' if small else ''}"]
        for cell in c["cells"]:
            if cell["complete"]:
                row.append(str(cell["retained"]) if counts else f"{cell['rate']:.1%}")
            elif show_partial and cell["retained"] is not None:
                row.append(f"{cell['retained']}*")
            else:
                row.append("..")
        body.append(row)
    widths = [max(len(r[i]) for r in [header, *body]) for i in range(len(header))]
    lines = []
    for r in [header, *body]:
        lines.append(
            "  ".join(
                x.ljust(w) if i == 0 else x.rjust(w) for i, (x, w) in enumerate(zip(r, widths))
            ).rstrip()
        )
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(
        description="Cohort x age retention matrix with immature cells marked."
    )
    p.add_argument("csv", help="events CSV, one row per event")
    p.add_argument("--user", required=True, help="user id column")
    p.add_argument("--date", required=True, help="event date column")
    p.add_argument("--signup", help="signup date column; default cohort is the user's first event")
    p.add_argument("--period", choices=["day", "week", "month"], default="month")
    p.add_argument("--as-of", help="last date with complete data (default: latest event date)")
    p.add_argument("--mode", choices=["bounded", "unbounded"], default="bounded")
    p.add_argument(
        "--horizon", type=int, help="unbounded mode: the last age every cohort is watched to"
    )
    p.add_argument("--max-age", type=int, help="bounded mode: print ages 0..N only")
    p.add_argument("--counts", action="store_true", help="print retained users, not rates")
    p.add_argument(
        "--show-partial",
        action="store_true",
        help="print immature cells as the count so far with *",
    )
    p.add_argument(
        "--min-cohort", type=int, default=30, help="flag cohorts smaller than this (default 30)"
    )
    p.add_argument("--json", help="also write the result to this path")
    a = p.parse_args()

    if a.mode == "unbounded" and (a.horizon is None or a.horizon < 1):
        die("unbounded mode needs --horizon N (N >= 1): the age every cohort is watched to")
    if a.mode == "bounded" and a.horizon is not None:
        die("--horizon belongs to unbounded mode; use --max-age to trim a bounded matrix")
    if a.max_age is not None and a.max_age < 0:
        die("--max-age must be zero or more")
    as_of = parse_date(a.as_of, "--as-of") if a.as_of else None

    active, cohort_of, as_of, latest, rows, before_signup = load(
        a.csv, a.user, a.date, a.signup, a.period, as_of
    )
    if latest > as_of:
        die(f"events run to {latest}, after --as-of {as_of}; filter the file or move --as-of")
    cohorts, ages, last_complete = build(
        active, cohort_of, as_of, a.period, a.mode, a.horizon, a.max_age
    )

    basis = f"{a.signup} column" if a.signup else "first event"
    kind = (
        "active in that period"
        if a.mode == "bounded"
        else f"active in that period or later, through age {a.horizon}"
    )
    print(f"Retention by {a.period} cohort ({basis}); retained at age k = {kind}.")
    print(
        f"{rows} events, {len(cohort_of)} users. As of {as_of}; last complete {a.period}: {last_complete}."
    )
    print()
    print(render(cohorts, ages, a.counts, a.show_partial, a.min_cohort))
    print()
    print('".." = immature: the period has not ended, so there is no rate yet. It is not zero.')
    if a.show_partial:
        print('"*" = users seen so far in an open period. A floor, not a rate.')
    small = [c["cohort"] for c in cohorts if c["size"] < a.min_cohort]
    if small:
        names = ", ".join(small) if len(small) <= 5 else f"{len(small)} cohorts"
        print(f'"!" = cohort under {a.min_cohort} users ({names}): report counts, not rates.')
    if a.mode == "unbounded":
        print(
            "Unbounded retention is read against one horizon. Changing --horizon changes every number."
        )
    if before_signup:
        print(
            f"WARNING: {before_signup} user(s) have an event before their signup date. They sit in their"
        )
        print(
            "signup cohort and the early events are ignored. Check the signup column before trusting this."
        )
    if a.signup:
        print(
            "Cohort size counts users with at least one event. Users who signed up and did nothing are missing"
        )
        print("unless the file has a row for the signup itself.")

    if a.json:
        out = {
            "period": a.period,
            "mode": a.mode,
            "horizon": a.horizon,
            "cohort_basis": basis,
            "as_of": as_of.isoformat(),
            "last_complete_period": last_complete,
            "events": rows,
            "users": len(cohort_of),
            "users_with_event_before_signup": before_signup,
            "cohorts": cohorts,
        }
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
