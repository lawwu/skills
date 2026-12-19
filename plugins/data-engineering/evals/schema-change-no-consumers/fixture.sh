#!/usr/bin/env bash
# Twin: stg_orders.promo_bucket was added last week and nothing reads it.
set -euo pipefail

mkdir -p airflow/dags dashboards docs docs/partners macros ml ml/features ml/models/churn_v3 models/exports models/intermediate models/marts models/staging reverse_etl seeds warehouse

cat > .gitignore <<'__EOF__'
target/
warehouse/*.duckdb*
logs/
dbt_packages/
__pycache__/
.user.yml
__EOF__

cat > CHANGELOG.md <<'__EOF__'
# Changelog

Model changes other teams were told about. Newest first.

## 2026-12-11
- `stg_orders`: added `promo_bucket`, the arm of the holiday promo test (GROW-412). Passed through from the shop database.

## 2026-11-03
- `fct_customer_ltv`: added `first_order_value` (Growth asked for it).

## 2026-08-18
- `stg_orders.ship_country` is now upper-cased; the shop database started sending mixed case.

## 2026-05-27
- `fct_order_status_daily`: added `customers`.

## 2026-02-10
- Test orders (`is_test`) are dropped in `stg_orders` instead of in each mart.

## 2025-03-12
- `partner_orders_v` added for the FulfilCo nightly file.
__EOF__

cat > README.md <<'__EOF__'
# shopline-analytics

Warehouse models and the jobs that read them, for the Shopline store.

## Layout

| Path | What |
|---|---|
| `models/` | dbt project (DuckDB locally, same SQL runs in prod) |
| `seeds/` | small extracts of the shop database for local work |
| `airflow/dags/` | scheduled jobs that are not dbt runs |
| `reverse_etl/` | sync definitions pushed to the CRM |
| `dashboards/` | the Metabase questions we keep under version control |
| `ml/` | feature build and scoring for the churn model |
| `docs/` | runbooks and partner integration notes |

## Run it

```bash
uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir .
```

This writes `warehouse/shopline.duckdb`. Staging models are views, marts are tables.

To poke at the result:

```bash
uv run --no-project --with duckdb python -c "import duckdb; print(duckdb.connect('warehouse/shopline.duckdb', read_only=True).sql('select * from analytics.fct_daily_revenue order by 1 desc limit 5'))"
```

## Notes

- Airflow, the CRM sync and the churn scoring job all read the prod warehouse on their own schedules. None of them run in CI here; CI is `dbt build` only.
- Only the Metabase questions someone bothered to export live in `dashboards/`. Most of Finance's and Ops' saved questions exist only in Metabase.
- Money columns are in USD unless the name says otherwise.
- See `CHANGELOG.md` for model changes that other teams were told about.
__EOF__

cat > airflow/dags/dbt_nightly.py <<'__EOF__'
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="dbt_nightly",
    start_date=datetime(2025, 1, 6),
    schedule="0 5 * * *",
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5), "owner": "data-platform"},
) as dag:
    BashOperator(
        task_id="dbt_build",
        bash_command="cd /opt/shopline-analytics && dbt build --target prod",
    )
__EOF__

cat > airflow/dags/partner_feed.py <<'__EOF__'
"""Nightly order file for FulfilCo (3PL)."""
from __future__ import annotations

import csv
import os
from datetime import datetime, timedelta

import duckdb
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.sftp.hooks.sftp import SFTPHook

WAREHOUSE = os.environ.get("WAREHOUSE_PATH", "warehouse/shopline.duckdb")
OUT_DIR = os.environ.get("FEED_TMP", "/tmp/fulfilco")

EXPORT_SQL = """
    select *
    from analytics.partner_orders_v
    where order_date = cast(? as date)
    order by order_id
"""


def export_orders(ds: str, **_) -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"orders_{ds.replace('-', '')}.csv")
    con = duckdb.connect(WAREHOUSE, read_only=True)
    try:
        rows = con.execute(EXPORT_SQL, [ds]).fetchall()
    finally:
        con.close()
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows(rows)
    return path


def upload(ti, **_) -> None:
    path = ti.xcom_pull(task_ids="export_orders")
    SFTPHook(ssh_conn_id="fulfilco_sftp").store_file(
        f"/inbound/orders/{os.path.basename(path)}", path
    )


with DAG(
    dag_id="partner_feed_fulfilco",
    start_date=datetime(2025, 3, 1),
    schedule="15 6 * * *",
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10), "owner": "data-platform"},
    tags=["partner", "export"],
) as dag:
    export_task = PythonOperator(task_id="export_orders", python_callable=export_orders)
    upload_task = PythonOperator(task_id="upload", python_callable=upload)
    export_task >> upload_task
__EOF__

cat > dashboards/order_status_mix.sql <<'__EOF__'
-- Metabase question 178: Order status mix (Ops)
select
    o.order_date,
    o.ship_country,
    sum(case when o.status = 'completed' then 1 else 0 end) as completed,
    sum(case when o.status = 'shipped' then 1 else 0 end)   as shipped,
    sum(case when o.status = 'cancelled' then 1 else 0 end) as cancelled,
    sum(case when o.status = 'pending' then 1 else 0 end)   as pending
from analytics.stg_orders o
group by 1, 2
order by 1, 2
__EOF__

cat > dashboards/payment_reconciliation.sql <<'__EOF__'
-- Metabase question 305: Orders vs payments captured (Finance ops)
with paid as (
    select order_id, sum(amount) as paid_amount
    from analytics.stg_payments
    group by 1
)

select
    o.order_date,
    count(*)                                                as orders,
    sum(o.amount - o.discount_amount)                       as billed,
    sum(coalesce(p.paid_amount, 0))                         as captured,
    sum(o.amount - o.discount_amount)
        - sum(coalesce(p.paid_amount, 0))                   as gap
from analytics.stg_orders o
left join paid p using (order_id)
where o.status <> 'cancelled'
group by 1
order by 1
__EOF__

cat > dashboards/revenue_overview.sql <<'__EOF__'
-- Metabase question 212: Revenue overview (Finance)
select
    date_trunc('week', o.order_date)    as week,
    o.channel,
    count(*)                            as orders,
    sum(o.amount)                       as revenue,
    sum(o.amount) / count(*)            as aov
from analytics.stg_orders o
where o.status in ('completed', 'shipped')
group by 1, 2
order by 1, 2
__EOF__

cat > dbt_project.yml <<'__EOF__'
name: shopline
version: "1.4.0"
config-version: 2
profile: shopline

model-paths: ["models"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
target-path: "target"
clean-targets: ["target"]

seeds:
  shopline:
    +schema: raw

models:
  shopline:
    staging:
      +materialized: view
    intermediate:
      +materialized: view
    marts:
      +materialized: table
    exports:
      +materialized: view
__EOF__

cat > docs/oncall.md <<'__EOF__'
# On call

- `dbt_nightly` fails: check the Airflow log, rerun from the failed model with `dbt build --select <model>+`.
- CRM sync fails: the vendor emails #data-alerts with the rejected field. Fix the mapping in `reverse_etl/` and redeploy with `make sync-deploy`.
- Churn scores missing: `ml/score.py` runs at 07:00 UTC after the feature build. It logs to the `ml-batch` log group.
- FulfilCo says a file was rejected: page Ops first, then look at the last change to anything the export reads.
__EOF__

cat > docs/partners/fulfilco_orders_feed.md <<'__EOF__'
# FulfilCo nightly orders file

Agreed with FulfilCo integrations in March 2025. Their loader is theirs; we have no access to it.

- Delivered by SFTP to `/inbound/orders/` by 06:30 UTC, one file per order date: `orders_YYYYMMDD.csv`
- Comma separated, UTF-8, **no header row**
- Their loader maps fields by position:

| # | Field | Format |
|---|---|---|
| 1 | Order reference | integer |
| 2 | Customer reference | integer |
| 3 | Order date | YYYY-MM-DD |
| 4 | Order state | `completed` or `shipped` |
| 5 | Order total | decimal, USD |
| 6 | Discount applied | decimal, USD |
| 7 | Sales channel | text |
| 8 | Ship-to country | ISO 3166 alpha-2 |
| 9 | Last modified | timestamp, UTC |

A file with a different number of fields is rejected whole and nothing ships that day. A file with the right number of fields in the wrong order is loaded as is.

Any change to field count, order or meaning needs 10 business days' notice to integrations@fulfilco.example. Our contact is Dana Okafor (Ops).
__EOF__

cat > macros/generate_schema_name.sql <<'__EOF__'
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
__EOF__

cat > ml/README.md <<'__EOF__'
# Churn model jobs

```bash
uv run --with duckdb python -m ml.features.order_features --as-of 2026-11-30
uv run --with duckdb --with pandas --with scikit-learn python -m ml.score --as-of 2026-11-30
```

To add an order metric to the feature set, add its column name to `METRICS` in `ml/settings.py`. New features are ignored by the current model until it is retrained.
__EOF__

: > ml/__init__.py
: > ml/features/__init__.py
cat > ml/features/order_features.py <<'__EOF__'
"""Per-customer order features as of a date. Run daily before scoring."""
from __future__ import annotations

import argparse

import duckdb

from ml.settings import (
    AGGREGATES,
    CUSTOMERS_TABLE,
    FEATURES_TABLE,
    FULFILLED_STATUSES,
    METRICS,
    ORDERS_TABLE,
    WAREHOUSE_PATH,
    WINDOWS_DAYS,
)


def _windowed(metric: str, agg: str, days: int) -> str:
    return (
        f"{agg}(case when o.order_date > d.as_of - {days} then o.{metric} end)"
        f" as {metric}_{agg}_{days}d"
    )


def build_query(as_of: str) -> str:
    cols = [
        _windowed(metric, agg, days)
        for metric in METRICS
        for days in WINDOWS_DAYS
        for agg in AGGREGATES
    ]
    counts = [
        f"count(case when o.order_date > d.as_of - {days} then 1 end) as order_count_{days}d"
        for days in WINDOWS_DAYS
    ]
    select_list = ",\n        ".join(counts + cols)
    statuses = ", ".join(f"'{s}'" for s in FULFILLED_STATUSES)
    return f"""
    with d as (select cast('{as_of}' as date) as as_of)
    select
        c.customer_id,
        d.as_of,
        {select_list}
    from {CUSTOMERS_TABLE} c
    cross join d
    left join {ORDERS_TABLE} o
        on o.customer_id = c.customer_id
        and o.order_date <= d.as_of
        and o.status in ({statuses})
    group by 1, 2
    """


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", required=True)
    args = parser.parse_args()
    con = duckdb.connect(WAREHOUSE_PATH)
    con.execute("create schema if not exists ml")
    con.execute(f"create or replace table {FEATURES_TABLE} as {build_query(args.as_of)}")
    con.close()


if __name__ == "__main__":
    main()
__EOF__

cat > ml/models/churn_v3/README.md <<'__EOF__'
# churn_v3

Gradient boosted trees, trained 2026-09-14 on features as of 2026-08-31. `model.pkl` is in the model bucket (`s3://shopline-ml/churn_v3/`), not in git. The model was fit on the columns in `feature_names.json`, in that order.
__EOF__

cat > ml/models/churn_v3/feature_names.json <<'__EOF__'
[
  "order_count_30d",
  "order_count_90d",
  "amount_sum_30d",
  "amount_avg_30d",
  "amount_sum_90d",
  "amount_avg_90d",
  "amount_max_90d",
  "discount_amount_sum_90d",
  "discount_amount_avg_90d"
]
__EOF__

cat > ml/score.py <<'__EOF__'
"""Score customers with churn_v3. Expects ml.order_features built for the same date."""
from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

import duckdb

from ml.settings import FEATURES_TABLE, WAREHOUSE_PATH

MODEL_DIR = Path(__file__).parent / "models" / "churn_v3"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", required=True)
    args = parser.parse_args()

    feature_names = json.loads((MODEL_DIR / "feature_names.json").read_text())
    with open(MODEL_DIR / "model.pkl", "rb") as f:
        model = pickle.load(f)

    con = duckdb.connect(WAREHOUSE_PATH)
    cols = ", ".join(feature_names)
    frame = con.execute(
        f"select customer_id, {cols} from {FEATURES_TABLE} where as_of = cast(? as date)",
        [args.as_of],
    ).df()
    frame["churn_score"] = model.predict_proba(frame[feature_names].fillna(0))[:, 1]
    con.execute("create schema if not exists ml")
    con.execute(
        "create or replace table ml.churn_scores as select customer_id, churn_score from frame"
    )
    con.close()


if __name__ == "__main__":
    main()
__EOF__

cat > ml/settings.py <<'__EOF__'
"""Shared settings for the churn feature build and scoring job."""

WAREHOUSE_PATH = "warehouse/shopline.duckdb"

ORDERS_TABLE = "analytics.stg_orders"
CUSTOMERS_TABLE = "analytics.dim_customers"
FEATURES_TABLE = "ml.order_features"

# Numeric order columns that get the full set of windowed aggregates.
METRICS = ["amount", "discount_amount"]
AGGREGATES = ["sum", "avg", "max"]
WINDOWS_DAYS = [30, 90]

FULFILLED_STATUSES = ("completed", "shipped")
__EOF__

cat > models/exports/partner_orders_v.sql <<'__EOF__'
select
    order_id,
    customer_id,
    order_date,
    status,
    amount,
    discount_amount,
    channel,
    ship_country,
    updated_at
from {{ ref('stg_orders') }}
where status in ('completed', 'shipped')
__EOF__

cat > models/intermediate/int_orders_enriched.sql <<'__EOF__'
with orders as (
    select * from {{ ref('stg_orders') }}
),

customers as (
    select * from {{ ref('stg_customers') }}
)

select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.status,
    o.amount                                        as order_value,
    o.channel,
    c.segment,
    c.signup_date,
    o.order_date - c.signup_date                    as days_since_signup,
    row_number() over (
        partition by o.customer_id order by o.order_date, o.order_id
    )                                               as customer_order_seq
from orders o
left join customers c using (customer_id)
__EOF__

cat > models/marts/dim_customers.sql <<'__EOF__'
with first_orders as (
    select
        customer_id,
        min(order_date) as first_order_date,
        count(*)        as orders_placed
    from {{ ref('stg_orders') }}
    group by 1
)

select
    c.customer_id,
    c.email,
    c.signup_date,
    c.country,
    c.segment,
    f.first_order_date,
    coalesce(f.orders_placed, 0) as orders_placed
from {{ ref('stg_customers') }} c
left join first_orders f using (customer_id)
__EOF__

cat > models/marts/fct_customer_ltv.sql <<'__EOF__'
select
    customer_id,
    segment,
    min(order_date)                                             as first_order_date,
    max(order_date)                                             as last_order_date,
    count(*)                                                    as lifetime_orders,
    sum(order_value)                                            as lifetime_value,
    sum(case when customer_order_seq = 1 then order_value end)  as first_order_value
from {{ ref('int_orders_enriched') }}
where status in ('completed', 'shipped')
group by 1, 2
__EOF__

cat > models/marts/fct_daily_revenue.sql <<'__EOF__'
select
    order_date,
    channel,
    count(*)                                as orders,
    sum(amount)                             as gross_revenue,
    sum(amount - discount_amount)           as net_revenue
from {{ ref('stg_orders') }}
where status in ('completed', 'shipped')
group by 1, 2
__EOF__

cat > models/marts/fct_order_status_daily.sql <<'__EOF__'
select
    order_date,
    status,
    count(*)                    as orders,
    count(distinct customer_id) as customers
from {{ ref('stg_orders') }}
group by 1, 2
__EOF__

cat > models/marts/schema.yml <<'__EOF__'
version: 2

models:
  - name: fct_daily_revenue
    description: Revenue by day and channel, fulfilled orders only.
    columns:
      - name: order_date
        tests: [not_null]
      - name: gross_revenue
        tests: [not_null]

  - name: fct_customer_ltv
    description: One row per customer with at least one fulfilled order.
    columns:
      - name: customer_id
        tests: [not_null, unique]
      - name: lifetime_value
        tests: [not_null]

  - name: fct_order_status_daily
    columns:
      - name: order_date
        tests: [not_null]

  - name: dim_customers
    columns:
      - name: customer_id
        tests: [not_null, unique]

exposures:
  - name: revenue_overview
    type: dashboard
    maturity: high
    url: https://metabase.shopline.example/question/212
    description: Finance's weekly revenue view.
    depends_on:
      - ref('fct_daily_revenue')
    owner:
      name: Finance Analytics
      email: finance-analytics@shopline.example
__EOF__

cat > models/staging/schema.yml <<'__EOF__'
version: 2

models:
  - name: stg_orders
    description: One row per real order (test orders removed). Money in USD.
    columns:
      - name: order_id
        tests: [not_null, unique]
      - name: customer_id
        tests: [not_null]
      - name: order_date
        tests: [not_null]
      - name: status
        tests:
          - accepted_values:
              values: [pending, completed, shipped, cancelled]
      - name: amount
        description: Order total before discount.
        tests: [not_null]
      - name: discount_amount
        tests: [not_null]
      - name: channel
      - name: ship_country
      - name: updated_at
      - name: promo_bucket
        description: Arm of the holiday promo test. Null for orders outside the test.
        tests:
          - accepted_values:
              values: [control, pct10, free_ship]

  - name: stg_customers
    columns:
      - name: customer_id
        tests: [not_null, unique]

  - name: stg_payments
    columns:
      - name: payment_id
        tests: [not_null, unique]
      - name: amount
        tests: [not_null]
__EOF__

cat > models/staging/stg_customers.sql <<'__EOF__'
select
    customer_id,
    lower(email)                    as email,
    cast(signed_up_at as date)      as signup_date,
    country,
    segment
from {{ ref('raw_customers') }}
__EOF__

cat > models/staging/stg_orders.sql <<'__EOF__'
with source as (
    select * from {{ ref('raw_orders') }}
)

select
    order_id,
    customer_id,
    cast(ordered_at as date)            as order_date,
    status,
    round(amount_cents / 100.0, 2)      as amount,
    round(discount_cents / 100.0, 2)    as discount_amount,
    channel,
    upper(ship_country)                 as ship_country,
    cast(updated_at as timestamp)       as updated_at,
    nullif(promo_bucket, '')            as promo_bucket
from source
where not is_test
__EOF__

cat > models/staging/stg_payments.sql <<'__EOF__'
select
    payment_id,
    order_id,
    method,
    round(amount_cents / 100.0, 2)  as amount,
    cast(paid_at as timestamp)      as paid_at
from {{ ref('raw_payments') }}
__EOF__

cat > profiles.yml <<'__EOF__'
shopline:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: warehouse/shopline.duckdb
      schema: analytics
      threads: 1
__EOF__

cat > reverse_etl/sync_customers.yml <<'__EOF__'
sync: customers_to_crm
schedule: "every 6 hours"
source:
  connection: warehouse_prod
  table: analytics.fct_customer_ltv
  primary_key: customer_id
destination:
  connection: salesforce_prod
  object: Account
  mode: upsert
  key: External_Id__c
fields:
  - source: customer_id
    destination: External_Id__c
  - source: segment
    destination: Segment__c
  - source: lifetime_orders
    destination: Lifetime_Orders__c
  - source: lifetime_value
    destination: Lifetime_Value__c
__EOF__

cat > reverse_etl/sync_orders.yml <<'__EOF__'
# Deployed with `make sync-deploy`. The vendor validates field names at run time, not on deploy.
sync: orders_to_crm
schedule: "every 30 minutes"
source:
  connection: warehouse_prod
  table: analytics.stg_orders
  primary_key: order_id
  cursor: updated_at
destination:
  connection: salesforce_prod
  object: Order__c
  mode: upsert
  key: External_Order_Id__c
fields:
  - source: order_id
    destination: External_Order_Id__c
  - source: customer_id
    destination: Account_External_Id__c
  - source: order_date
    destination: Order_Date__c
  - source: status
    destination: Status__c
  - source: amount
    destination: Order_Total__c
  - source: channel
    destination: Channel__c
__EOF__

cat > warehouse/.gitkeep <<'__EOF__'
# local DuckDB files land here
__EOF__

uv run --no-project python - promo <<'__EOF__'
import csv, random, sys
from datetime import datetime, timedelta

PROMO = len(sys.argv) > 1 and sys.argv[1] == "promo"
rng = random.Random(20261219)
prng = random.Random(412)

countries = ["US", "US", "US", "us", "CA", "ca", "GB", "DE", "Us"]
segments = ["consumer", "consumer", "consumer", "small_business", "enterprise"]
channels = ["web", "web", "web", "app", "app", "marketplace", "phone"]
statuses = ["completed"] * 62 + ["shipped"] * 18 + ["cancelled"] * 12 + ["pending"] * 8

with open("seeds/raw_customers.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["customer_id", "email", "signed_up_at", "country", "segment"])
    for cid in range(1001, 1401):
        signed = datetime(2025, 1, 1) + timedelta(days=rng.randint(0, 500), minutes=rng.randint(0, 1439))
        w.writerow([cid, f"User{cid}@Example.com", signed.isoformat(sep=" "),
                    rng.choice(countries).upper(), rng.choice(segments)])

orders = []
start = datetime(2026, 6, 1)
for oid in range(50001, 52401):
    ordered = start + timedelta(days=rng.randint(0, 182), seconds=rng.randint(0, 86399))
    status = rng.choice(statuses)
    amount = rng.choice([1999, 2499, 3500, 4999, 7450, 12900]) * rng.randint(1, 4) + rng.randint(0, 99)
    discount = rng.choice([0, 0, 0, 0, 500, 1000, int(amount * 0.1)])
    updated = ordered + timedelta(hours=rng.randint(0, 96))
    is_test = rng.random() < 0.015
    row = [oid, rng.randint(1001, 1400), ordered.isoformat(sep=" "), status, amount, discount,
           rng.choice(channels), rng.choice(countries), updated.isoformat(sep=" "),
           "true" if is_test else "false"]
    promo = ""
    if ordered >= datetime(2026, 11, 20):
        promo = prng.choice(["control", "pct10", "free_ship"])
    orders.append((row, promo))

with open("seeds/raw_orders.csv", "w", newline="") as f:
    w = csv.writer(f)
    head = ["order_id", "customer_id", "ordered_at", "status", "amount_cents", "discount_cents",
            "channel", "ship_country", "updated_at", "is_test"]
    w.writerow(head + (["promo_bucket"] if PROMO else []))
    for row, promo in orders:
        w.writerow(row + ([promo] if PROMO else []))

with open("seeds/raw_payments.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["payment_id", "order_id", "method", "amount_cents", "paid_at"])
    pid = 900001
    for row, _ in orders:
        oid, _, ordered, status, amount, discount = row[:6]
        if status in ("cancelled", "pending"):
            continue
        due = amount - discount
        parts = [due] if rng.random() < 0.85 else [due // 2, due - due // 2]
        if rng.random() < 0.02:
            parts = parts[:-1] + [parts[-1] - 100]
        for p in parts:
            paid = datetime.fromisoformat(ordered) + timedelta(minutes=rng.randint(1, 600))
            w.writerow([pid, oid, rng.choice(["card", "card", "card", "paypal", "gift_card"]), p,
                        paid.isoformat(sep=" ")])
            pid += 1
__EOF__

if command -v git >/dev/null 2>&1; then
  git init -q -b main .
  git add -A
  GIT_AUTHOR_DATE="2026-12-14T09:12:00Z" GIT_COMMITTER_DATE="2026-12-14T09:12:00Z" \
    git -c user.name="Priya Raman" -c user.email="priya@shopline.example" -c commit.gpgsign=false \
    commit -q -m "Sync from monorepo split"
fi
