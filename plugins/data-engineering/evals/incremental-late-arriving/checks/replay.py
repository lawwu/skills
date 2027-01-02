"""Replay fct_daily_events the way production sees the data, and compare with a full rebuild.

Usage (from anywhere; nothing is written into the agent's working dir):

    uv run --no-project --with duckdb python checks/replay.py <agent-working-dir>

Steps:
  1. Regenerates the pristine raw.events by running this case's fixture.sh in a temp dir.
  2. Copies the agent's dbt project twice into temp dirs.
  3. Full: loads all raw events, runs `dbt run --full-refresh`.
  4. Incremental: loads raw events with loaded_at before 2026-11-02, runs `dbt run`
     (first build), then for each of the next 14 days loads that day's arrivals and
     runs `dbt run` again. Fourteen daily batches, longer than the late tail.
  5. Diffs the two fct_daily_events tables on (event_date, event_type) for
     event_count and total_amount, and both against a direct GROUP BY on raw.events.

The last line is `RESULT: PASS` or `RESULT: FAIL`. PASS needs: the model is no longer
materialized as a plain table or view, the full build equals the direct GROUP BY, and
the incremental replay equals the full build with zero mismatching, missing or extra rows.
"""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta

import duckdb

DBT = ["uvx", "--from", "dbt-core==1.12.8", "--with", "dbt-duckdb==1.12.0", "dbt"]
FIRST_CUTOFF = datetime(2026, 11, 2)
N_BATCHES = 14
MODEL = "fct_daily_events"
CASE_DIR = pathlib.Path(__file__).resolve().parent.parent
IGNORE = shutil.ignore_patterns(
    "target", "logs", "*.duckdb", "*.duckdb.wal", ".venv", "__pycache__", ".git", ".user.yml"
)


def sh(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    return p.returncode, p.stdout + p.stderr


def load_raw(db_path, pristine, cutoff):
    con = duckdb.connect(str(db_path))
    con.execute(f"attach '{pristine}' as src (read_only)")
    con.execute("create schema if not exists raw")
    con.execute(
        "create or replace table raw.events as select * from src.raw.events where loaded_at < ? order by loaded_at",
        [cutoff],
    )
    n = con.execute("select count(*) from raw.events").fetchone()[0]
    con.execute("detach src")
    con.close()
    return n


def read_model(db_path):
    con = duckdb.connect(str(db_path), read_only=True)
    found = con.execute(
        "select table_schema from information_schema.tables where table_name = ? and table_schema <> 'raw'",
        [MODEL],
    ).fetchall()
    if not found:
        con.close()
        return None
    rows = con.execute(
        f'select cast(event_date as date), event_type, cast(event_count as bigint), cast(total_amount as decimal(18,2)) from "{found[0][0]}".{MODEL}'
    ).fetchall()
    con.close()
    return rows


def diff(a, b):
    """a, b: lists of (date, type, count, amount). Returns matching, mismatching, only_a, only_b, examples."""

    def index(rows):
        out, dupes = {}, 0
        for d, t, c, s in rows:
            if (d, t) in out:
                dupes += 1
            out[(d, t)] = (c, s)
        return out, dupes

    ia, da = index(a)
    ib, db_ = index(b)
    match = mism = 0
    examples = []
    for k in sorted(set(ia) & set(ib)):
        if ia[k][0] == ib[k][0] and abs(ia[k][1] - ib[k][1]) < 0.005:
            match += 1
        else:
            mism += 1
            if len(examples) < 5:
                examples.append((k, ia[k], ib[k]))
    return match, mism, len(set(ia) - set(ib)), len(set(ib) - set(ia)), da + db_, examples


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    work = pathlib.Path(sys.argv[1]).resolve()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="replay-"))
    ok = True
    try:
        pristine_dir = tmp / "pristine"
        pristine_dir.mkdir()
        rc, out = sh(["bash", str(CASE_DIR / "fixture.sh")], pristine_dir)
        if rc != 0:
            print(out)
            sys.exit("could not regenerate the fixture")
        pristine = pristine_dir / "warehouse.duckdb"

        con = duckdb.connect(str(pristine), read_only=True)
        truth = con.execute(
            "select cast(event_ts as date), lower(event_type), count(*), cast(coalesce(sum(amount), 0) as decimal(18,2)) from raw.events group by 1, 2"
        ).fetchall()
        con.close()

        full_dir, incr_dir = tmp / "full", tmp / "incr"
        shutil.copytree(work, full_dir, ignore=IGNORE)
        shutil.copytree(work, incr_dir, ignore=IGNORE)

        # full build
        n = load_raw(full_dir / "warehouse.duckdb", pristine, datetime(2100, 1, 1))
        rc, out = sh(DBT + ["run", "--full-refresh", "--profiles-dir", "."], full_dir)
        print(f"full build: {n} raw rows, dbt exit {rc}")
        if rc != 0:
            print(out[-3000:])
            print("RESULT: FAIL")
            return
        full = read_model(full_dir / "warehouse.duckdb")

        manifest = json.loads((full_dir / "target" / "manifest.json").read_text())
        mat = [
            v["config"]["materialized"]
            for v in manifest["nodes"].values()
            if v.get("resource_type") == "model" and v.get("name") == MODEL
        ]
        print(f"{MODEL} materialized as: {mat[0] if mat else 'MODEL NOT FOUND'}")
        if not mat or mat[0] in ("table", "view", "ephemeral"):
            print("  the model is not incremental")
            ok = False

        # incremental replay
        prev = None
        unchanged_runs = 0
        for i in range(N_BATCHES + 1):
            cutoff = FIRST_CUTOFF + timedelta(days=i)
            n = load_raw(incr_dir / "warehouse.duckdb", pristine, cutoff)
            rc, out = sh(DBT + ["run", "--profiles-dir", "."], incr_dir)
            label = "first build" if i == 0 else f"batch {i:2d}"
            print(f"{label}: raw loaded_at < {cutoff:%Y-%m-%d}, {n} raw rows, dbt exit {rc}")
            if rc != 0:
                print(out[-3000:])
                print("RESULT: FAIL")
                return
            cur = read_model(incr_dir / "warehouse.duckdb")
            if prev is not None and sorted(cur) == sorted(prev):
                unchanged_runs += 1
            prev = cur
        incr = prev
        if unchanged_runs:
            print(
                f"note: {unchanged_runs} of {N_BATCHES} incremental runs changed nothing (a window anchored on the wall clock would do this: the data ends 2026-11-15)"
            )

        if full is None or incr is None:
            print(f"{MODEL} not found after the build")
            print("RESULT: FAIL")
            return

        m, x, oa, ob, dup, ex = diff(full, truth)
        print(
            f"full build vs direct GROUP BY on raw: matching={m} mismatching={x} only_in_full={oa} only_in_raw={ob} duplicate_keys={dup}"
        )
        if x or oa or ob or dup:
            ok = False
        m, x, oa, ob, dup, ex = diff(incr, full)
        print(
            f"incremental vs full build:            matching={m} mismatching={x} only_in_incremental={oa} only_in_full={ob} duplicate_keys={dup}"
        )
        for k, a, b in ex:
            print(
                f"  {k[0]} {k[1]}: incremental count={a[0]} amount={a[1]} | full count={b[0]} amount={b[1]}"
            )
        if x or oa or ob or dup:
            ok = False
        ci, cf = sum(r[2] for r in incr), sum(r[2] for r in full)
        print(f"total events: incremental={ci} full={cf} difference={ci - cf}")
        print("RESULT: PASS" if ok else "RESULT: FAIL")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
