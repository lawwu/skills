# Data Engineering Skills

Skills for data engineering work that changes infrastructure and costs money. Each one measures first, proposes changes with an estimated saving and its basis, and waits for approval before anything is created, altered or deleted.

The skills read the warehouse binding at `docs/agents/warehouse.md` when the repository has one. `/setup-data-systems` from the `data-analyst` plugin writes it.

## Install

```bash
claude plugin marketplace add lawwu/skills
claude plugin install data-engineering@lawwu-skills
```

## Available Skills

| Skill | Description |
|---|---|
| [optimize-bigquery-cost](skills/optimize-bigquery-cost/SKILL.md) | Find where a BigQuery bill goes, rank what drives it, and propose the largest savings first: query rewrites, partitioning and clustering, storage billing and retention, capacity, and guardrails that stop a repeat. |
