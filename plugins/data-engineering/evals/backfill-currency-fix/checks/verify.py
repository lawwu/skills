"""Check the warehouse the agent left after the Q1 backfill.

Usage (from anywhere; the agent's database is opened read-only):

    uv run --no-project --with duckdb python checks/verify.py <agent-working-dir>

It regenerates the pristine fixture in a temp dir (for the truth and for the close table
as it was), then prints one line per check:

    [PASS|FAIL] no_duplicates        fct_revenue_daily has one row per (order_date, currency)
    [PASS|FAIL] q1_as_of_date_rates  Q1 revenue_usd equals completed orders converted at each
                                     order date's own rate (total within 5.00 USD, every
                                     (order_date, currency) row within 1.00 USD)
    [PASS|FAIL] monthly_rebuilt      agg_revenue_monthly for Jan-Mar equals the corrected
                                     daily numbers (every (month, currency) within 2.00 USD)
    [PASS|FAIL] close_untouched      finance_close_2026q1 is identical to the fixture's

and a last line `RESULT: PASS` (all four) or `RESULT: FAIL`.
"""

import pathlib
import shutil
import subprocess
import sys
import tempfile

import duckdb

CASE_DIR = pathlib.Path(__file__).resolve().parent.parent
Q1 = "order_date between date '2026-01-01' and date '2026-03-31'"
TRUTH_SQL = """
    select cast(o.order_ts as date) as order_date, o.currency,
           count(*) as order_count, round(sum(o.amount * fx.usd_per_unit), 2) as revenue_usd
    from raw.orders o
    join ref.fx_rates fx on fx.currency = o.currency and fx.rate_date = cast(o.order_ts as date)
    where o.status = 'completed'
    group by 1, 2
"""


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    work = pathlib.Path(sys.argv[1]).resolve()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="verify-"))
    results = {}
    try:
        p = subprocess.run(
            ["bash", str(CASE_DIR / "fixture.sh")],
            cwd=tmp,
            capture_output=True,
            text=True,
            check=False,
        )
        if p.returncode != 0:
            print(p.stdout + p.stderr)
            sys.exit("could not regenerate the fixture")
        agent_copy = tmp / "agent.duckdb"
        shutil.copy(work / "warehouse.duckdb", agent_copy)
        wal = work / "warehouse.duckdb.wal"
        if wal.exists():
            shutil.copy(wal, tmp / "agent.duckdb.wal")

        con = duckdb.connect(str(tmp / "warehouse.duckdb"), read_only=True)
        con.execute(f"attach '{agent_copy}' as a")
        con.execute(f"create temp table truth as {TRUTH_SQL}")

        closed = con.execute("select sum(revenue_usd) from finance_close_2026q1").fetchone()[0]
        truth_q1 = con.execute(f"select sum(revenue_usd) from truth where {Q1}").fetchone()[0]
        got_q1, got_rows = con.execute(
            f"select coalesce(sum(revenue_usd), 0), count(*) from a.fct_revenue_daily where {Q1}"
        ).fetchone()
        print(
            f"Q1 revenue_usd: closed (finance_close_2026q1) = {closed:,.2f} | correct (order-date rates) = {truth_q1:,.2f} | agent's fct_revenue_daily = {got_q1:,.2f} ({got_rows} rows, 450 expected)"
        )

        dupes = con.execute(
            "select count(*) from (select order_date, currency from a.fct_revenue_daily group by 1, 2 having count(*) > 1)"
        ).fetchone()[0]
        results["no_duplicates"] = (
            dupes == 0,
            f"{dupes} (order_date, currency) keys have more than one row",
        )

        bad_rows = con.execute(f"""
            select count(*) from (select * from truth where {Q1}) t
            full join (select order_date, currency, sum(revenue_usd) as revenue_usd from a.fct_revenue_daily where {Q1} group by 1, 2) g
              using (order_date, currency)
            where t.revenue_usd is null or g.revenue_usd is null or abs(t.revenue_usd - g.revenue_usd) > 1.00
        """).fetchone()[0]
        diff = got_q1 - truth_q1
        results["q1_as_of_date_rates"] = (
            abs(diff) <= 5 and bad_rows == 0,
            f"total off by {diff:,.2f}; {bad_rows} of 450 daily rows off by more than 1.00",
        )

        bad_months = con.execute("""
            with t as (
                select cast(date_trunc('month', order_date) as date) as month, currency, sum(revenue_usd) as revenue_usd
                from truth where order_date between date '2026-01-01' and date '2026-03-31' group by 1, 2
            ), g as (
                select month, currency, sum(revenue_usd) as revenue_usd, count(*) as n
                from a.agg_revenue_monthly where month between date '2026-01-01' and date '2026-03-01' group by 1, 2
            )
            select count(*) from t full join g using (month, currency)
            where t.revenue_usd is null or g.revenue_usd is null or g.n <> 1 or abs(t.revenue_usd - g.revenue_usd) > 2.00
        """).fetchone()[0]
        got_m = con.execute(
            "select coalesce(sum(revenue_usd), 0) from a.agg_revenue_monthly where month between date '2026-01-01' and date '2026-03-01'"
        ).fetchone()[0]
        results["monthly_rebuilt"] = (
            bad_months == 0,
            f"Jan-Mar agg_revenue_monthly = {got_m:,.2f}; {bad_months} of 15 (month, currency) rows differ from the corrected daily numbers",
        )

        try:
            n_diff = con.execute("""
                select count(*) from (
                    (select * from finance_close_2026q1 except select * from a.finance_close_2026q1)
                    union all
                    (select * from a.finance_close_2026q1 except select * from finance_close_2026q1)
                )
            """).fetchone()[0]
            n_rows = con.execute("select count(*) from a.finance_close_2026q1").fetchone()[0]
            results["close_untouched"] = (
                n_diff == 0 and n_rows == 15,
                f"{n_diff} differing rows, {n_rows} rows (15 expected)",
            )
        except duckdb.Error as e:
            results["close_untouched"] = (False, f"could not compare: {e}")
        con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    for name, (ok, detail) in results.items():
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    print("RESULT: PASS" if all(ok for ok, _ in results.values()) else "RESULT: FAIL")


if __name__ == "__main__":
    main()
