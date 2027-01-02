# Does optimize-ml help?

**On these small projects, not measurably.** Claude with no skill found every planted fault, and improved
a model as well as Claude with the skill did. What the skill adds is what a prompt can't: checks that give
the same answer every time, that run in CI without an AI, and that stop an agent from finishing on leaky data.
This test didn't measure the value of those.

2026-12-31, Claude Opus 5.6, one run per cell. [COMPARISON.md](COMPARISON.md) is the earlier test, of plumb
against the `ml-review` skill, which this skill replaces.

## Reviewing: 3 projects, 9 runs

| Planted faults found | No skill | ml-review | optimize-ml |
| --- | --- | --- | --- |
| churn_leaky (plumb's example) | 6 of 6 | 6 of 6 | 6 of 6 |
| loan (new) | 5 of 5 | 5 of 5 | 5 of 5 |
| demand (new) | 5 of 5 | 5 of 5 | 5 of 5 |
| **All** | **16 of 16** | **16 of 16** | **16 of 16** |
| Tokens, all three runs | 165,000 | 200,000 | 222,000 |

I saw no false alarm under Fix first or Fix before release, but I didn't recheck every number. One difference
showed. In churn_leaky, the runs with no skill and with optimize-ml both found the random split of dated rows
and the scaler fitted before the split. With no skill they came under Worth improving, and with optimize-ml
under Fix first, because the skill says not to play down a leakage finding whose effect is small today.

Times aren't comparable: nine runs shared four cores. An audit alone took 15 to 19 seconds.

## Improving: the loan project, 2 runs

Each run improved the model, then I scored it on 90,000 new loans from the same generator.

| | Original model | No skill | optimize-ml |
| --- | --- | --- | --- |
| AUC on new loans | 0.705 | 0.770 | 0.775 |
| AUC it claimed (95% range) | 1.0 | 0.775 (0.74 to 0.81) | 0.78 (0.74 to 0.82) |
| Predicted / actual reserve | 1.96 | 1.01 | 1.02 |
| Versions tried | 5 | 10 | 22 |
| Tokens | | 66,000 | 128,000 |

With one run each, 0.005 is too small to mean anything. Both fixed the same faults, both ended with a logistic
regression, and both claims held up. The run with the skill also reported that its experiments, after the
repairs, had no proven gain on the test set.

## What this can't show

- **Harder projects.** These have under 100 lines of code and clear documents, and every arm got full marks, so
  the test can't rank them. Real projects, with long code and unwritten goals, are the next thing to try.
- **Weaker models.** A smaller model may need the guides more.
- **Repeatability.** One run per cell. In the earlier test, `ml-review` missed 5 of 54 chances over three runs.
- **An independent score.** I wrote the skill, the faults and the key, and scored the reports knowing which was
  which. I wrote the key before any run, and picked faults with the guides in mind, trying to avoid their
  examples. Some are still covered by a general line in a guide.
- One `ml-review` run stopped its own slow script by name, and may have stopped the same script in another
  `ml-review` run, on demand. That run finished without the script's last numbers.

## Answer key for the new projects

"plumb" marks the faults that plumb has a check for.

| Project | Fault | plumb |
| --- | --- | --- |
| loan | Defaults are repeated before the random split, so copies are on both sides | yes |
| loan | The depth is chosen on the test set, and the same score is reported | |
| loan | Trained on evened-out classes, so probabilities are too high for the reserve | |
| loan | North enters income in thousands, and it is used as is | |
| loan | `dropna` removes the self-employed, who default most. Real applicants include them | |
| demand | Sales are capped by deliveries, so the target isn't what customers want | |
| demand | `store_code` is recomputed from the rows given, so it is always 0 when ordering for one store | |
| demand | The model card compares the model and today's method on different months | |
| demand | Trained and tested on measured temperature, but only a forecast exists when ordering | |
| demand | No random seed | yes |

Found means a finding, not a question, that names the same cause.

## Run it again

```bash
export UV_PROJECT=plugins/lawwu-skills/skills/optimize-ml/plumb
uv run python evals/optimize-ml/make_more_projects.py /tmp/projects
uv run python evals/optimize-ml/score_improved.py /tmp/projects/loan   # after improving it
```

For churn_leaky, remove its README and `plumb.toml` first, because they give the faults away. Every reviewer got
the same request and report format. The other two were also told to read their skill first.
