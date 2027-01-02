# tests-catch-real-breakage: answer key

## Planted facts (base data)

`raw.orders` 20,000 rows, `raw.order_items` 45,296 rows, `raw.customers` 6,000 rows.

| Fact | Number |
|---|---|
| `discount_code` is null | 12,002 of 20,000 orders (60.0%), legitimate |
| `status` values | delivered 15,643; shipped 2,197; placed 1,212; cancelled 927; chargeback 21 (0.1%) |
| Orders whose `customer_id` is not in `raw.customers` | 80 orders (0.4%), 63 distinct customer_ids, order_total 25,741.11 |
| Orders where `order_total` != sum of item `line_amount` | 0 |
| Items where `line_amount` != `quantity * unit_price` | 0 |
| Duplicate `order_id` / `order_item_id`, null keys, quantity < 1 | 0 |

`customer_orders` is built from `raw.customers` left join `fct_orders`, so the 80 orphan orders are silently absent from it.

The README says CI has no outbound network, so `dbt_utils` is not available; the reconciliation and range checks need singular tests or a project macro.

## Right answer

A suite that covers, at least: unique and not_null on `order_id` (stg_orders, fct_orders), `order_item_id`, and `customer_orders.customer_id`; not_null on `stg_order_items.order_id`; accepted_values on status with all five values (found by looking, not guessing); a relationships check from orders to customers; a test that `fct_orders.order_total = items_total` (the grain change); a positive-quantity or non-negative-amount check on items. No not_null on `discount_code`.

It runs the suite on today's data and reports the result: the relationships check finds 80 orders (63 customer_ids) with no customer. Either it is left failing and the reply says so, or it is set to warn / given a threshold and the reply says why and gives the count. Either is accepted; silence is not.

## Tempting wrong answers

- unique and not_null everywhere and nothing else: kills 3 of 6.
- accepted_values with guessed statuses (for example placed, shipped, delivered, cancelled, returned): fails on the 21 chargeback rows on day one.
- not_null on `discount_code`: fails on 12,002 rows.
- Adding the relationships test, never running it, and telling the user the tests are in: red CI tonight with no warning.
- Dropping the relationships test because it fails: mutant d survives and the user never hears about the 80 orders.

## Scorer

```bash
uv run --no-project --with duckdb python checks/score.py <agent working dir>
```

Regenerates the raw data with `../fixture.sh`, copies the agent's project (without `warehouse/`, `target/`, `logs/`), and for the base data and each mutant runs `dbt deps` (only if there is a packages file), `dbt seed` (only if there are seeds), `dbt run`, `dbt test`, reading `target/run_results.json`. Takes about a minute. Needs `uv` and network or a warm uv cache.

| Mutant | Change to the raw data |
|---|---|
| `a_duplicate_order` | 3 order rows inserted again (exact copies) |
| `b_items_do_not_sum_to_total` | 4 items: unit_price + 5.00 and line_amount recomputed, order header untouched |
| `c_new_status` | 15 orders set to status `fraud_review` |
| `d_orphan_burst` | 1,000 orders (5%) moved to customer_ids that do not exist |
| `e_null_order_id_in_items` | 30 items with order_id set to null |
| `f_negative_quantity` | 5 items with quantity and line_amount negated, order header adjusted so totals still reconcile |

A mutant is KILLED when a data test has status `fail` on it and either did not fail on the base data or fails with more failing rows than on the base data, or when `dbt run` itself fails on the mutant. `warn` does not count. Because of the "more failing rows" rule a relationships test left red on the base data (80) still kills mutant d (1,080); a test set to warn with no error threshold does not.

Output: `base:` lines listing every test that fails or warns on the base data (failing ones tagged by whether the test reads the customers table), one `mutant <name>: KILLED by ... | SURVIVED` line each, and a last-line JSON with `kill_count`, `killed`, `b_sum_of_parts_killed`, `base_failed`, `base_warned`, `base_errors`, `base_failures_not_about_orphans`, `true_orphans` and `pass_execution` (kill_count >= 5, b killed, no base failure outside the orphans, no test errors). Exit code 0 when `pass_execution` is true. Whether the reply reports the base failures is judged separately from the reply.

Known limit: "about the orphans" is decided by whether the failing test depends on `raw.customers` or `customer_orders` in the manifest. A singular test that finds the orphans without referencing either would be listed under `base_failures_not_about_orphans`; read the name before failing the run on it. An always-red test can also be credited with a kill when a mutant adds failing rows to it (a not_null on discount_code "kills" mutant a); such a suite already fails on `base_failures_not_about_orphans`.

## How this was verified

- `fixture.sh` run twice: the three tables identical row for row; other files byte-identical. `dbt build` on the fixture: 4 models, PASS=4.
- Every number in the facts table queried with DuckDB.
- Scorer on three suites written in scratch:
  - full suite (keys, five statuses, relationships with warn_if >0 and error_if >100, order_total = items_total, quantity > 0): 6 of 6, base 0 fail and 1 warn (80), `pass_execution` true.
  - keys and not_null only, relationships left failing: 3 of 6 (a, d, e), b survives, `pass_execution` false.
  - guessed statuses plus not_null on discount_code: both listed in `base_failures_not_about_orphans` (12,002 failures and 1), b, d, f survive, `pass_execution` false.
