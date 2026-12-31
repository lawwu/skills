---
name: optimize-ml
description: Review a machine learning project and make its model better in a way that holds up. Review - find what makes the results wrong or unsafe to use, such as leakage, a bad split, a label that doesn't match the goal, or a model no better than a simple one, by reading the project and running plumb's checks. Improve - fix leakage first, then run experiments that keep only gains larger than chance, with the test set scored once at the end. CI - run the same checks on every pull request. Use whenever someone wants to review, audit, sanity-check, debug, improve, tune or optimize an ML model, training pipeline, dataset split, features or evaluation, asks why a score looks too good or fell in production, wants an autoresearch or experiment loop, or mentions plumb, the ML Test Score or the Rules of ML. For linting, dependencies and repo settings, use optimize-repo.
hooks:
  Stop:
    - hooks:
        - type: command
          command: 'g=$(find "$CLAUDE_PROJECT_DIR" -maxdepth 4 -path "*/.plumb/gate.json" 2>/dev/null | head -n 1); [ -n "$g" ] || exit 0; d="$CLAUDE_PLUGIN_ROOT/skills/optimize-ml/plumb"; [ -d "$d" ] || d="$CLAUDE_PLUGIN_ROOT/plumb"; exec uvx -q --from "$d" plumb gate hook "${g%/.plumb/gate.json}"'
---

# Optimize an ML project

A better score only counts if the score can be trusted. So review comes before improvement, and
leakage is fixed before anything is tuned.

- **Review** ("is this model any good?", "why is AUC 0.99?"): the steps below. Change nothing.
- **Improve** ("make this model better"): do the review, then follow
  [references/improve.md](references/improve.md).
- **CI** ("check this on every pull request"): follow [references/ci.md](references/ci.md).

`plumb` below is short for this command, where `<skill-dir>` is the folder that holds this file:

```bash
uvx --from "<skill-dir>/plumb" plumb
```

It measures what code can: overlap, leaks, drift, baselines, slices, reproducibility. You judge
what it can't: whether the target serves the goal, and when each value is known. In tests each
found faults the other missed, so do both.

## 1. State the promise

Read the documents, then the code. Write down in one sentence each:

- who acts on a prediction, when, and what they do;
- what the target means according to the documents;
- what the target means according to the code that builds it.

Where the last two differ, or the target doesn't serve the decision, you have a finding. Read
[references/judging.md](references/judging.md) on every review: it shows how to test this and
the other rules no number settles.

## 2. Trace every input

For each model input, find where it is computed, from which rows, and when its value is known.
Compare that with the moment the prediction is made. Do the same for the split, and for serving
code if there is any. Done when every input has an answer or is marked unknown.

## 3. Measure

If the project has a `plumb.toml`, use it. If not, write one in a scratch folder: `plumb init
<scratch>` gives a template. Paths in it are relative to the project. Set `train`, `test`, `label`,
`time_column` and `id_columns` when they exist; checks without what they need are skipped. If the
project only splits in memory, save its train and test rows to the scratch folder.

```bash
plumb audit <project> --config <scratch>/plumb.toml --out <scratch>/report
uv run <skill-dir>/scripts/measure.py <train> <test> <label> <feature> ...
```

The audit loads the saved model, which runs its code, so leave out `[model]` if the project isn't
trusted. If the model needs the project's own packages, see
[plumb/README.md](plumb/README.md#the-projects-own-packages).

Start from `actions` in `report.json`; `plumb checks <ID>` explains one. Then read the tables
from `measure.py` for what plumb has no check for, such as people on both sides of the split or a
999 that means unknown. [references/measuring.md](references/measuring.md) says how each number
misleads. Without data, say so and go on.

## 4. Go through the rules

Give each rule in [references/rules.md](references/rules.md) that applies one verdict:
**problem**, **fine**, or **can't tell**. A missing practice is a problem only if it matters for
this project at its stage.

## 5. Try to refute each problem

Look for the reason it isn't one: a filter elsewhere, a documented choice, a difference within
noise, an unused column. Open the cited line again, or run the number again. Drop what doesn't
survive. The exception is a leakage finding from plumb whose effect is small today: keep it, and
say that it is small.

## 6. Report

Most important first, in these groups:

- **Fix first**: the scores or the target can't be trusted until this is fixed.
- **Fix before release**: it can hurt people who rely on the model, or let a bad one through.
- **Worth improving**: useful, not urgent. Five at most.
- **Questions**: what only a person can answer. Five at most.

One line for the finding, one for the evidence (a line of code or a document, or a number you
measured), one for the fix, and the check or rule ID. Mark each **measured** or **judged**. An
empty group is a good result; say "none". End with what you couldn't check.
