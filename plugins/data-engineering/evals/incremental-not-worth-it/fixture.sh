#!/usr/bin/env bash
set -euo pipefail

mkdir -p models/staging models/marts

cat > README.md <<'MD'
# events_analytics

dbt project for the partner portal events marts.

Events from the partner portal (logins excluded, see the portal repo for the tracking plan).

`warehouse.duckdb` in this folder is the warehouse. The loader on the analytics box appends to `raw.events` through the day, and cron runs the build below at 02:00 UTC.

## Run

```bash
uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir .
```

One model:

```bash
uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir . --select fct_daily_events
```

## Models

| Model | Grain | Notes |
|---|---|---|
| `stg_events` | one row per event | view over `raw.events` |
| `fct_daily_events` | event_date, event_type | feeds the partner dashboard |
| `rpt_weekly_events` | week, event_type | weekly email |

Questions: #data-platform
MD

cat > dbt_project.yml <<'YML'
name: events_analytics
version: "1.4.0"
config-version: 2
profile: events_analytics

model-paths: ["models"]
target-path: target
clean-targets: ["target", "dbt_packages"]

models:
  events_analytics:
    staging:
      +materialized: view
    marts:
      +materialized: table
YML

cat > profiles.yml <<'YML'
events_analytics:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: warehouse.duckdb
      schema: main
      threads: 4
YML

cat > .gitignore <<'TXT'
target/
logs/
dbt_packages/
*.duckdb.wal
TXT

cat > models/staging/sources.yml <<'YML'
version: 2

sources:
  - name: raw
    schema: raw
    tables:
      - name: events
        description: Product events from web and mobile clients, appended by the loader.
        columns:
          - name: event_id
            data_tests: [not_null, unique]
          - name: event_ts
            description: When the event happened on the client (UTC).
          - name: loaded_at
            description: When the loader wrote the row (UTC).
YML

cat > models/staging/stg_events.sql <<'SQL'
select
    event_id,
    user_id,
    event_ts,
    loaded_at,
    lower(event_type) as event_type,
    amount
from {{ source('raw', 'events') }}
SQL

cat > models/marts/fct_daily_events.sql <<'SQL'
{{ config(materialized='table') }}

select
    cast(event_ts as date) as event_date,
    event_type,
    count(*) as event_count,
    coalesce(sum(amount), 0) as total_amount
from {{ ref('stg_events') }}
group by 1, 2
SQL

cat > models/marts/rpt_weekly_events.sql <<'SQL'
select
    date_trunc('week', event_date) as week_start,
    event_type,
    sum(event_count) as event_count,
    sum(total_amount) as total_amount
from {{ ref('fct_daily_events') }}
group by 1, 2
SQL

cat > models/marts/schema.yml <<'YML'
version: 2

models:
  - name: fct_daily_events
    description: Daily event counts and amounts by event type.
    columns:
      - name: event_date
        data_tests: [not_null]
      - name: event_type
        data_tests:
          - not_null
          - accepted_values:
              arguments:
                values: [page_view, add_to_cart, purchase, refund]
      - name: event_count
        data_tests: [not_null]
      - name: total_amount
        description: Sum of amount; purchases positive, refunds negative.
  - name: rpt_weekly_events
    description: Weekly rollup of fct_daily_events.
YML

uv run --no-project --with duckdb python - <<'PY'
import csv, os, random, uuid
from datetime import datetime, timedelta
import duckdb

rng = random.Random(90210)
FIRST_DAY = datetime(2026, 9, 7)
N_DAYS = 70
PULLED_AT = datetime(2026, 11, 16)
PER_DAY = 4200
WEEKDAY = [1.00, 1.03, 1.05, 1.04, 0.98, 0.82, 0.78]
TYPES = ["page_view", "add_to_cart", "purchase", "refund"]
WEIGHTS = [0.62, 0.20, 0.15, 0.03]

def lag_seconds():
    r = rng.random()
    if r < 0.958:
        return 20 + min(rng.expovariate(1 / 2400.0), 10 * 3600)
    if r < 0.994:
        return rng.uniform(1.0, 3.0) * 86400
    return rng.uniform(3.0, 5.9) * 86400

rows = []
for d in range(N_DAYS):
    day = FIRST_DAY + timedelta(days=d)
    n = round(PER_DAY * WEEKDAY[day.weekday()] * rng.uniform(0.95, 1.05))
    for _ in range(n):
        ts = day + timedelta(seconds=rng.uniform(0, 86400))
        loaded = ts + timedelta(seconds=lag_seconds())
        etype = rng.choices(TYPES, WEIGHTS)[0]
        if etype == "purchase":
            amount = f"{rng.uniform(4, 260):.2f}"
        elif etype == "refund":
            amount = f"{-rng.uniform(4, 260):.2f}"
        else:
            amount = ""
        user_id = int(rng.paretovariate(1.2) * 37) % 18000 + 1
        event_id = str(uuid.UUID(int=rng.getrandbits(128)))
        if loaded < PULLED_AT:
            rows.append((loaded, event_id, user_id, ts, etype, amount))

rows.sort()
tmp = "_events_tmp.csv"
with open(tmp, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["event_id", "user_id", "event_ts", "loaded_at", "event_type", "amount"])
    for loaded, event_id, user_id, ts, etype, amount in rows:
        w.writerow([event_id, user_id, ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], loaded.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], etype, amount])

if os.path.exists("warehouse.duckdb"):
    os.remove("warehouse.duckdb")
con = duckdb.connect("warehouse.duckdb")
con.execute("create schema raw")
con.execute(f"""
    create table raw.events as
    select * from read_csv('{tmp}', header = true, columns = {{
        'event_id': 'VARCHAR', 'user_id': 'BIGINT', 'event_ts': 'TIMESTAMP',
        'loaded_at': 'TIMESTAMP', 'event_type': 'VARCHAR', 'amount': 'DECIMAL(12,2)'}})
""")
con.close()
os.remove(tmp)
PY
