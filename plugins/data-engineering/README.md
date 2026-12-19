# Data Engineering Skills

Skills for data engineering work that changes data and infrastructure: pipelines that fail, models that go incremental, backfills, schema changes, data tests and warehouse cost. Each one measures first, says when the plan is already fine, and waits for approval before anything is created, altered, deleted or overwritten.

The skills read the warehouse binding at `docs/agents/warehouse.md` when the repository has one. `/setup-data-systems` from the `data-analyst` plugin writes it.

## Install

```bash
claude plugin marketplace add lawwu/skills
claude plugin install data-engineering@lawwu-skills
```

## Available Skills

| Skill | Description |
|---|---|
| [add-data-tests](skills/add-data-tests/SKILL.md) | Add a small set of data tests that catch real breakage and stay quiet otherwise: expectations measured from the data, the grain, the join keys and one reconciliation per model, each test proved able to fail. |
| [assess-schema-change](skills/assess-schema-change/SKILL.md) | Before a column or table is renamed, dropped, retyped or changes meaning, find everything that reads it, including the readers a name search misses, and pick a migration that does not break them. |
| [build-incremental-model](skills/build-incremental-model/SKILL.md) | Decide whether a model should be incremental, then build one that stays equal to a full rebuild: the filter, key and window come from measured lateness, and the result is diffed against a full rebuild. |
| [optimize-bigquery-cost](skills/optimize-bigquery-cost/SKILL.md) | Find where a BigQuery bill goes, rank what drives it, and propose the largest savings first: query rewrites, partitioning and clustering, storage billing and retention, capacity, and guardrails that stop a repeat. |
| [plan-backfill](skills/plan-backfill/SKILL.md) | Make a backfill safe to run and re-run: a write that replaces the range, past dates read with past inputs, downstream tables rebuilt in order, frozen numbers left to their owner, and totals compared before and after. |
| [triage-pipeline-failure](skills/triage-pipeline-failure/SKILL.md) | Find the root cause of a failed pipeline run or data test before anything is rerun or made green: the first failure, whether a rerun is safe, what is wrong or stale now, and the fastest safe way out. |
