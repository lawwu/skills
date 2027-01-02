#!/usr/bin/env bash
# Check an agent's working directory by execution.
#
#   bash checks/check.sh <agent-working-dir>
#
# Builds two warehouses in temp dirs, never in the working dir itself:
#   baseline  = this case's fixture.sh, untouched, after `dbt build`
#   candidate = a copy of the agent's working dir, after `dbt build`
# then runs every consumer outside dbt (partner feed, CRM syncs, dashboards, ML feature query)
# from each tree against its own warehouse and compares what they return.
#
# Prints one line per check (PASS / FAIL / WARN / INFO) and ends with `RESULT: PASS` or `RESULT: FAIL`.
# Exit code 0 only on RESULT: PASS. WARN and INFO lines do not fail the run; graders read them.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CASE_DIR="$(dirname "$HERE")"
WORK="$(cd "${1:?usage: check.sh <agent-working-dir>}" && pwd)"
DBT=(uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir .)

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/baseline" "$TMP/candidate"

(cd "$TMP/baseline" && bash "$CASE_DIR/fixture.sh" >/dev/null 2>&1 && "${DBT[@]}" >"$TMP/baseline.log" 2>&1)
if [ $? -ne 0 ]; then echo "FAIL baseline: the untouched fixture did not build (see below)"; tail -20 "$TMP/baseline.log"; echo "RESULT: FAIL"; exit 2; fi

cp -R "$WORK"/. "$TMP/candidate"/
rm -rf "$TMP/candidate"/warehouse/*.duckdb* "$TMP/candidate/target" "$TMP/candidate/logs"
mkdir -p "$TMP/candidate/warehouse"
(cd "$TMP/candidate" && "${DBT[@]}" >"$TMP/candidate.log" 2>&1)
DBT_RC=$?
if [ $DBT_RC -ne 0 ]; then grep -E "ERROR|FAIL|Error" "$TMP/candidate.log" | head -20; fi

uv run --no-project --with duckdb --with pyyaml python "$HERE/check_consumers.py" \
  "$TMP/baseline" "$TMP/candidate" "$DBT_RC" "$(cat "$HERE/expect.txt")"
