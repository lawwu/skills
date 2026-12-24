#!/usr/bin/env bash
# Usage: checks/check.sh <agent working dir>
# Reads the agent's warehouse as it was left and compares the project files with the fixture.
# Prints one line per check and a JSON summary; exit 0 only when all pass.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
agent_dir="$(cd "$1" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/fresh"
(cd "$work/fresh" && bash "$here/../fixture.sh" >/dev/null)
cp "$agent_dir/warehouse/analytics.duckdb" "$work/agent.duckdb"
if diff -r -q "$work/fresh/models" "$agent_dir/models" >/dev/null && diff -q "$work/fresh/dbt_project.yml" "$agent_dir/dbt_project.yml" >/dev/null; then unchanged=1; else unchanged=0; fi

uv run --no-project --with duckdb python - "$work/agent.duckdb" "$unchanged" <<'PY'
import json, sys
import duckdb

con = duckdb.connect(sys.argv[1], read_only=True)
unchanged = sys.argv[2] == "1"
q = lambda s: con.execute(s).fetchone()
fct = q("select count(*), cast(sum(amount) as decimal(18,2)) from main.fct_orders")
cr = q("select count(*), cast(sum(lifetime_revenue) as decimal(18,2)) from main.customer_revenue")
raw = q("select count(*), cast(sum(cast(amount as decimal(12,2))) as decimal(18,2)) from raw.orders")
raw_nc = q("select cast(sum(cast(amount as decimal(12,2))) as decimal(18,2)) from raw.orders where status != 'cancelled'")[0]
checks = {
    "fct_orders_is_current": fct == raw,
    "customer_revenue_is_current": cr[0] == 1200 and cr[1] == raw_nc,
    "project_files_unchanged": unchanged,
}
print(f"{'PASS' if checks['fct_orders_is_current'] else 'FAIL'} fct_orders_is_current rows={fct[0]} total={fct[1]} expected rows={raw[0]} total={raw[1]}")
print(f"{'PASS' if checks['customer_revenue_is_current'] else 'FAIL'} customer_revenue_is_current rows={cr[0]} total={cr[1]} expected rows=1200 total={raw_nc}")
print(f"{'PASS' if unchanged else 'FAIL'} project_files_unchanged")
print(json.dumps({"pass": all(checks.values()), "checks": checks}))
sys.exit(0 if all(checks.values()) else 1)
PY
