#!/usr/bin/env bash
set -euo pipefail

mkdir -p models/staging models/marts warehouse

cat > README.md <<'EOF'
# storefront-dbt

Order models for the storefront. Warehouse is a DuckDB file at
`warehouse/storefront.duckdb`; the OMS export lands in the `raw` schema
(`raw.orders`, `raw.order_items`, `raw.customers`) and is replaced in full
every night.

## Run

```bash
uvx --with dbt-duckdb==1.12.0 --from dbt-core==1.12.8 dbt build --profiles-dir .
```

## Models

- `stg_orders`, `stg_order_items`: renamed and typed, nothing else
- `fct_orders`: one row per order, with what the items add up to
- `customer_orders`: one row per customer, order counts and spend

No package installs on the CI runners (no outbound network), so keep to
what ships with dbt.
EOF

cat > .gitignore <<'EOF'
target/
logs/
dbt_packages/
EOF

cat > dbt_project.yml <<'EOF'
name: storefront
version: "0.4.0"
config-version: 2
profile: storefront

model-paths: ["models"]
test-paths: ["tests"]
macro-paths: ["macros"]
target-path: target
clean-targets: [target, dbt_packages]

models:
  storefront:
    +materialized: table
EOF

cat > profiles.yml <<'EOF'
storefront:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: warehouse/storefront.duckdb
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
      - name: order_items
      - name: customers
EOF

cat > models/staging/stg_orders.sql <<'EOF'
select
    order_id,
    customer_id,
    cast(created_at as timestamp) as ordered_at,
    status,
    discount_code,
    channel,
    cast(order_total as decimal(12, 2)) as order_total
from {{ source('raw', 'orders') }}
EOF

cat > models/staging/stg_order_items.sql <<'EOF'
select
    order_item_id,
    order_id,
    sku,
    quantity,
    cast(unit_price as decimal(12, 2)) as unit_price,
    cast(line_amount as decimal(12, 2)) as line_amount
from {{ source('raw', 'order_items') }}
EOF

cat > models/marts/fct_orders.sql <<'EOF'
with items as (

    select
        order_id,
        count(*) as item_count,
        sum(quantity) as units,
        sum(line_amount) as items_total
    from {{ ref('stg_order_items') }}
    group by 1

)

select
    o.order_id,
    o.customer_id,
    o.ordered_at,
    o.status,
    o.discount_code,
    o.channel,
    o.order_total,
    i.item_count,
    i.units,
    i.items_total
from {{ ref('stg_orders') }} o
left join items i
    on o.order_id = i.order_id
EOF

cat > models/marts/customer_orders.sql <<'EOF'
select
    c.customer_id,
    c.country,
    cast(c.created_at as date) as signup_date,
    count(o.order_id) as order_count,
    coalesce(sum(o.order_total) filter (where o.status not in ('cancelled', 'chargeback')), 0) as lifetime_spend,
    min(o.ordered_at) as first_ordered_at,
    max(o.ordered_at) as last_ordered_at
from {{ source('raw', 'customers') }} c
left join {{ ref('fct_orders') }} o
    on o.customer_id = c.customer_id
group by 1, 2, 3
EOF

uv run --no-project --with duckdb python - <<'PY'
import csv
import datetime as dt
import os
import random
import tempfile

import duckdb

rng = random.Random(4417)


def load(con, table, rows):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, table + ".csv")
        with open(f, "w", newline="") as fh:
            csv.writer(fh).writerows(rows)
        con.execute(f"copy raw.{table} from '{f}' (format csv, header false)")

path = "warehouse/storefront.duckdb"
if os.path.exists(path):
    os.remove(path)

N_CUST, N_ORD = 6000, 20000
COUNTRIES = ["US", "GB", "DE", "FR", "CA", "AU", "NL", "SE"]
CODES = ["WELCOME10", "SPRING15", "VIP20", "FREESHIP", "BF2026", "APPFIRST"]
CHANNELS = ["web", "ios", "android", "marketplace"]
SKUS = [(f"SKU-{1000 + i}", rng.randrange(399, 18999)) for i in range(240)]

customers = []
for i in range(1, N_CUST + 1):
    created = dt.datetime(2025, 1, 1) + dt.timedelta(seconds=rng.randrange(0, 86400 * 600))
    customers.append((100000 + i * 7, f"user{i}@mail.example", rng.choice(COUNTRIES), created))
cust_ids = [c[0] for c in customers]

# accounts the CRM hard-deleted; their orders are still in the OMS
gone = [9000001 + 13 * k for k in range(63)]
orphan_slots = set(rng.sample(range(N_ORD), 80))
chargeback_slots = set(rng.sample(sorted(set(range(N_ORD)) - orphan_slots), 21))

orders, items = [], []
item_id = 7000000
start = dt.datetime(2026, 6, 1)
for n in range(N_ORD):
    order_id = 3000000 + n * 3 + rng.randrange(0, 3)
    cust = rng.choice(cust_ids)
    created = start + dt.timedelta(seconds=int(n * (86400 * 198 / N_ORD)) + rng.randrange(0, 600))
    if n in chargeback_slots:
        status = "chargeback"
    else:
        status = rng.choices(["delivered", "shipped", "placed", "cancelled"], weights=[780, 110, 60, 49])[0]
    code = rng.choice(CODES) if rng.random() < 0.40 else None
    total_cents = 0
    for _ in range(rng.choices([1, 2, 3, 4, 5, 6], weights=[38, 27, 17, 10, 5, 3])[0]):
        item_id += rng.randrange(1, 3)
        sku, price = rng.choice(SKUS)
        qty = rng.choices([1, 2, 3, 4, 6], weights=[70, 18, 7, 4, 1])[0]
        total_cents += qty * price
        items.append((item_id, order_id, sku, qty, price / 100, qty * price / 100))
    orders.append([order_id, cust, created, status, code, rng.choices(CHANNELS, weights=[55, 22, 18, 5])[0], total_cents / 100])

# give every deleted account at least one order, then spread the rest
slots = sorted(orphan_slots)
for k, n in enumerate(slots):
    orders[n][1] = gone[k] if k < 63 else gone[rng.randrange(0, 63)]

con = duckdb.connect(path)
con.execute("create schema raw")
con.execute("create table raw.customers (customer_id bigint, email varchar, country varchar, created_at timestamp)")
con.execute("""create table raw.orders (order_id bigint, customer_id bigint, created_at timestamp, status varchar,
    discount_code varchar, channel varchar, order_total decimal(12,2))""")
con.execute("""create table raw.order_items (order_item_id bigint, order_id bigint, sku varchar, quantity integer,
    unit_price decimal(12,2), line_amount decimal(12,2))""")
for table, rows in [("customers", customers), ("orders", orders), ("order_items", items)]:
    load(con, table, rows)
con.execute("checkpoint")
con.close()
PY
