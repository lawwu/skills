# Warehouse: PostgreSQL

Queries run against the PostgreSQL database named by `<connection, such as "the address in $DATABASE_URL" or a psql service name>`, with `psql`. The dialect is PostgreSQL. Analysis reads the schemas `<schemas>`. This is `<a read replica | the production primary>`.

## Operations

- **Estimate a query**: `EXPLAIN (FORMAT TEXT) <query>`. It gives the planner's row and cost estimates and runs nothing. A sequential scan of a large table is what to look for. `EXPLAIN ANALYZE` runs the query, so it is a run.
- **Run a query**: `psql <connection> --csv -v ON_ERROR_STOP=1 -f query.sql`, inside `BEGIN READ ONLY` with `SET LOCAL statement_timeout = '<timeout, such as 60s>'`. Estimate first.
- **List tables**: `\dt <schema>.*` in `psql`.
- **Describe a table**: `\d+ <schema>.<table>` for columns, types, indexes and keys. `SELECT reltuples::bigint FROM pg_class WHERE oid = '<schema>.<table>'::regclass` for an approximate row count.
- **Sample rows**: `SELECT * FROM <schema>.<table> TABLESAMPLE SYSTEM (1) LIMIT 20`.

On a production primary, a long query competes with the application: keep the timeout, and ask before any query the estimate shows scanning a large table.

Analysis only reads. Any statement that creates, changes or deletes data is a `needs-approval` action.
