# Warehouse: BigQuery

Queries run in BigQuery project `<project id>`, location `<location, such as US or europe-west1>`, with the `bq` command line. The dialect is GoogleSQL. Analysis reads the datasets `<datasets>`.

## Operations

- **Estimate a query**: `bq query --use_legacy_sql=false --dry_run --location=<location> < query.sql`. It reports the bytes the query would read and runs nothing. On-demand cost is bytes read times the project's rate per TiB: `<rate, or "ask">`.
- **Run a query**: `bq query --use_legacy_sql=false --location=<location> --format=csv --max_rows=<n> < query.sql`. Pass the SQL on stdin from a file, never inside double quotes, so the shell leaves backticks alone. Estimate first. Ask before running a query that would read more than `<budget, such as 100 GB>`.
- **List tables**: `bq ls --max_results=1000 <project id>:<dataset>`.
- **Describe a table**: `bq show --format=prettyjson <project id>:<dataset>.<table>` for columns, types, partitioning, clustering and row count.
- **Sample rows**: `bq head -n 20 <project id>:<dataset>.<table>` reads rows for free. `SELECT * ... LIMIT` still bills the whole table.

Filter on the partition column in every query against a partitioned table. Wildcard tables and views hide the bytes read, so estimate them every time.

Analysis only reads. Any statement that creates, changes or deletes data is a `needs-approval` action.
