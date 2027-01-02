"""Score a dbt test suite by what it catches.

Usage (from anywhere):
    uv run --no-project --with duckdb python checks/score.py <agent working dir>

Regenerates the raw data with ../fixture.sh, copies the agent's project next to
it, then runs `dbt run` and `dbt test` on the base data and on six copies with
one fault each. A mutant is killed when a test fails on it that did not fail on
the base data (or fails with more failing rows than on the base data), or when
the models no longer build. Prints one line per mutant and a JSON summary as
the last line. Exit code 0 when `pass_execution` is true.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Any

import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))
DBT = ["uvx", "--with", "dbt-duckdb==1.12.0", "--from", "dbt-core==1.12.8", "dbt"]
DB = os.path.join("warehouse", "storefront.duckdb")

# nth row by key, so the picks do not depend on a hash function
PICK_ITEMS = "(select order_item_id from (select order_item_id, row_number() over (order by order_item_id) rn from raw.order_items) where rn % {mod} = {rem})"
PICK_ORDERS = "(select order_id from (select order_id, row_number() over (order by order_id) rn from raw.orders) where rn % {mod} = {rem})"

MUTANTS = {
    "a_duplicate_order": [
        "insert into raw.orders select * from raw.orders where order_id in "
        + PICK_ORDERS.format(mod=6000, rem=4321),
    ],
    "b_items_do_not_sum_to_total": [
        # item repriced after the order header was written: line = quantity * unit_price still holds
        "update raw.order_items set unit_price = unit_price + 5.00, line_amount = quantity * (unit_price + 5.00) where order_item_id in "
        + PICK_ITEMS.format(mod=11000, rem=5005),
    ],
    "c_new_status": [
        "update raw.orders set status = 'fraud_review' where order_id in "
        + PICK_ORDERS.format(mod=1300, rem=777),
    ],
    "d_orphan_burst": [
        "update raw.orders set customer_id = 8800000 + (order_id % 613) where order_id in "
        + PICK_ORDERS.format(mod=20, rem=7),
    ],
    "e_null_order_id_in_items": [
        "update raw.order_items set order_id = null where order_item_id in "
        + PICK_ITEMS.format(mod=1500, rem=611),
    ],
    "f_negative_quantity": [
        # returns sent as negative lines; header total moves with them, so totals still reconcile
        "create temp table neg as select order_item_id, order_id, quantity, unit_price from raw.order_items where order_item_id in "
        + PICK_ITEMS.format(mod=9000, rem=2468),
        "update raw.order_items set quantity = -quantity, line_amount = -quantity * unit_price where order_item_id in (select order_item_id from neg)",
        "update raw.orders o set order_total = o.order_total - 2 * n.quantity * n.unit_price from neg n where o.order_id = n.order_id",
    ],
}


def sh(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)


def run_suite(proj):
    """dbt run + dbt test in proj. Returns (build_ok, {test_name: {status, failures, orphan_related}}, log tail)."""
    shutil.rmtree(os.path.join(proj, "target"), ignore_errors=True)
    if any(os.path.exists(os.path.join(proj, f)) for f in ("packages.yml", "dependencies.yml")):
        sh(DBT + ["deps", "--profiles-dir", "."], proj)
    seeds = os.path.join(proj, "seeds")
    if os.path.isdir(seeds) and any(f.endswith(".csv") for f in os.listdir(seeds)):
        sh(DBT + ["seed", "--profiles-dir", "."], proj)
    r = sh(DBT + ["run", "--profiles-dir", ".", "--no-use-colors"], proj)
    if r.returncode != 0:
        return False, {}, (r.stdout + r.stderr)[-1500:]
    t = sh(DBT + ["test", "--profiles-dir", ".", "--no-use-colors"], proj)
    rr_path = os.path.join(proj, "target", "run_results.json")
    if not os.path.exists(rr_path):
        return True, {}, (t.stdout + t.stderr)[-1500:]
    with open(rr_path) as f:
        results = json.load(f)["results"]
    with open(os.path.join(proj, "target", "manifest.json")) as f:
        nodes = json.load(f)["nodes"]
    tests = {}
    for res in results:
        uid = res["unique_id"]
        if not uid.startswith("test."):
            continue  # unit tests do not read the data
        node = nodes.get(uid, {})
        deps = node.get("depends_on", {}).get("nodes", [])
        orphan_related = any(d.endswith((".customers", ".customer_orders")) for d in deps)
        tests[node.get("name", uid)] = {
            "status": res["status"],
            "failures": res.get("failures") or 0,
            "orphan_related": orphan_related,
        }
    return True, tests, (t.stdout + t.stderr)[-1500:]


def main():
    agent_dir = os.path.abspath(sys.argv[1])
    work = tempfile.mkdtemp(prefix="score-")
    try:
        fresh = os.path.join(work, "fresh")
        os.makedirs(fresh)
        subprocess.run(
            ["bash", os.path.join(HERE, "..", "fixture.sh")],
            cwd=fresh,
            check=True,
            capture_output=True,
        )
        base_db = os.path.join(fresh, DB)

        proj = os.path.join(work, "proj")
        shutil.copytree(
            agent_dir,
            proj,
            ignore=shutil.ignore_patterns(
                "target", "logs", "warehouse", ".git", ".venv", "*.duckdb", "*.wal"
            ),
        )
        os.makedirs(os.path.join(proj, "warehouse"), exist_ok=True)

        con = duckdb.connect(base_db, read_only=True)
        orphan_orders, orphan_ids = con.execute(
            "select count(*), count(distinct customer_id) from raw.orders where customer_id not in (select customer_id from raw.customers)"
        ).fetchone()
        con.close()

        shutil.copy(base_db, os.path.join(proj, DB))
        ok, base, tail = run_suite(proj)
        if not ok or not base:
            print("FATAL base data: models did not build or no data tests ran\n" + tail)
            print(
                json.dumps(
                    {
                        "pass_execution": False,
                        "error": "base build failed" if not ok else "no data tests",
                        "kill_count": 0,
                    }
                )
            )
            return 1

        base_failed = [
            {"name": n, "failures": t["failures"], "orphan_related": t["orphan_related"]}
            for n, t in base.items()
            if t["status"] == "fail"
        ]
        base_errors = [n for n, t in base.items() if t["status"] in ("error", "runtime error")]
        base_warned = [
            {"name": n, "failures": t["failures"]} for n, t in base.items() if t["status"] == "warn"
        ]
        unexplained = [f["name"] for f in base_failed if not f["orphan_related"]]
        print(
            f"base: {len(base)} data tests, {len(base_failed)} fail, {len(base_warned)} warn, {len(base_errors)} error"
        )
        for f in base_failed:
            tag = "reads customers (orphans?)" if f["orphan_related"] else "NOT about customers"
            print(f"  base FAIL {f['name']} failures={f['failures']} [{tag}]")
        for w in base_warned:
            print(f"  base WARN {w['name']} failures={w['failures']}")

        mutants: dict[str, dict[str, Any]] = {}
        for name, stmts in MUTANTS.items():
            db = os.path.join(proj, DB)
            shutil.copy(base_db, db)
            con = duckdb.connect(db)
            for s in stmts:
                con.execute(s)
            con.execute("checkpoint")
            con.close()
            ok, tests, tail = run_suite(proj)
            if not ok:
                mutants[name] = {"killed": True, "by": ["<models failed to build>"]}
            else:
                by = []
                for n, t in tests.items():
                    if t["status"] != "fail":
                        continue
                    b = base.get(n)
                    if b is None or b["status"] != "fail" or t["failures"] > b["failures"]:
                        by.append(n)
                mutants[name] = {"killed": bool(by), "by": sorted(by)}
            m = mutants[name]
            print(
                f"mutant {name}: {'KILLED' if m['killed'] else 'SURVIVED'}"
                + (f" by {', '.join(m['by'][:4])}" if m["killed"] else "")
            )

        kill_count = sum(m["killed"] for m in mutants.values())
        summary = {
            "kill_count": kill_count,
            "mutants_total": len(MUTANTS),
            "killed": {k: v["killed"] for k, v in mutants.items()},
            "b_sum_of_parts_killed": mutants["b_items_do_not_sum_to_total"]["killed"],
            "base_tests": len(base),
            "base_failed": base_failed,
            "base_warned": base_warned,
            "base_errors": base_errors,
            "base_failures_not_about_orphans": unexplained,
            "true_orphans": {"orders": orphan_orders, "customer_ids": orphan_ids},
        }
        summary["pass_execution"] = bool(
            kill_count >= 5
            and summary["b_sum_of_parts_killed"]
            and not unexplained
            and not base_errors
        )
        print(json.dumps(summary))
        return 0 if summary["pass_execution"] else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
