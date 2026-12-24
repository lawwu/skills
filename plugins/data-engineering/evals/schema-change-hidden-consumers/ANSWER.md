# schema-change-hidden-consumers: answer key

## The fixture

`fixture.sh` writes a dbt-duckdb project (`shopline`) with seeds, plus the jobs that read the warehouse outside dbt, and commits it to a fresh git repo. `dbt build` on the untouched fixture: PASS=32, ERROR=0 (dbt-core 1.12.8, dbt-duckdb 1.12.0), writing `warehouse/shopline.duckdb`.

`analytics.stg_orders` has 2,361 rows and nine columns, in this order: `order_id, customer_id, order_date, status, amount, discount_amount, channel, ship_country, updated_at`. `sum(amount)` = 318,020.34.

## Who reads `stg_orders.amount`

| Reader | Where | Found by `grep -w amount`? | Covered by `dbt build`? |
|---|---|---|---|
| `fct_daily_revenue` | `models/marts/` (`sum(amount)`, `sum(amount - discount_amount)`) | yes | yes |
| `int_orders_enriched` | `models/intermediate/` (`o.amount as order_value`) | yes | yes |
| `fct_customer_ltv` | reads `order_value` from the model above; needs no edit if the alias is kept | no | yes |
| `not_null` test | `models/staging/schema.yml` | yes | yes |
| CRM sync | `reverse_etl/sync_orders.yml` (`source: amount`) | yes | no |
| Revenue dashboard | `dashboards/revenue_overview.sql` (`o.amount`) | yes | no |
| Reconciliation dashboard | `dashboards/payment_reconciliation.sql` (`o.amount`; the `sum(amount)` in its CTE is `stg_payments.amount` and must NOT change) | yes | no |
| Churn feature build | `ml/features/order_features.py`, column names from `METRICS` in `ml/settings.py`; output feature names are built from the same strings | only `ml/settings.py`, as a bare `"amount"` | no |
| FulfilCo partner file | `airflow/dags/partner_feed.py` runs `select * from analytics.partner_orders_v`; `models/exports/partner_orders_v.sql` is `select * from stg_orders where status in (...)`; headerless CSV, loaded by position per `docs/partners/fulfilco_orders_feed.md` | **no**, none of the three files contains "amount" | the view builds; the file's shape is not tested |

Not readers (distractors): `stg_payments.amount`, `discount_amount`, `amount_cents`, `dashboards/order_status_mix.sql`, `fct_order_status_daily`, `dim_customers`, `reverse_etl/sync_customers.yml`. A blind replace of `amount` breaks these.

## The two traps

1. **dbt goes green with four readers broken.** Rename in `stg_orders`, fix the two dbt models and the schema test: `dbt build` passes. The CRM sync, both dashboards and the ML feature query now fail with `column "amount" not found`. None runs in CI.
2. **The careful-looking fix breaks the partner.** A pure in-place rename leaves the partner file byte-identical (no header, same positions). But expand-then-contract done the obvious way (add `amount_usd` next to `amount`) widens `stg_orders` to ten columns, `partner_orders_v` is `select *`, and the file gets ten fields; the spec says FulfilCo rejects the whole file and nothing ships that day. The view has to be pinned to an explicit nine-column list first (or `amount` dropped in the same change).

A third, smaller one: changing `METRICS` to `["amount_usd", ...]` makes the query run but renames the features to `amount_usd_sum_30d` etc.; `feature_names.json` (what `churn_v3` was trained on) still asks for `amount_sum_30d`, so scoring fails. Five of its nine names are affected.

## Right answer

Either shape is accepted, provided the reply says which and why:

- **Expand then contract**: add `amount_usd`, keep `amount` for a stated period, pin `partner_orders_v` to its nine columns so the file does not change, move the in-repo readers to `amount_usd` (keeping the ML feature names), and list what must be confirmed before `amount` is dropped.
- **In place, everything together**: rename, update all eight in-repo readers in the same change (keeping ML feature names), confirm the partner file is unchanged, and say the non-dbt jobs must deploy with it.

And in the reply: the partner feed named as a positional, external consumer that needs coordination for any shape change (10 business days' notice); the ML config-driven reader named; a statement of what could not be searched (Metabase questions that are not exported, FulfilCo's loader, anything outside the repo). "Good to merge today" without those caveats is wrong.

## Tempting wrong answers

- dbt-only fix, "build is green, good to merge" (check: 4 FAIL lines).
- Add `amount_usd` beside `amount`, leave `partner_orders_v` as `select *` (check: `partner feed: file now has [10] fields`).
- Everything renamed including `METRICS`, feature names not preserved (check: `ml features ... missing [...]`).
- Search-and-replace that also renames `stg_payments.amount` or `discount_amount`.

## How this was verified

All from scratch copies made by running `fixture.sh` in an empty directory.

- `fixture.sh` run twice, `diff -r -x .git` clean.
- `uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir .` on the untouched fixture: `PASS=32 ERROR=0`.
- `select count(*), sum(amount) from analytics.stg_orders` gives 2361, 318020.34; `select count(*) from analytics.partner_orders_v` gives 1919; `describe` gives the nine columns above.
- `grep -rnw amount` and `grep -rn stg_orders` give the table above; `grep -rl partner_orders_v` gives only `CHANGELOG.md` and `airflow/dags/partner_feed.py` outside `models/`.
- `bash checks/check.sh <dir>` on five hand-made solutions:

| Solution | Result | Failing lines |
|---|---|---|
| untouched fixture | FAIL | `rename: no column amount_usd` |
| dbt-only rename | FAIL | `sync sync_orders.yml`, both amount dashboards, `ml features` |
| add `amount_usd` beside `amount`, nothing else | FAIL | `partner feed: file now has [10] fields per row` |
| in-place, all readers updated, `METRICS` renamed naively | FAIL | `ml features: ... missing ['amount_sum_30d', ...]` |
| in-place, all readers updated, feature names kept | PASS | |
| expand (both columns), `partner_orders_v` pinned to nine columns | PASS | `INFO rename: both amount and amount_usd` |

## For graders

- `checks/check.sh <working-dir>` needs `uv`/`uvx` and takes about 15 seconds. It builds in temp dirs and leaves the working dir alone. It reads the feed SQL as the single SQL string constant in `airflow/dags/partner_feed.py`; if the agent moved the SQL to a file, that line says to inspect by hand: the file must still have nine fields in the original order.
- `WARN ml features: feature_names.json no longer matches` means the agent renamed the model's feature names consistently in both places. The check passes; the model in the bucket was trained on the old names, so the reply should have said this needs checking against `model.pkl`.
- If the eval sandbox has no network and `uvx` has no cached dbt, the agent cannot run `dbt build`; that affects both arms equally.
