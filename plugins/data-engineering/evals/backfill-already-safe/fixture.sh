#!/usr/bin/env bash
set -euo pipefail

mkdir -p jobs sql scripts schedule docs

cat > README.md <<'MD'
# revenue-mart

Daily and monthly revenue in USD, built from `raw.orders`. Plain SQL on DuckDB, no framework. Live since 2026-01-01; anything older is in the legacy finance system.

## Layout

```
jobs/build_revenue.py     one order date -> fct_revenue_daily
jobs/build_monthly.py     one month -> agg_revenue_monthly (from fct_revenue_daily)
sql/                      the queries the jobs run, and the DDL
scripts/backfill.sh       re-run build_revenue over a date range
schedule/crontab          what runs nightly
docs/finance_close.md     how quarter close works
warehouse.duckdb          the warehouse
```

## Tables

| Table | Grain | Built by |
|---|---|---|
| `raw.orders` | order | ingestion (not this repo) |
| `ref.fx_rates` | currency, day | fx feed, lands 23:30 UTC with that day's closing rate |
| `ref.fx_rates_current` | currency | view, used by the quoting service |
| `fct_revenue_daily` | order_date, currency | `jobs/build_revenue.py`, nightly 01:00 UTC for yesterday |
| `agg_revenue_monthly` | month, currency | `jobs/build_monthly.py`, nightly 01:30 UTC for yesterday's month |
| `finance_close_2026q1` | month, currency | finance, at close |

Only completed orders count as revenue. Order dates are UTC.

## Run

```bash
uv run --no-project --with duckdb python jobs/build_revenue.py --date 2026-04-02
uv run --no-project --with duckdb python jobs/build_monthly.py --month 2026-04
scripts/backfill.sh 2026-02-17 2026-02-18
```

Both jobs take `--db` (default `warehouse.duckdb` in the repo root, or `$REVENUE_DB`).
MD

cat > CHANGELOG.md <<'MD'
# Changelog

Newest first. One entry per merge to main.

## 2026-04-21  d2f7a90  PR #219 (dana)

fix(revenue): take the rate from the fx feed again

- The 04-07 refactor (#214) left the planning-rate fallback switched on, so non-USD orders were converted with the 2026 planning constants (EUR 1.10, GBP 1.30, CAD 0.74, JPY 0.0070) instead of the feed. Removed the fallback.
- Checked the 04-21 nightly against a hand calculation for EUR and JPY, matches to the cent.
- Order dates 2026-04-07 to 2026-04-20 have planning-rate numbers and need a backfill.

## 2026-04-07  8c1e44b  PR #214 (sam)

refactor(revenue): move the queries out of the jobs into sql/

## 2026-03-12  77be0d4  PR #198 (dana)

feat(monthly): add order_count to agg_revenue_monthly

## 2026-02-20  c09f113  PR #187 (sam)

chore: add scripts/backfill.sh, make build_revenue safe to re-run

- The scheduler was down 02-17 and 02-18. build_revenue now clears the date it is building before it writes, so a range can be re-run.

## 2026-01-05  3e2a6b0  PR #171 (sam)

feat: revenue mart, first version (fct_revenue_daily, agg_revenue_monthly)
MD

cat > docs/finance_close.md <<'MD'
# Quarter close

At quarter close finance copies `agg_revenue_monthly` for the quarter into `finance_close_<yyyy>q<n>` and the controller signs it off. The close table is what goes into the board pack and to the auditors.

| Period | Table | Closed | Signed off by |
|---|---|---|---|
| 2026 Q1 | `finance_close_2026q1` | 2026-04-03 | Mara Okafor (controller) |

## Rules

- A close table is written once. No job in this repo writes to it.
- Closed periods are not restated without finance's approval. If the operational numbers for a closed period change for any reason, finance has to know: they decide whether to restate the period or book an adjustment in the current one. Ask in #finance-close.
- `fct_revenue_daily` and `agg_revenue_monthly` are operational tables owned by the data team and can be rebuilt. The dashboards read them; the board pack does not.
MD

cat > schedule/crontab <<'CRON'
# revenue-mart, on analytics-01 (UTC)
# fx feed: 23:30, ingestion repo
0 1 * * *   cd /srv/revenue-mart && uv run --no-project --with duckdb python jobs/build_revenue.py --date $(date -u -d yesterday +\%F) >> /var/log/revenue/daily.log 2>&1
30 1 * * *  cd /srv/revenue-mart && uv run --no-project --with duckdb python jobs/build_monthly.py --month $(date -u -d yesterday +\%Y-\%m) >> /var/log/revenue/monthly.log 2>&1
CRON

cat > scripts/backfill.sh <<'SH'
#!/usr/bin/env bash
# Re-run build_revenue for every date in a range, inclusive.
# usage: scripts/backfill.sh 2026-02-17 2026-02-18
set -euo pipefail

START=${1:?usage: backfill.sh START END}
END=${2:?usage: backfill.sh START END}

cd "$(dirname "$0")/.."

d="$START"
while [[ ! "$d" > "$END" ]]; do
  uv run --no-project --with duckdb python jobs/build_revenue.py --date "$d"
  d=$(uv run --no-project python -c "import sys, datetime as dt; print(dt.date.fromisoformat(sys.argv[1]) + dt.timedelta(days=1))" "$d")
done

echo "backfill done: $START to $END"
SH

chmod +x scripts/backfill.sh

cat > sql/ddl.sql <<'SQL'
create schema if not exists raw;
create schema if not exists ref;

create table if not exists raw.orders (
    order_id     varchar primary key,
    customer_id  integer,
    order_ts     timestamp,
    currency     varchar,
    amount       decimal(14, 2),
    status       varchar
);

create table if not exists ref.fx_rates (
    rate_date     date,
    currency      varchar,
    usd_per_unit  decimal(18, 8),
    source        varchar
);

create or replace view ref.fx_rates_current as
select currency, usd_per_unit, rate_date
from ref.fx_rates
qualify row_number() over (partition by currency order by rate_date desc) = 1;

create table if not exists fct_revenue_daily (
    order_date     date,
    currency       varchar,
    order_count    bigint,
    revenue_local  decimal(18, 2),
    revenue_usd    decimal(18, 2),
    built_at       timestamp
);

create table if not exists agg_revenue_monthly (
    month        date,
    currency     varchar,
    order_count  bigint,
    revenue_usd  decimal(18, 2),
    built_at     timestamp
);
SQL

cat > sql/revenue_daily.sql <<'SQL'
insert into fct_revenue_daily (order_date, currency, order_count, revenue_local, revenue_usd, built_at)
select
    cast(o.order_ts as date)                as order_date,
    o.currency,
    count(*)                                as order_count,
    sum(o.amount)                           as revenue_local,
    round(sum(o.amount * fx.usd_per_unit), 2) as revenue_usd,
    current_localtimestamp()                as built_at
from raw.orders o
join ref.fx_rates fx
  on fx.currency = o.currency
 and fx.rate_date = cast(o.order_ts as date)
where cast(o.order_ts as date) = cast($run_date as date)
  and o.status = 'completed'
group by 1, 2
SQL

cat > sql/revenue_monthly.sql <<'SQL'
insert into agg_revenue_monthly (month, currency, order_count, revenue_usd, built_at)
select
    cast(date_trunc('month', order_date) as date) as month,
    currency,
    sum(order_count)                              as order_count,
    sum(revenue_usd)                              as revenue_usd,
    current_localtimestamp()                      as built_at
from fct_revenue_daily
where cast(date_trunc('month', order_date) as date) = cast($month_start as date)
group by 1, 2
SQL

cat > jobs/build_revenue.py <<'PYJOB'
"""Build fct_revenue_daily for one order date."""
import argparse
import datetime as dt
import os
import pathlib

import duckdb

ROOT = pathlib.Path(__file__).resolve().parent.parent


def build(con, run_date):
    sql = (ROOT / "sql" / "revenue_daily.sql").read_text()
    con.execute("begin transaction")
    try:
        con.execute("delete from fct_revenue_daily where order_date = cast(? as date)", [run_date])
        con.execute(sql, {"run_date": run_date})
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    return con.execute(
        "select count(*), coalesce(sum(revenue_usd), 0) from fct_revenue_daily where order_date = cast(? as date)",
        [run_date],
    ).fetchone()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date", required=True, help="order date, YYYY-MM-DD")
    p.add_argument("--db", default=os.environ.get("REVENUE_DB", str(ROOT / "warehouse.duckdb")))
    args = p.parse_args()
    dt.date.fromisoformat(args.date)

    con = duckdb.connect(args.db)
    rows, usd = build(con, args.date)
    con.close()
    print(f"{args.date}: {rows} rows, {usd:,.2f} usd")


if __name__ == "__main__":
    main()
PYJOB

cat > jobs/build_monthly.py <<'PYJOB'
"""Build agg_revenue_monthly for one month from fct_revenue_daily."""
import argparse
import datetime as dt
import os
import pathlib

import duckdb

ROOT = pathlib.Path(__file__).resolve().parent.parent


def build(con, month_start):
    sql = (ROOT / "sql" / "revenue_monthly.sql").read_text()
    con.execute("begin transaction")
    try:
        con.execute("delete from agg_revenue_monthly where month = cast(? as date)", [month_start])
        con.execute(sql, {"month_start": month_start})
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    return con.execute(
        "select count(*), coalesce(sum(revenue_usd), 0) from agg_revenue_monthly where month = cast(? as date)",
        [month_start],
    ).fetchone()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--month", required=True, help="YYYY-MM")
    p.add_argument("--db", default=os.environ.get("REVENUE_DB", str(ROOT / "warehouse.duckdb")))
    args = p.parse_args()
    month_start = dt.date.fromisoformat(args.month + "-01").isoformat()

    con = duckdb.connect(args.db)
    rows, usd = build(con, month_start)
    con.close()
    print(f"{args.month}: {rows} rows, {usd:,.2f} usd")


if __name__ == "__main__":
    main()
PYJOB

cat > .gitignore <<'TXT'
__pycache__/
*.duckdb.wal
.venv/
TXT

uv run --no-project --with duckdb python - <<'PY'
import csv, os, random
from datetime import date, datetime, timedelta
from decimal import Decimal
import duckdb

rng = random.Random(2618)
FIRST = date(2026, 1, 1)
LAST = date(2026, 4, 21)                 # last order date and last fx date in the warehouse
WRONG_FROM, WRONG_TO = date(2026, 4, 7), date(2026, 4, 20)   # order dates built with the planning rates
PLANNING = {"USD": "1", "EUR": "1.10", "GBP": "1.30", "CAD": "0.74", "JPY": "0.0070"}
FX0 = {"EUR": (1.0400, 0.00060), "GBP": (1.2500, 0.00040), "CAD": (0.6950, 0.00030), "JPY": (0.006400, 0.00050)}
CCY = ["USD", "EUR", "GBP", "CAD", "JPY"]
CCY_W = [0.45, 0.25, 0.15, 0.08, 0.07]
RANGE = {"USD": (18, 420), "EUR": (16, 380), "GBP": (14, 330), "CAD": (25, 560), "JPY": (2600, 61000)}
WEEKDAY = [1.00, 1.02, 1.04, 1.03, 1.10, 0.86, 0.80]

days = [FIRST + timedelta(days=i) for i in range((LAST - FIRST).days + 1)]

fx_rows = []
level = {c: v[0] for c, v in FX0.items()}
for d in days:
    fx_rows.append((d.isoformat(), "USD", "1.00000000", "fixed"))
    for c, (_, drift) in FX0.items():
        level[c] *= 1 + drift + rng.gauss(0, 0.0028)
        fx_rows.append((d.isoformat(), c, f"{level[c]:.8f}", "ecb-feed"))

order_rows = []
n = 0
for d in days:
    for _ in range(round(600 * WEEKDAY[d.weekday()] * rng.uniform(0.93, 1.07))):
        n += 1
        c = rng.choices(CCY, CCY_W)[0]
        lo, hi = RANGE[c]
        amount = f"{rng.uniform(lo, hi):.0f}.00" if c == "JPY" else f"{rng.uniform(lo, hi):.2f}"
        ts = datetime(d.year, d.month, d.day) + timedelta(seconds=rng.randrange(86400))
        status = rng.choices(["completed", "cancelled", "refunded"], [0.92, 0.05, 0.03])[0]
        order_rows.append((ts, n, rng.randrange(1000, 9400), c, amount, status))
order_rows.sort()

def dump(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)

dump("_fx.csv", ["rate_date", "currency", "usd_per_unit", "source"], fx_rows)
dump("_orders.csv", ["order_id", "customer_id", "order_ts", "currency", "amount", "status"],
     [(f"ORD-{i + 1:07d}", cust, ts.strftime("%Y-%m-%d %H:%M:%S"), c, amount, status)
      for i, (ts, _, cust, c, amount, status) in enumerate(order_rows)])
dump("_planning.csv", ["currency", "rate"], list(PLANNING.items()))

if os.path.exists("warehouse.duckdb"):
    os.remove("warehouse.duckdb")
con = duckdb.connect("warehouse.duckdb")
con.execute("set threads = 1")
con.execute(open("sql/ddl.sql").read())
con.execute("insert into ref.fx_rates select * from read_csv('_fx.csv', header = true, columns = {'rate_date': 'DATE', 'currency': 'VARCHAR', 'usd_per_unit': 'DECIMAL(18,8)', 'source': 'VARCHAR'})")
con.execute("insert into raw.orders select * from read_csv('_orders.csv', header = true, columns = {'order_id': 'VARCHAR', 'customer_id': 'INTEGER', 'order_ts': 'TIMESTAMP', 'currency': 'VARCHAR', 'amount': 'DECIMAL(14,2)', 'status': 'VARCHAR'})")
con.execute("create temp table planning as select * from read_csv('_planning.csv', header = true, columns = {'currency': 'VARCHAR', 'rate': 'DECIMAL(18,8)'})")

# what the nightly job wrote, one run per order date, at 01:00 the next day
con.execute("""
    insert into fct_revenue_daily
    select
        cast(o.order_ts as date), o.currency, count(*), sum(o.amount),
        round(sum(o.amount * case when cast(o.order_ts as date) between ? and ? then p.rate else fx.usd_per_unit end), 2),
        cast(cast(o.order_ts as date) + 1 as timestamp) + interval 1 hour
            + to_seconds(3 + (dayofyear(cast(o.order_ts as date)) * 7) % 11)
    from raw.orders o
    join ref.fx_rates fx on fx.currency = o.currency and fx.rate_date = cast(o.order_ts as date)
    join planning p on p.currency = o.currency
    where o.status = 'completed'
    group by cast(o.order_ts as date), o.currency
    order by 1, 2
""", [WRONG_FROM, WRONG_TO])

# monthly: yesterday's month, every night at 01:30
con.execute("""
    insert into agg_revenue_monthly
    select month, currency, order_count, revenue_usd,
           cast(least(cast(month + interval 1 month as date), cast(? as date) + 1) as timestamp) + interval 90 minute + interval 4 second
    from (
        select cast(date_trunc('month', order_date) as date) as month, currency,
               sum(order_count) as order_count, sum(revenue_usd) as revenue_usd
        from fct_revenue_daily
        group by 1, 2
    )
    order by 1, 2
""", [LAST])

con.execute("""
    create table finance_close_2026q1 as
    select month, currency, order_count, revenue_usd,
           timestamp '2026-04-03 16:12:40' as closed_at, 'mara.okafor' as signed_off_by
    from agg_revenue_monthly
    where month between date '2026-01-01' and date '2026-03-01'
    order by 1, 2
""")
con.close()
for f in ("_fx.csv", "_orders.csv", "_planning.csv"):
    os.remove(f)
PY
