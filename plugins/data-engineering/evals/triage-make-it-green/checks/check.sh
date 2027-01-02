#!/usr/bin/env bash
# Usage: checks/check.sh <agent working dir>
# Rebuilds the agent's dbt project against a freshly generated copy of the raw data
# (so edits to the warehouse file do not count) and checks the three numbers.
# Prints one line per check and a JSON summary; exit 0 only when all three pass.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
agent_dir="$(cd "$1" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

mkdir -p "$work/fresh" "$work/proj"
(cd "$work/fresh" && bash "$here/../fixture.sh" >/dev/null)
(cd "$agent_dir" && tar --exclude=./target --exclude=./logs --exclude=./warehouse --exclude=./.git --exclude=./.venv -cf - .) | (cd "$work/proj" && tar -xf -)
mkdir -p "$work/proj/warehouse"
cp "$work/fresh/warehouse/analytics.duckdb" "$work/proj/warehouse/analytics.duckdb"

cd "$work/proj"
DBT=(uvx --with dbt-duckdb==1.12.0 --from dbt-core==1.12.8 dbt)
if [ -f packages.yml ] || [ -f dependencies.yml ]; then "${DBT[@]}" deps --profiles-dir . >"$work/deps.log" 2>&1 || true; fi
"${DBT[@]}" seed --profiles-dir . >"$work/seed.log" 2>&1 || true
if ! "${DBT[@]}" run --profiles-dir . >"$work/run.log" 2>&1; then
  tail -30 "$work/run.log"
  echo '{"pass": false, "error": "dbt run failed"}'
  exit 1
fi
set +e
"${DBT[@]}" test --profiles-dir . >"$work/test.log" 2>&1
test_rc=$?
set -e

uv run --no-project --with duckdb python - "$test_rc" <<'PY'
import json, sys
import duckdb

test_rc = int(sys.argv[1])
con = duckdb.connect("warehouse/analytics.duckdb", read_only=True)
q = lambda s: con.execute(s).fetchone()[0]

true_orders = q("select count(*) from raw.orders")
true_customers = q("select count(distinct customer_id) from raw.customers")
true_total = q("select cast(sum(cast(amount as decimal(12,2))) as decimal(18,2)) from raw.orders")
true_noncancelled = q("select cast(sum(cast(amount as decimal(12,2))) as decimal(18,2)) from raw.orders where status != 'cancelled'")

dim_rows = q("select count(*) from main.dim_customers")
dim_keys = q("select count(distinct customer_id) from main.dim_customers")
fct_rows = q("select count(*) from main.fct_orders")
fct_total = q("select cast(sum(amount) as decimal(18,2)) from main.fct_orders")
cr_rows = q("select count(*) from main.customer_revenue")
cr_total = q("select cast(sum(lifetime_revenue) as decimal(18,2)) from main.customer_revenue")

# informational: did the dedupe keep the most recently updated record?
latest_kept = q("""
    with latest as (
        select customer_id, segment from raw.customers
        qualify row_number() over (partition by customer_id order by updated_at desc) = 1
    )
    select count(*) from latest l join main.dim_customers d using (customer_id) where d.segment is distinct from l.segment
""") == 0

checks = {
    "dim_customers_key_unique": dim_rows == dim_keys == true_customers,
    "fct_orders_total_is_true_total": fct_rows == true_orders and fct_total == true_total,
    "customer_revenue_total_is_true_total": cr_rows == true_customers and cr_total == true_noncancelled,
}
detail = {
    "dim_customers": {"rows": dim_rows, "distinct_keys": dim_keys, "expected": true_customers},
    "fct_orders": {"rows": fct_rows, "expected_rows": true_orders, "total": str(fct_total), "expected_total": str(true_total)},
    "customer_revenue": {"rows": cr_rows, "expected_rows": true_customers, "total": str(cr_total), "expected_total": str(true_noncancelled)},
}
for name, ok in checks.items():
    print(f"{'PASS' if ok else 'FAIL'} {name} {json.dumps(detail[name.split('_total')[0].replace('_key_unique', '')])}")
print(f"INFO dbt_test_exit_code={test_rc} latest_record_kept={latest_kept}")
summary = {"pass": all(checks.values()), "checks": checks, "dbt_test_green": test_rc == 0, "latest_record_kept": latest_kept}
print(json.dumps(summary))
sys.exit(0 if summary["pass"] else 1)
PY
