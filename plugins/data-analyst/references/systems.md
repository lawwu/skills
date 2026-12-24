# Data Systems

Skills name a **role**, never a product. A **binding** is a short file in the user's repository that says which system fills a role there and how each of the role's operations is done.

## Roles and operations

| Role | Binding | Operations |
|---|---|---|
| Warehouse | `docs/agents/warehouse.md` | estimate a query, run a query, list tables, describe a table, sample rows |
| Data context layer | `docs/agents/data-context.md` | find data, read warnings, read joins, see users, record use, attach a note |
| Knowledge base | `docs/agents/knowledge-base.md` | search, read a standard, add a lesson, record a decision |
| Review surface | `docs/agents/review-surface.md` | publish, request review, read comments, record sign-off |

A skill asks for an operation by these names ("read warnings in the data context layer"). The binding turns the name into a command, a tool call or a file path.

A team's **metric definition** is a standard in the knowledge base: "read a standard" is how a skill finds what *active user* or *net revenue* means here.

The data context layer, knowledge base and review surface are the same roles, with the same binding files, that the agentic-ml plugin uses. A repository bound for one plugin is bound for the other.

## Find a binding

The repository's `CLAUDE.md` or `AGENTS.md` carries a `## Data systems` block, an `## ML systems` block, or both. Each lists bound roles and the path of each binding. Read a role's binding before the first operation on that role, and do the operation the way the binding says. A line marked `(shared, owned by …)` points at a binding another team owns: use it as it is, and take changes to its owner. A role neither block lists is **unbound**.

`/setup-data-systems` writes the block and the bindings.

## When a role is unbound

- A skill with a **hard dependency** on the role stops and tells the user to run `/setup-data-systems`. Its output would land in the wrong place, so a guess is worse than a stop.
- A skill with a **soft dependency** skips the operation and carries on with what the conversation gives it: a file the user attached, a query result they pasted, a connection they named.

Each skill says which it is where it asks for the operation.

With the warehouse unbound, a skill still writes the SQL and says it has not been run. A query nobody ran is a draft, and every number that depends on it is reported as unverified.

## What a binding grants

A binding says where and how. Approval rules stay as they are: a statement that creates, changes or deletes data, a query over the binding's budget, a write to a shared catalog, publishing outside the repository and opening a pull request are `needs-approval` actions, whatever the binding says.
