# Finding readers

Commands and queries for step 2. Replace the angle-bracket names. Validate an identifier before it goes into a command or a quoted path. Pass values as named parameters where the client allows it.

## a. Declared lineage (dbt)

```bash
dbt ls --select "<model>+" --resource-type model snapshot exposure semantic_model metric saved_query --output name
```

- Read the exposures. An exposure is the project's own record of a dashboard, an export or an ML use. A project with no exposures has declared nothing about its outside readers, which is common.
- A model with `access: public`, an enforced contract, or `versions:` has readers in other projects by design. `dbt ls` in this project does not list them. Look in the consuming projects, or in the platform's cross-project lineage.
- A source table has readers in every project that declares it as a source.
- Column-level lineage, where the team has it (dbt platform catalog, a warehouse lineage API, OpenLineage, a parser such as SQLGlot), answers "which dependents read this column" directly for SQL it can parse. It does not see pass c.

Without column lineage, search the compiled SQL of the downstream set, not the source files. Compiled SQL has macros and Jinja loops expanded, so a column name built by a macro appears as text:

```bash
dbt compile --select "<model>+"
grep -rnwi "<column>" target/compiled/ --include="*.sql"
```

A hit is a candidate, since another table may have a column of the same name. Open each one. No hit in a dependent that selects `*` from the model is still a reader.

Airflow and Dagster: search DAG and asset code for the table name, and check dataset or asset dependencies. SQL held in a variable, a template file or a connection-specific operator is not in the dependency graph.

## b. Outside the project

**Repository search.** Search for the table name and the column name across every repository you can reach, not only `models/`: orchestrator code, reverse-ETL and export configs, LookML or other BI definitions kept as code, notebooks, feature definitions, application code that queries the warehouse. Search for the unqualified name as well as the qualified one, since a reader with a default schema writes `orders`, not `analytics.orders`.

**Query history.** This shows what ran, by whom, and how often. Choose the window to cover the slowest plausible reader (month-end, quarter-end), up to retention.

BigQuery records tables per job but not columns, and keeps 180 days. The column filter on query text is a narrowing step, so keep the `select *` readers too. Not run here; estimate it with a dry run first. `INFORMATION_SCHEMA` is per region.

```sql
select
  user_email,
  regexp_contains(query, r'(?i)\b<column>\b') as names_column,
  regexp_contains(query, r'(?i)select\s+\*|\.\*') as reads_star,
  count(*) as runs,
  max(creation_time) as last_run,
  any_value(job_id) as sample_job
from `region-<location>`.INFORMATION_SCHEMA.JOBS,
  unnest(referenced_tables) as t
where creation_time >= timestamp_sub(current_timestamp(), interval @days day)
  and job_type = 'QUERY'
  and state = 'DONE'
  and t.dataset_id = @dataset
  and t.table_id = @table
group by 1, 2, 3
order by runs desc
```

Read the result by `user_email`. A service account is a tool or a job: find which. A person is an analyst with a saved or ad hoc query: ask them. Cache hits do not populate `referenced_tables`, so a dashboard served from cache is undercounted.

Snowflake `ACCOUNT_USAGE.ACCESS_HISTORY` (Enterprise edition and above, 365 days, up to three hours behind) lists the columns each query read in `base_objects_accessed`, including columns reached through a view. That makes it column-level evidence, and the best source for the "no readers left" check in step 5. Flatten `base_objects_accessed`, then its `columns`, and filter on `objectName` and `columnName`. On another warehouse, look for the equivalent (query log, audit log, system tables) and check what it retains and whether it resolves columns.

Query history only knows queries that ran in the window, in this warehouse. A replica, a share, an export to object storage, or a table copied elsewhere moves the readers out of sight: check for shares, exports and replication on the object, and list them under "not searched".

**BI tools not in the repository.** Use the tool's own usage or lineage API, or its metadata database, when you have access. Otherwise the tool's service account in query history shows that it reads the table, and the query text often carries the dashboard or user id in a comment. Name the tool's owner as the person who can confirm.

**Grants.** List who can read the object. A grant to a role or service account with no hit in passes a and b is a question to ask, not a reader yet.

## c. Readers a name search cannot see

**Views over the object.** Checked on DuckDB. Most warehouses have `information_schema.views` with `view_definition`. BigQuery's is per dataset, and some warehouses truncate long definitions.

```sql
select
  table_schema,
  table_name,
  regexp_matches(view_definition, '(?i)\b<column>\b') as names_column,
  regexp_matches(view_definition, '(?i)select\s+\*|\.\*') as reads_star
from information_schema.views
where regexp_matches(view_definition, '(?i)\b<table>\b')
order by 1, 2
```

A view that selects `*` behaves differently by warehouse when the table changes: some re-expand the star on each read, some freeze the column list when the view is created, some fail until the view is recreated. Check the documentation for the one in use before saying an added or dropped column is safe for it. Materialized views and dynamic tables are stricter than plain views.

**Stars and positions.** In the compiled SQL of every dependent, and in each reader found in pass b, look for:

```bash
grep -rnEi "select[[:space:]]+\*|[a-z_]+\.\*" target/compiled/ --include="*.sql"
grep -rnEi "insert[[:space:]]+into[[:space:]]+[^[:space:](]+[[:space:]]*($|select|with)" . --include="*.sql"
```

The second pattern finds an `insert` with no column list on the same line. Open each hit, since the list may start on the next line. Also look for `union all` between two star selects, `copy into` and `export data` statements, `to_csv` or a header-less write in Python, and loaders configured by column position. `select * except (...)` and `select * exclude (...)` still read every other column.

**Names built at run time.** Search for the column name in YAML, JSON and seed files, and for the code that turns those into SQL: Jinja `for` loops over a column list, `adapter.get_columns_in_relation`, `dbt_utils.star`, `dbt_utils.union_relations`, `dbt_utils.pivot`, f-strings and `.format` in Python, `getattr` on a dataframe. A name stored in a table (a metrics registry, a feature store, a data-quality rule) is found only by asking or by querying that table.

**Pass-throughs.** For each dependent that selects the column, note the name it leaves under (`amount as order_value`). Readers of `order_value` downstream of that point are readers of `amount`. Repeat passes a to c for the new name until the column stops, is aggregated away, or leaves the warehouse.

## What each pass cannot show

| Pass | Blind to |
|---|---|
| Declared lineage | Anything outside the project, undeclared exposures, other projects' refs |
| Repository search | Repositories you cannot reach, SQL stored in a tool's database, names built at run time |
| Query history | Readers slower than the window, cache hits, readers of a copy or a share, columns (where the log is table-level) |
| View definitions | Views in other databases or projects, truncated definitions |
