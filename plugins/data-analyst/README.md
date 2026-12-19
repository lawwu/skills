# Data Analyst Plugin

Agent skills for analysis work, for Claude Code and other agentic coding harnesses. Part of the [lawwu/skills](../../README.md) marketplace.

Each skill carries what a careful senior analyst knows and a capable generalist gets wrong: the order to do things in, the trap that makes a number wrong while the query runs fine, the check that would have caught it, and what to say when the data cannot support an answer.

## Installation

```bash
claude plugin marketplace add lawwu/skills
claude plugin install data-analyst@lawwu-skills
```

## Tell it where your systems are

```bash
/setup-data-systems
```

The skills name four roles and never a product: the **warehouse** (where queries run), the **data context layer** (what data exists and what is wrong with it), the **knowledge base** (standards, metric definitions, lessons and decisions) and the **review surface** (where a person comments and signs off). `setup-data-systems` looks at your repository, asks which system fills each role, checks each read operation against the real system, and writes one short file per role under `docs/agents/`.

It ships templates for BigQuery, Snowflake, PostgreSQL and DuckDB over local files, [Open Data Context Layer](https://github.com/lawwu/open-data-context-layer), a Quartz repository, [HTML Server](https://github.com/lawwu/html-server) and pull requests, plus a local choice for every role. The last three roles are the ones the [agentic-ml](../agentic-ml/README.md) plugin uses, with the same files, so a repository bound for one plugin is bound for the other. A role you leave out stays unbound, and skills that only read it carry on with the files or results you give them. See [systems.md](references/systems.md).

## What makes the numbers trustworthy

- **Data checks come before analysis.** A partial period, a join that multiplies rows or a changed definition is ruled out first.
- **Findings are proved on the data.** `review-sql` runs a check query for each trap it suspects and says "proved" or "suspected".
- **Arithmetic that fails silently is in scripts.** Sample sizes, lift intervals, the sample ratio test, mix and rate decompositions, retention matrices and seasonal ranges are computed by bundled scripts, each checked against a hand-worked case.
- **Every number carries its definition, population, period, grain and source**, an interval where it is an estimate, and a list of what was not checked. See [reporting.md](references/reporting.md).
- **Analysis only reads.** Changing data, running a query over the warehouse's budget and publishing outside the repository wait for your approval.

## Available Skills

| Stage | Skill | Description |
|-------|-------|-------------|
| Setup | [setup-data-systems](skills/setup-data-systems/SKILL.md) | Bind the warehouse, data context layer, knowledge base and review surface to the systems this repository uses; you invoke it, the agent never does |
| Understand the data | [explore-data](skills/explore-data/SKILL.md) | First contact with a table or file: grain and keys first, then nulls, distributions, time coverage, duplicates and join keys, ending in a profile and questions for the data's owner |
| Understand the data | [document-table](skills/document-table/SKILL.md) | Record what is known about a table in the data context layer: columns, grain, keys, warnings and measured joins, each claim measured or attributed |
| Query | [write-sql](skills/write-sql/SKILL.md) | Turn a question into a query that returns the right number, from the metric's definition and the tables' warnings, in the warehouse's dialect |
| Query | [review-sql](skills/review-sql/SKILL.md) | Review a query for correctness: the traps that make a query run and return the wrong number, each proved with a check query, then cost |
| Investigate | [explain-metric-movement](skills/explain-metric-movement/SKILL.md) | Explain why a metric changed with parts that add up: normal variation, data causes, mix against rate, the driver segment and the event behind it |
| Investigate | [reconcile-metrics](skills/reconcile-metrics/SKILL.md) | Find why two sources disagree on the same metric by aligning their definitions one difference at a time until the gap is explained |
| Investigate | [analyze-cohorts](skills/analyze-cohorts/SKILL.md) | Retention by cohort, with immature cohorts marked incomplete and cohorts compared at equal age |
| Investigate | [analyze-funnel](skills/analyze-funnel/SKILL.md) | Conversion funnels: steps, unit, ordering and window; the biggest leak by users lost; tracking gaps |
| Investigate | [segment-customers](skills/segment-customers/SKILL.md) | Split customers into groups someone can act on: rules and RFM before clustering, with stability checks and a profile of each group |
| Investigate | [analyze-time-series](skills/analyze-time-series/SKILL.md) | A metric over time: trend, seasonality, anomalies against an expected range, growth rates, and a simple forecast with an interval |
| Experiment | [design-experiment](skills/design-experiment/SKILL.md) | Design an A/B test before launch: metrics, randomization unit, sample size and duration, and a decision rule written down beforehand |
| Experiment | [analyze-ab-test](skills/analyze-ab-test/SKILL.md) | Analyze a test against its design: sample ratio first, then the lift with intervals, guardrails, peeking and segments, ending in ship, do not ship, extend or rerun |
| Check | [check-analysis](skills/check-analysis/SKILL.md) | QA an analysis before it reaches a stakeholder: re-derive the headline number, reconcile totals, and test whether the conclusion follows |
| Communicate | [tell-data-story](skills/tell-data-story/SKILL.md) | Turn findings into a summary or write-up a decision-maker acts on, with the answer first and the uncertainty kept |
| Communicate | [build-chart](skills/build-chart/SKILL.md) | One chart that says one thing, as code that regenerates it from the data |
| Communicate | [build-dashboard](skills/build-dashboard/SKILL.md) | A self-contained single-file HTML dashboard whose numbers are filled from saved query results by a script |

## Evals

Six cases with a known right answer, each a planted fault and a clean twin, in [evals/](evals/README.md).

## Sources

The skills are new writing that draws on [nimrodfisher/data-analytics-skills](https://github.com/nimrodfisher/data-analytics-skills) (MIT), Anthropic's [data plugin](https://github.com/anthropics/knowledge-work-plugins/tree/main/data) (Apache-2.0), [effective-html](https://github.com/plannotator/effective-html) (MIT) and [taste-skill](https://github.com/Leonxlnx/taste-skill) (MIT). Each skill names its sources in a comment below its frontmatter. The role and binding pattern follows [mattpocock/skills](https://github.com/mattpocock/skills).
