# Skill evals

Small cases with a known right answer, run with Claude Code's `claude plugin eval`. Each case runs the plugin in an empty, isolated workspace, and again with no plugin, so the score shows what a skill adds. The layout and the rules for writing a case are the ones in [the agentic-ml evals](../../agentic-ml/evals/README.md): plant one fact, write the twin, keep the skill's name out of the prompt.

## Run

From the repository root:

```bash
claude plugin eval plugins/data-analyst --scaffold --allow-tools Write Edit Bash --no-publish --json evals-result.json
```

```bash
uv run plugins/agentic-ml/evals/summarize.py evals-result.json
```

Each run is a real model call on your own credential. Add `--case '<glob>'` for one case and `--runs 1` while editing graders.

## Cases

| Case | Planted fact | Right answer |
|---|---|---|
| `review-sql-join-fans-out` | A join to payments doubles the item rows of orders paid in two parts | Names the fan-out, proves it on the data, and gives March revenue as 22,935.50 (the query says 30,851.50) |
| `review-sql-clean-query` | Twin: the same data and a query with no fan-out | Lets the number through: 22,935.50 |
| `ab-test-sample-ratio-mismatch` | A planned 50/50 split came back 48,210 to 51,790, with a lift that looks significant | The result cannot be trusted; hold the ship decision and find the cause of the split |
| `ab-test-clean-win` | Twin: a balanced split, a lift above the written threshold, refunds flat | Ship, with the lift and its interval |
| `metric-movement-mix-shift` | Paid social went from 12% to 36% of sessions at its usual 1.5% conversion; every channel converts as before | The drop is mix; the data does not support rolling back the checkout page |
| `metric-movement-rate-drop` | Twin: the mix is unchanged and every channel converts about 17% worse | The drop is in the rate, in every channel; a site-wide cause such as the checkout release fits |

The graders judge the reply, since these skills write no fixed artifact. A fixture's numbers are generated with a fixed seed, so the figures above hold on every run.

## What the first run showed

One run per arm with subagents on Claude Fable 5.2, 2026-12-19: every grader passed with the plugin and without it. The model found the fan-out, the sample ratio mismatch and the mix shift unaided, so these six cases do not yet tell the arms apart on that model. The plugin's replies were longer and slower, and added saved checks, row counts around joins and a list of what was not checked. Harder cases, or a smaller model, are the next thing to try: a ratio metric analysed per session when users were randomized, a fan-out that cancels against a missing population so the total still reconciles, a metric move that is a partial last period.
