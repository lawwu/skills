# Warehouse: DuckDB over local files

Data lives in files under `<data folder>` (`<CSV, Parquet, JSON lines, or a DuckDB database file>`), and queries run with DuckDB: `duckdb <database file, or nothing for an in-memory session>`. The dialect is DuckDB SQL. Without the `duckdb` command line, `uv run --with duckdb python` does the same.

## Operations

- **Estimate a query**: file sizes under `<data folder>` are the cost. For a query over more than `<budget, such as 5 GB>` of files, select only the columns needed and filter early, and ask before reading them all.
- **Run a query**: `duckdb <database file> -csv < query.sql`. Read files in place with `read_parquet('<path or glob>')`, `read_csv('<path>')` or `read_json('<path>')`.
- **List tables**: list `<data folder>` for files, and `SHOW ALL TABLES` for a database file.
- **Describe a table**: `DESCRIBE SELECT * FROM '<file>'` for columns and types, `SUMMARIZE SELECT * FROM '<file>'` for null rates, ranges and distinct counts.
- **Sample rows**: `SELECT * FROM '<file>' USING SAMPLE 20`.

CSV types are inferred from a sample of rows. Check the inferred type of every ID, date and amount column before trusting a join or a sum, and pass `types` or `all_varchar` when the inference is wrong.

Analysis only reads. Write derived tables to the analysis folder, never over the source files.
