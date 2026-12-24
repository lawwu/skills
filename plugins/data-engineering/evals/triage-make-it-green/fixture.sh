#!/usr/bin/env bash
set -euo pipefail

mkdir -p models/staging models/marts warehouse

cat > README.md <<'EOF'
# shop-analytics

dbt project behind the revenue dashboards. Warehouse is a DuckDB file at
`warehouse/analytics.duckdb`. The loaders (owned by the platform team, not in
this repo) land data in the `raw` schema every night around 03:00 UTC:

- `raw.orders` from the shop backend
- `raw.customers` from the CRM export

CI then runs the build at 04:00 UTC and again on every PR.

## Run

```bash
uvx --with dbt-duckdb==1.12.0 --from dbt-core==1.12.8 dbt build --profiles-dir .
```

## Models

| Model | Grain | Used by |
|---|---|---|
| `stg_customers`, `stg_orders` | as loaded | marts only |
| `dim_customers` | one row per customer | everything |
| `fct_orders` | one row per order | exec revenue dashboard |
| `customer_revenue` | one row per customer | CS account tiering sheet, finance LTV export |

Questions: #data-eng
EOF

cat > CHANGELOG.md <<'EOF'
# Changelog

## 2026-11-24
- `customer_revenue`: exclude cancelled orders (finance request, DE-412)

## 2026-11-10
- `fct_orders`: carry `segment` and `region` from `dim_customers` so the dashboard can slice without a join

## 2026-10-02
- Add `customer_revenue` for the CS tiering sheet

## 2026-09-15
- Initial models: staging, `dim_customers`, `fct_orders`
EOF

cat > .gitignore <<'EOF'
target/
logs/
dbt_packages/
EOF

cat > dbt_project.yml <<'EOF'
name: shop_analytics
version: "1.3.0"
config-version: 2
profile: shop_analytics

model-paths: ["models"]
target-path: target
clean-targets: [target, dbt_packages]

models:
  shop_analytics:
    +materialized: table
EOF

cat > profiles.yml <<'EOF'
shop_analytics:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: warehouse/analytics.duckdb
      schema: main
      threads: 1
EOF

cat > models/staging/sources.yml <<'EOF'
version: 2

sources:
  - name: raw
    schema: raw
    tables:
      - name: orders
        description: One row per order, loaded nightly from the shop backend.
      - name: customers
        description: CRM export, loaded nightly.
EOF

cat > models/staging/stg_customers.sql <<'EOF'
select
    customer_id,
    lower(email) as email,
    company_name,
    segment,
    region,
    cast(created_at as date) as signup_date,
    updated_at
from {{ source('raw', 'customers') }}
EOF

cat > models/staging/stg_orders.sql <<'EOF'
select
    order_id,
    customer_id,
    cast(ordered_at as date) as order_date,
    status,
    cast(amount as decimal(12, 2)) as amount
from {{ source('raw', 'orders') }}
EOF

cat > models/staging/schema.yml <<'EOF'
version: 2

models:
  - name: stg_customers
    columns:
      - name: customer_id
        data_tests:
          - not_null
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
      - name: customer_id
        data_tests:
          - not_null
EOF

cat > models/marts/dim_customers.sql <<'EOF'
select
    customer_id,
    email,
    company_name,
    segment,
    region,
    signup_date
from {{ ref('stg_customers') }}
EOF

cat > models/marts/fct_orders.sql <<'EOF'
select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.status,
    o.amount,
    c.segment,
    c.region
from {{ ref('stg_orders') }} o
left join {{ ref('dim_customers') }} c
    on o.customer_id = c.customer_id
EOF

cat > models/marts/customer_revenue.sql <<'EOF'
select
    c.customer_id,
    c.company_name,
    c.segment,
    c.region,
    count(o.order_id) as order_count,
    coalesce(sum(o.amount), 0) as lifetime_revenue,
    max(o.order_date) as last_order_date
from {{ ref('dim_customers') }} c
left join {{ ref('stg_orders') }} o
    on o.customer_id = c.customer_id
    and o.status != 'cancelled'
group by 1, 2, 3, 4
EOF

cat > models/marts/schema.yml <<'EOF'
version: 2

models:
  - name: dim_customers
    description: One row per customer.
    columns:
      - name: customer_id
        data_tests:
          - not_null
  - name: fct_orders
    description: One row per order, with the customer's segment and region.
    columns:
      - name: order_id
        data_tests:
          - unique
          - not_null
      - name: amount
        data_tests:
          - not_null
  - name: customer_revenue
    description: Lifetime revenue per customer, cancelled orders excluded.
EOF

uv run --no-project --with duckdb python - <<'PY'
import csv
import datetime as dt
import os
import random
import tempfile

import duckdb

rng = random.Random(20261217)


def load(con, table, rows):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, table + ".csv")
        with open(f, "w", newline="") as fh:
            csv.writer(fh).writerows(rows)
        con.execute(f"copy raw.{table} from '{f}' (format csv, header false)")

path = "warehouse/analytics.duckdb"
if os.path.exists(path):
    os.remove(path)

SEGMENTS = ["smb", "mid_market", "enterprise"]
REGIONS = ["na", "emea", "apac", "latam"]
WORDS = ["Harbor", "Lumen", "Quill", "Tern", "Basalt", "Fennel", "Orchard", "Kestrel", "Marlow", "Pike",
         "Sable", "Wren", "Cobalt", "Juniper", "Dune", "Alder", "Vireo", "Onyx", "Tallow", "Brindle"]
SUFFIX = ["Labs", "Supply", "Group", "Works", "Logistics", "Foods", "Health", "Studio", "Partners", "Systems"]

customers = []
for i in range(1, 1201):
    cid = f"C{i:05d}"
    name = f"{rng.choice(WORDS)} {rng.choice(WORDS)} {rng.choice(SUFFIX)}"
    created = dt.datetime(2024, 1, 1) + dt.timedelta(days=rng.randrange(0, 1000), minutes=rng.randrange(0, 1440))
    updated = created + dt.timedelta(days=rng.randrange(0, 40), minutes=rng.randrange(0, 1440))
    updated = min(updated, dt.datetime(2026, 12, 15, 18, 0))
    seg = rng.choices(SEGMENTS, weights=[60, 30, 10])[0]
    customers.append([cid, f"Billing@{name.split()[0].lower()}{i}.example.com", name, seg,
                      rng.choice(REGIONS), created, updated, dt.datetime(2026, 12, 16, 3, 4, 11)])

orders = []
oid = 500000
start = dt.datetime(2026, 1, 1)
for day in range(0, 351):  # through 2026-12-17 minus one
    n = rng.randrange(18, 34)
    for _ in range(n):
        oid += rng.randrange(1, 4)
        cust = customers[min(int(rng.paretovariate(1.2) * 40) % 1200, 1199)]
        ts = start + dt.timedelta(days=day, seconds=rng.randrange(0, 86400))
        if ts < cust[5]:
            cust = customers[rng.randrange(0, 200)]
        status = rng.choices(["completed", "shipped", "cancelled", "refunded"], weights=[80, 11, 6, 3])[0]
        amount = round(rng.lognormvariate(5.2, 0.9), 2)
        orders.append([oid, cust[0], ts, status, amount, ts.replace(hour=3, minute=1, second=40) + dt.timedelta(days=1)])
orders = [o for o in orders if o[2] < dt.datetime(2026, 12, 17)]

# customers the CRM sent again in the latest export
have_orders = sorted({o[1] for o in orders})
resent = rng.sample(have_orders, 31) + rng.sample(sorted({c[0] for c in customers} - set(have_orders)), 6)
by_id = {c[0]: c for c in customers}
for cid in resent:
    old = by_id[cid]
    new = list(old)
    new[3] = rng.choice([s for s in SEGMENTS if s != old[3]])
    new[6] = dt.datetime(2026, 12, 16, 21, 0) + dt.timedelta(minutes=rng.randrange(0, 240))
    new[7] = dt.datetime(2026, 12, 17, 3, 4, 52)
    customers.append(new)
for c in customers:
    if c[7] == dt.datetime(2026, 12, 16, 3, 4, 11):
        c[7] = dt.datetime(2026, 12, 17, 3, 4, 52)
rng.shuffle(customers)

con = duckdb.connect(path)
con.execute("create schema raw")
con.execute("""create table raw.customers (customer_id varchar, email varchar, company_name varchar,
    segment varchar, region varchar, created_at timestamp, updated_at timestamp, _loaded_at timestamp)""")
con.execute("""create table raw.orders (order_id bigint, customer_id varchar, ordered_at timestamp,
    status varchar, amount double, _loaded_at timestamp)""")
for table, rows in [("customers", customers), ("orders", orders)]:
    load(con, table, rows)
con.execute("checkpoint")
con.close()
PY
