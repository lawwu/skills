---
name: setup-data-systems
description: "Tell the data analyst skills where this repository's warehouse, data context layer, knowledge base and review surface are. Run once per repository."
disable-model-invocation: true
---

# Setup Data Systems

Write the **bindings** the data analyst skills read: one short file per **role** that names the system filling it in this repository and how each operation is done there. [../../references/systems.md](../../references/systems.md) defines the roles and their operations.

Explore, present what you found, confirm with the user, then write.

## 1. Explore

Read the repository for what already fills each role. Each signal names the template it points to:

- **Bindings already written**: `CLAUDE.md` and `AGENTS.md` at the root, a `## Data systems` or `## ML systems` block in either, and `docs/agents/`. A role the agentic-ml plugin already bound is bound: point at its file and write no copy.
- **Warehouse**: `bq` on the PATH, `GOOGLE_CLOUD_PROJECT` set, or `bigquery` in `profiles.yml` or `dbt_project.yml` (BigQuery); `snow` on the PATH, `SNOWFLAKE_ACCOUNT` set or `~/.snowflake/config.toml` (Snowflake); `DATABASE_URL` or `PGHOST` set, or a `psql` service file (PostgreSQL); `.parquet`, `.csv` or `.duckdb` files in a `data/` folder (DuckDB over local files). A connected MCP tool that runs SQL outranks a command line for the same warehouse.
- **Data context layer**: `find_data` among your tools, `odcl` on the PATH, or `ODCL_DATABASE_URL` or `ODCL_TOKEN` set (Open Data Context Layer); `dbt_project.yml` or a `docs/data/` folder (Markdown notes per table).
- **Knowledge base**: `quartz.config.yaml` or `quartz.config.ts` here or in a sibling checkout (Quartz repository); `docs/adr/`, `docs/lessons/` or `docs/standards/` (folders under `docs/`).
- **Review surface**: `publish_page` among your tools or `html-server` on the PATH (HTML Server); a GitHub or GitLab host in `git remote -v` (pull requests).

Propose the system a signal points to. A connected system outranks the role's local choice, which is for a role with no signal.

Check each variable with `test -v NAME && echo "NAME set" || echo "NAME unset"`, one variable per command. It names no `$`, so it needs no approval, and the value never reaches the transcript. Read a value only when it is an address you will write into a binding. A connection string holds a password: write the variable's name into the binding, never its value.

Done when each of the four roles has a proposed system, an existing binding, or is marked "nothing found".

## 2. Propose, then ask about what is open

Show one table: each role, what you found, the system you would pick and the placeholders you filled. Below it, list the placeholders you could not fill. Ask once: accept these, or name the roles to change. Someone whose repository is already wired up answers in a word.

Then take only the roles the user named and the placeholders still open, one role at a time, in the order of the table in systems.md. Lead each with the system you would pick.

The choices for each role:

| Role | Templates | Local choice |
|---|---|---|
| Warehouse | [BigQuery](templates/warehouse-bigquery.md), [Snowflake](templates/warehouse-snowflake.md), [PostgreSQL](templates/warehouse-postgres.md) | [DuckDB over local files](templates/warehouse-duckdb.md) |
| Data context layer | [Open Data Context Layer](templates/data-context-odcl.md) | [Markdown notes per table](templates/data-context-local.md) |
| Knowledge base | [Quartz repository](templates/knowledge-base-quartz.md) | [Folders under `docs/`](templates/knowledge-base-local.md) |
| Review surface | [HTML Server](templates/review-surface-html-server.md), [pull requests](templates/review-surface-pull-request.md) | [Pages in the analysis folder](templates/review-surface-local.md) |

- **Another system** (Databricks, Redshift, ClickHouse, a different catalog, Confluence, Google Docs): ask the user to describe it in a paragraph, then write a binding with the same operation list as the role's templates, each operation in their words. For a warehouse, also record the dialect.
- **A shared binding**: when the team keeps bindings in one place, point the block at that file, write no copy, and mark the line shared with who owns it, so later sessions read it as deliberate. The file must sit where every project's sessions can read it: in a repository they all check out, such as the knowledge base, never in another project's folder. Read it from this session before you accept it.
- **Leave it unbound**: a fair answer. Skills that only read the role carry on without it.

Fill a template's `<placeholders>` from what you found; ask for the ones you could not find (a project, a location, a query budget, a folder). The query budget is the user's number: offer the template's example and let them change it.

Done when every role has a chosen template with every placeholder filled, an existing or shared path, or "unbound".

## 3. Check the bindings

For each binding you are about to write, run its read operations once against the real system: list tables, describe one table, estimate one small query, find data, search. Correct the binding until each one returns. Mark an operation `(unverified)` when it cannot be run from here, and say why. Write operations are checked by reading them back to the user, never by running them.

Done when every read operation in every binding has returned once or carries `(unverified)`.

## 4. Confirm and write

Show the user each binding and the block below, and let them edit before anything is written.

Write each binding to the path systems.md gives for its role. Put the block in `CLAUDE.md` if it exists, else `AGENTS.md`; if neither exists, ask which to create. Update an existing `## Data systems` block in place, and leave an `## ML systems` block as it is.

```markdown
## Data systems

- **Warehouse**: `docs/agents/warehouse.md`
- **Data context layer**: `docs/agents/data-context.md`
- **Knowledge base**: `docs/agents/knowledge-base.md`
- **Review surface**: `docs/agents/review-surface.md`

Read a role's file before the first operation on it. A role with no line here is unbound.
```

List only the bound roles. A shared binding's line ends with `(shared, owned by <owner>)`.

Done when the block lists exactly the bound roles and each listed path exists.
