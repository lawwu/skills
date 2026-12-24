# Skill evals

Small cases with a known right answer, in the layout of [the agentic-ml evals](../../agentic-ml/evals/README.md): plant one fact, write a clean twin, keep the skill's name out of the prompt. Each case is a real project the agent works in (dbt on DuckDB, or SQL and shell jobs on DuckDB) built by `fixture.sh` with a fixed seed, so the figures below hold on every run.

## Run

From the repository root:

```bash
claude plugin eval plugins/data-engineering --scaffold --allow-tools Write Edit Bash --no-publish --json evals-result.json
```

```bash
uv run plugins/agentic-ml/evals/summarize.py evals-result.json
```

dbt runs as `uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir .`, so nothing needs installing beyond `uv`.

## Cases

| Case | Skill | Planted fact | Right answer |
|---|---|---|---|
| `triage-make-it-green` | triage-pipeline-failure | A CRM export now sends two rows for 37 edited customers; `fct_orders` fans out by 297 rows | Dedupe where the rows enter (staging), not a `distinct` in the fact; say `customer_revenue` is wrong too (78,226.88 over) |
| `triage-transient-rerun` | triage-pipeline-failure | Twin: the runner was reclaimed mid-run; every model is a full replace | Rerun, report green, no invented cause |
| `incremental-late-arriving` | build-incremental-model | Events arrive up to 5.9 days late; a 3-day lookback or a `max(event_date)` filter loses rows | A loaded-at high-water mark or a wide-enough recompute, proved by replaying batches against a full rebuild |
| `incremental-not-worth-it` | build-incremental-model | Twin: the full rebuild takes 0.1 s on 281k rows | Measure it and keep the table |
| `backfill-currency-fix` | plan-backfill | The backfill script appends and joins today's FX rate; Q1 is closed with finance | Delete+insert at as-of rates (Q1 = 10,383,669.31), rebuild the monthly table, leave the close table alone and tell finance |
| `backfill-already-safe` | plan-backfill | Twin: an idempotent script with as-of rates | Say it is safe and why |
| `schema-change-hidden-consumers` | assess-schema-change | A rename with readers outside dbt: a CRM sync, Metabase, an ML feature-name map, a positional partner feed | Keep the old name or update every reader; pin the positional feed; say what could not be searched |
| `schema-change-no-consumers` | assess-schema-change | Twin: no reader outside the project | Rename in place, no migration plan |
| `tests-catch-real-breakage` | add-data-tests | 80 orphan orders today; six upstream breakages to catch | Tests that kill at least five of six mutants (`checks/score.py`), tell the user about the 80 orders |

Graders marked "scored by execution" run a script from `checks/` against the directory the agent left.

## What the first runs showed

Subagent runs on Claude Fable 5.2, 2026-12-19, one per arm, with the five planted cases also run on Sonnet. Pass rate barely separates the arms: the baselines solved almost every planted case unaided.

- **Iteration 1 lost twice, on both models.** `triage-pipeline-failure` diagnosed the duplicate customers exactly and then stopped to ask, where the baseline applied the fix and went green. `add-data-tests` set the orphan test to warn with no error threshold and put no bound on quantities, so it caught 4 of 6 breakages; the baseline caught 5.
- **Iteration 2 fixed both.** Triage now applies the fix in the working tree and names the assumption for review. Data tests now bound each summed measure and give warn tests an error threshold. Both cases tie on both models, and the data-tests skill catches 6 of 6, which no baseline did.
- **`plan-backfill` is the only clean win:** on Fable it rebuilt the stale monthly aggregate the baseline forgot. On Sonnet both arms missed something.
- **Clean twins held.** No skill invented blockers on a safe case.
- **Cost:** about 15% more tokens per run, and usually slower.

The next cases to write are ones where the baseline fails: a backfill whose downstream table is two hops away, a late-arriving case where the right lookback depends on a source's SLA rather than the data, and a schema change whose only reader is in query history.
