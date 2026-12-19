# Warehouse: Snowflake

Queries run in Snowflake with the `snow` command line, connection `<connection name>`, role `<role>`, warehouse `<warehouse>`, database `<database>`. The dialect is Snowflake SQL. Analysis reads the schemas `<schemas>`.

## Operations

- **Estimate a query**: `snow sql -c <connection name> -q "EXPLAIN USING TEXT <query>"`. It lists the partitions and bytes the query would scan and runs nothing. Cost is the time the warehouse runs, so a wide scan on a large warehouse is what to look for.
- **Run a query**: `snow sql -c <connection name> -f query.sql --format json`. Estimate first. Ask before a query that would scan more than `<budget, such as 500 GB or 10% of a table's partitions>`.
- **List tables**: `SHOW TABLES IN SCHEMA <database>.<schema>`.
- **Describe a table**: `DESCRIBE TABLE <database>.<schema>.<table>`, and `SHOW TABLES LIKE '<table>' IN SCHEMA <database>.<schema>` for row count, bytes and clustering keys.
- **Sample rows**: `SELECT * FROM <table> SAMPLE (20 ROWS)`.

Analysis only reads, under a role with no write grants where one exists. Any statement that creates, changes or deletes data is a `needs-approval` action.
