# Dialect Differences That Change the Answer

The differences between BigQuery (GoogleSQL), Snowflake, PostgreSQL and DuckDB that make a query fail when ported or, worse, run and return a different number. Behaviour changes between versions: when a result depends on a row here, confirm it with a one-line `SELECT` in the bound warehouse.

## Integer division

| Dialect | `7 / 2` | Integer result | Divide by zero |
|---|---|---|---|
| BigQuery | `3.5` | `DIV(7, 2)` | Error. `SAFE_DIVIDE(a, b)` returns NULL |
| Snowflake | `3.500000` | `FLOOR(7 / 2)` | Error. `DIV0(a, b)` returns 0, `DIV0NULL` also when `b` is NULL |
| PostgreSQL | `3` (truncates) | `7 / 2` | Error |
| DuckDB | `3.5` | `7 // 2` | No error: NULL or infinity, by version |

Portable form: `a * 1.0 / NULLIF(b, 0)`. Prefer NULL to Snowflake's `DIV0`: a rate of 0 claims something happened zero times, NULL says there was nothing to measure.

## Truncating dates, and the week

| Dialect | Month | Week starts |
|---|---|---|
| BigQuery | `DATE_TRUNC(d, MONTH)`, `TIMESTAMP_TRUNC(ts, MONTH, '<zone>')` | Sunday for `WEEK`. Use `WEEK(MONDAY)` or `ISOWEEK` |
| Snowflake | `DATE_TRUNC('month', d)` | Set by the `WEEK_START` session parameter. Monday unless changed |
| PostgreSQL | `date_trunc('month', d)` | Monday |
| DuckDB | `date_trunc('month', d)` | Monday |

Argument order flips between BigQuery and the rest. A weekly series moved from BigQuery to any other dialect shifts by a day unless the week start is written out.

Date differences count boundaries crossed, never elapsed periods: `DATE_DIFF(DATE '2026-01-01', DATE '2025-12-31', YEAR)` in BigQuery and `DATEDIFF('year', '2025-12-31', '2026-01-01')` in Snowflake both return 1. DuckDB's `date_diff` does the same, and its `date_sub` counts whole periods. For an age or tenure, compute days and divide, or compare the anniversary date.

## Time zones

| Dialect | Types | Convert before truncating |
|---|---|---|
| BigQuery | `TIMESTAMP` is a UTC instant. `DATETIME` has no zone | `DATE(ts, 'America/New_York')`. Plain `DATE(ts)` is the UTC day |
| Snowflake | `TIMESTAMP` means `TIMESTAMP_NTZ` unless the account changed it. `_LTZ` displays in the session `TIMEZONE` | `CONVERT_TIMEZONE('UTC', 'America/New_York', ts)` for NTZ stored as UTC. The two-argument form assumes the session zone |
| PostgreSQL | `timestamptz` is an instant. `timestamp` has no zone | `ts AT TIME ZONE 'America/New_York'` |
| DuckDB | `TIMESTAMPTZ` is an instant. `TIMESTAMP` has no zone | `ts AT TIME ZONE 'America/New_York'` (needs the ICU extension) |

- In PostgreSQL and DuckDB, `AT TIME ZONE` changes direction with the input type. On a `timestamptz` it returns the local wall time. On a plain `timestamp` it treats the value as already local to that zone and returns an instant. A UTC value stored without a zone needs both steps: `ts AT TIME ZONE 'UTC' AT TIME ZONE 'America/New_York'`.
- `date_trunc` and casts to date on a zoned timestamp use the session time zone, so the same query gives different days in two sessions. Convert explicitly.
- A date literal compared with a timestamp is midnight in the session zone, or UTC in BigQuery.

## Filtering on a window function

| Dialect | Form |
|---|---|
| BigQuery, Snowflake, DuckDB | `QUALIFY ROW_NUMBER() OVER (PARTITION BY k ORDER BY ts DESC, id DESC) = 1` |
| PostgreSQL | No `QUALIFY`. Wrap in a subquery and filter, or `SELECT DISTINCT ON (k) ... ORDER BY k, ts DESC, id DESC` |

In every dialect the `ORDER BY` needs a tiebreaker, or the row kept changes between runs.

## Safe casts

| Dialect | Returns NULL on a bad value |
|---|---|
| BigQuery | `SAFE_CAST(x AS INT64)`. The `SAFE.` prefix does the same for most functions |
| Snowflake | `TRY_CAST(x AS INTEGER)` (string input only), `TRY_TO_NUMBER`, `TRY_TO_DATE` |
| PostgreSQL | None. Test first with a pattern (`x ~ '^-?[0-9]+$'`), or `pg_input_is_valid(x, 'integer')` from version 16 |
| DuckDB | `TRY_CAST(x AS INTEGER)` |

A safe cast turns bad values into NULLs without a sound. Count them (`COUNT(*) - COUNT(SAFE_CAST(...))` against the non-null inputs) and report the number.

## Arrays and JSON

| Dialect | First element | JSON field as text | Rows from an array |
|---|---|---|---|
| BigQuery | `arr[OFFSET(0)]`, `arr[SAFE_OFFSET(0)]` | `JSON_VALUE(j, '$.a.b')` | `CROSS JOIN UNNEST(arr) AS x` |
| Snowflake | `arr[0]` | `j:a.b::string` | `, LATERAL FLATTEN(input => arr) f` then `f.value` |
| PostgreSQL | `arr[1]` | `j ->> 'a'`, `j #>> '{a,b}'` | `CROSS JOIN LATERAL unnest(arr) AS x`, `jsonb_array_elements(j)` |
| DuckDB | `arr[1]` | `j ->> '$.a.b'` | `CROSS JOIN UNNEST(arr) AS t(x)` |

- Indexing is zero-based in BigQuery and Snowflake, one-based in PostgreSQL and DuckDB. Out of range is an error for BigQuery's `OFFSET` and NULL elsewhere.
- Expanding an array drops rows whose array is empty or NULL. Keep them with `LEFT JOIN UNNEST(arr)` in BigQuery, `FLATTEN(input => arr, OUTER => TRUE)` in Snowflake, `LEFT JOIN LATERAL ... ON TRUE` in PostgreSQL.
- Expanding an array changes the grain to one row per element. Every measure from the parent row is now repeated: see *Join fan-out* in [traps.md](../../review-sql/references/traps.md).
- Text pulled from JSON compares as text: `'10' < '9'`. Cast before comparing or summing.
- In Snowflake a JSON `null` inside a VARIANT is a value, and `IS NULL` is false for it. Cast to a SQL type first, or test with `IS_NULL_VALUE`.

## Approximate distinct counts

| Dialect | Function |
|---|---|
| BigQuery, Snowflake | `APPROX_COUNT_DISTINCT(x)` |
| DuckDB | `approx_count_distinct(x)` |
| PostgreSQL | None built in. Use `COUNT(DISTINCT x)`, or the `hll` extension where installed |

Error is around 1 to 2%. Use it for sizing and exploration. A reported number that will be reconciled to a total uses the exact count, and an approximate one is labelled approximate.

## String comparison and case

| Dialect | `'A' = 'a'` | Case-insensitive match | Unquoted identifiers |
|---|---|---|---|
| BigQuery | false | `LOWER(x) = 'a'`, `LOWER(x) LIKE '%a%'` (no `ILIKE`) | Columns ignore case. Dataset and table names are case-sensitive |
| Snowflake | false, unless a collation is set | `ILIKE`, `LOWER()` | Fold to upper case. `"lower"` created in quotes must always be quoted |
| PostgreSQL | false | `ILIKE`, `LOWER()` | Fold to lower case |
| DuckDB | false | `ILIKE`, `LOWER()` | Ignore case |

- Join and group on a normalised key (`LOWER(TRIM(email))`) when the profile showed mixed case or padding, and count how many keys the normalisation merged.
- `a || b` is NULL when either side is NULL in all four. `CONCAT` skips NULLs in PostgreSQL and DuckDB and returns NULL in BigQuery and Snowflake. Wrap each part in `COALESCE` when building a composite key.

## NULL ordering

| Dialect | `ORDER BY x ASC` | `ORDER BY x DESC` |
|---|---|---|
| BigQuery | NULLs first | NULLs last |
| Snowflake | NULLs last | NULLs first |
| PostgreSQL | NULLs last | NULLs first |
| DuckDB | NULLs last | NULLs last |

All four accept `NULLS FIRST` and `NULLS LAST`. Write it out whenever the order feeds a `LIMIT`, a `ROW_NUMBER` or a "latest row" pick: "the most recent order" by `ORDER BY shipped_at DESC` is an unshipped order in Snowflake and PostgreSQL.
