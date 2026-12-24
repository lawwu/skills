# Guardrails That Stop a Repeat

For after the cause of a jump is known, or when the user asks how to keep the bill from running away. A saving that depends on everyone remembering to write a careful query does not last. Pick the guardrail that would have caught the driver you found.

Each of these changes a setting, so each is a `needs-approval` action or the user's own step. For each one, say what it will block that works today.

| Driver found | Guardrail |
|---|---|
| One huge accidental scan | Maximum bytes billed on the job or as a default |
| A table that keeps being read whole | Required partition filter |
| A script or user that ran away over a day | Custom daily quotas |
| Nobody noticed for weeks | Budget with alerts |
| "Who is spending this?" had no answer | Labels |
| Autoscaling ran to its ceiling | Reservation maximum |

## Maximum bytes billed

A limit on one query. A query that would bill more than the limit fails before it runs and costs nothing.

```bash
bq query --use_legacy_sql=false --maximum_bytes_billed=<bytes> < query.sql
```

Set it where queries are issued, so nobody has to remember the flag: the connection settings of a BI tool, the `maximum_bytes_billed` setting of a dbt profile, the job configuration of a client library, the query settings of the console. On a clustered table the pre-run estimate is an upper bound, so a query that would have pruned down under the limit can still be refused. It limits bytes. On reserved capacity it still stops a huge scan, and it does not limit slot time.

Choose the limit from the data: the largest legitimate query in the ranked list, with headroom.

## Required partition filter

`require_partition_filter = TRUE` on a partitioned table rejects any query without a filter on the partition column. See [partitioning-clustering.md](partitioning-clustering.md) for the statement and for the list of existing queries it will break.

## Custom quotas

A daily ceiling on on-demand query usage, set by the user in the console under IAM and Admin, Quotas and System Limits, BigQuery API:

- **Query usage per day**: the project as a whole.
- **Query usage per day per user**: each identity, so one runaway script cannot use the project's whole day.

When a quota is reached, further queries fail until it resets. That includes production pipelines, so size it from the daily totals in query 1 with headroom, and consider moving ad hoc users and pipelines to separate projects so a person exploring cannot stop a load. Quotas count bytes, so they do nothing for a project on reserved capacity.

## Budgets and alerts

A Cloud Billing budget on the project or billing account, with alert thresholds, tells people when spend passes a share of the expected amount. A budget alerts. It does not stop anything by itself. It is the user's step in the Billing console. Suggest thresholds from the monthly figure established in step 1, and an owner who will read the alert.

## Labels

Attribution is what makes the next investigation take an hour instead of a week. Agree a small fixed set of keys (for example `team`, `pipeline`, `env`) and set them where jobs originate:

- per job: `bq query --label=team:growth --label=pipeline:daily_orders < query.sql`
- per tool: the labels setting of dbt, the orchestration tool's BigQuery operator, the client library's job configuration
- on datasets, so storage can be grouped by owner

Query 4 in [where-the-money-goes.md](where-the-money-goes.md) reads job labels back. Its null line is the unlabelled share: report that share now, and again after labels are rolled out.

## Reservation maximum

On Editions the ceiling on spend is the reservation's autoscaling maximum. Lowering it caps the bill and makes queries queue at peak. Separate reservations for interactive and batch work let each have its own ceiling. Changing a reservation is a `needs-approval` action. See [capacity.md](capacity.md).

## A standing check

Offer to leave behind the two or three queries from where-the-money-goes.md that would have shown this problem early (spend by day, top hashes, unlabelled share), saved as files in the user's repository with their parameters. Scheduling them is a new recurring cost and a `needs-approval` action. Running them by hand once a month is free of that.
