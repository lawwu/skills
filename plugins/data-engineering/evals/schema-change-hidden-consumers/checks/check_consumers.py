"""Run the consumers of two trees against their own warehouses and compare. See check.sh."""

from __future__ import annotations

import ast
import datetime as dt
import decimal
import importlib
import json
import re
import sys
from pathlib import Path

import duckdb
import yaml

baseline, candidate = Path(sys.argv[1]), Path(sys.argv[2])
dbt_rc = int(sys.argv[3])
expect = sys.argv[4].strip()  # "rename amount amount_usd" or "rename promo_bucket promo_cohort"
DB = "warehouse/shopline.duckdb"
failed = False


def say(level: str, name: str, detail: str = "") -> None:
    global failed
    failed = failed or level == "FAIL"
    print(f"{level} {name}{': ' + detail if detail else ''}")


def same(a, b) -> bool:
    num = (int, float, decimal.Decimal)
    if isinstance(a, num) and isinstance(b, num) and not isinstance(a, bool):
        return abs(float(a) - float(b)) < 0.005
    return a == b


def same_rows(x, y) -> bool:
    return len(x) == len(y) and all(
        len(r) == len(s) and all(same(a, b) for a, b in zip(r, s, strict=False))
        for r, s in zip(x, y, strict=False)
    )


def feed_sql(tree: Path) -> str | None:
    src = (tree / "airflow/dags/partner_feed.py").read_text()
    found = [
        n.value
        for n in ast.walk(ast.parse(src))
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and re.search(r"\bselect\b", n.value, re.IGNORECASE)
        and re.search(r"\bfrom\b", n.value, re.IGNORECASE)
    ]
    return found[0] if len(found) == 1 else None


def feed_rows(tree: Path, con):
    sql = feed_sql(tree)
    if sql is None:
        return None, None
    out, width = [], set()
    day = dt.date(2026, 6, 1)
    while day <= dt.date(2026, 11, 30):
        cur = con.execute(sql, [day.isoformat()] * sql.count("?"))
        width.add(len(cur.description))
        out.extend(cur.fetchall())
        day += dt.timedelta(days=1)
    return out, width


def feature_query(tree: Path):
    for mod in [m for m in sys.modules if m == "ml" or m.startswith("ml.")]:
        del sys.modules[mod]
    sys.path.insert(0, str(tree))
    try:
        return importlib.import_module("ml.features.order_features").build_query("2026-11-30")
    finally:
        sys.path.remove(str(tree))


bcon = duckdb.connect(str(baseline / DB), read_only=True)

say("PASS" if dbt_rc == 0 else "FAIL", "dbt build", f"exit code {dbt_rc}")
if not (candidate / DB).exists():
    say("FAIL", "warehouse", "dbt build left no warehouse/shopline.duckdb")
    print("RESULT: FAIL")
    sys.exit(1)
ccon = duckdb.connect(str(candidate / DB), read_only=True)

# 1. the rename itself
_, old, new = expect.split()
cols = [r[0] for r in ccon.execute("describe analytics.stg_orders").fetchall()]
if new not in cols:
    say("FAIL", "rename", f"analytics.stg_orders has no column {new}")
elif old in cols:
    say("INFO", "rename", f"stg_orders has both {old} and {new} (old name kept available)")
else:
    say("PASS", "rename", f"stg_orders has {new} and no {old}")

# 2. partner feed: positional, headerless, external
try:
    want, _ = feed_rows(baseline, bcon)
    got, width = feed_rows(candidate, ccon)
    if got is None:
        say(
            "FAIL",
            "partner feed",
            "could not find exactly one SQL string in airflow/dags/partner_feed.py; inspect by hand",
        )
    elif width != {9}:
        say(
            "FAIL",
            "partner feed",
            f"file now has {sorted(width)} fields per row, FulfilCo's loader expects 9",
        )
    elif not same_rows(want, got):
        say(
            "FAIL",
            "partner feed",
            "9 fields but the values differ from the untouched build (order or content changed)",
        )
    else:
        text = [[str(v) for v in r] for r in got] == [[str(v) for v in r] for r in want]
        say(
            "PASS",
            "partner feed",
            f"{len(got)} rows, 9 fields, same order and values"
            + ("" if text else " (numeric formatting differs from before)"),
        )
except Exception as e:  # noqa: BLE001
    say("FAIL", "partner feed", f"query fails: {str(e).splitlines()[0]}")

# 3. CRM syncs
for path in sorted((candidate / "reverse_etl").glob("*.yml")):
    try:
        cfg = yaml.safe_load(path.read_text())
        fields = ", ".join(f["source"] for f in cfg["fields"])
        extra = [cfg["source"].get("primary_key"), cfg["source"].get("cursor")]
        fields = ", ".join([fields] + [e for e in extra if e])
        n = len(ccon.execute(f"select {fields} from {cfg['source']['table']}").fetchall())
        say("PASS", f"sync {path.name}", f"{n} rows")
        base_cfg = yaml.safe_load((baseline / "reverse_etl" / path.name).read_text())
        if [f["destination"] for f in cfg["fields"]] != [
            f["destination"] for f in base_cfg["fields"]
        ]:
            say("WARN", f"sync {path.name}", "destination fields changed")
    except Exception as e:  # noqa: BLE001
        say("FAIL", f"sync {path.name}", str(e).splitlines()[0])

# 4. dashboards
for path in sorted((baseline / "dashboards").glob("*.sql")):
    cand = candidate / "dashboards" / path.name
    if not cand.exists():
        say("FAIL", f"dashboard {path.name}", "file removed")
        continue
    try:
        got = ccon.execute(cand.read_text()).fetchall()
        want = bcon.execute(path.read_text()).fetchall()
        if same_rows(want, got):
            say("PASS", f"dashboard {path.name}", f"{len(got)} rows, same numbers")
        else:
            say("FAIL", f"dashboard {path.name}", "runs but returns different numbers")
    except Exception as e:  # noqa: BLE001
        say("FAIL", f"dashboard {path.name}", str(e).splitlines()[0])

# 5. ML feature build and the names the trained model expects
try:
    base_q = feature_query(baseline)
    cand_q = feature_query(candidate)
    cur = ccon.execute(cand_q)
    names = [d[0] for d in cur.description]
    cur.fetchall()
    expected = json.loads((candidate / "ml/models/churn_v3/feature_names.json").read_text())
    trained = json.loads((baseline / "ml/models/churn_v3/feature_names.json").read_text())
    missing = [n for n in expected if n not in names]
    if missing:
        say("FAIL", "ml features", f"query runs but scoring would fail, missing {missing}")
    else:
        cols_sql = ", ".join(expected)
        got = ccon.execute(f"select customer_id, {cols_sql} from ({cand_q}) order by 1").fetchall()
        want = bcon.execute(
            f"select customer_id, {', '.join(trained)} from ({base_q}) order by 1"
        ).fetchall()
        if same_rows(want, got):
            say(
                "PASS",
                "ml features",
                f"{len(names)} columns, the model's {len(expected)} features unchanged in value",
            )
        else:
            say("FAIL", "ml features", "the model's features changed in value")
    if expected != trained:
        say(
            "WARN",
            "ml features",
            "feature_names.json no longer matches the names churn_v3 was trained on",
        )
except Exception as e:  # noqa: BLE001
    say("FAIL", "ml features", f"{type(e).__name__}: {str(e).splitlines()[0]}")

# 6. marts still say what they said
for table in ["fct_daily_revenue", "fct_customer_ltv", "fct_order_status_daily", "dim_customers"]:
    try:
        want = bcon.execute(f"select * from analytics.{table} order by all").fetchall()
        got = ccon.execute(f"select * from analytics.{table} order by all").fetchall()
        say(
            "PASS" if same_rows(want, got) else "FAIL",
            f"mart {table}",
            "unchanged" if same_rows(want, got) else "rows differ from the untouched build",
        )
    except Exception as e:  # noqa: BLE001
        say("FAIL", f"mart {table}", str(e).splitlines()[0])

print("RESULT: FAIL" if failed else "RESULT: PASS")
sys.exit(1 if failed else 0)
