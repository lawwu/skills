# Improve a model

Work on a branch. Do the review in [SKILL.md](../SKILL.md) first, and keep its scratch report to
compare with at the end.

## 1. Turn on the leakage gate

Put a `plumb.toml` in the project (`plumb init .`), with `[data]` filled in, and commit it. Then:

```bash
plumb gate on
```

It runs four checks: a feature that gives away the answer (MLR202), preprocessing fitted before
the split (MLR203), test rows copied from train (MLR201) and test data from the training period
(MLR204, only with a `time_column`). In Claude Code, you then can't finish a turn while one is open,
up to three tries. In other agents nothing stops you, so run `plumb gate check` yourself before you
finish.

- Fix the cause: the data, the split or the code. Ignoring a check, loosening its tolerance or
  removing the data path leaves it open.
- If a finding is wrong, show the user why. Only with their agreement, add it to `plumb.toml` as
  `[gate] waive = { MLR201 = "the reason" }`.
- The gate sees these four kinds only. The leaks you found by judging, such as a count that includes
  later events, are yours to fix.

## 2. Fix, then set the new starting point

Fix everything under **Fix first**, one commit each. Retrain with the project's own script and
audit again. The score often drops. That lower score is the real one: report it as the starting
point, and never compare a later score with the leaky one.

If fixing something changes the target, or what the model is for, ask the user first.

## 3. Pick what to try

Take ideas from the audit before inventing any:

| The audit says | Try |
| --- | --- |
| a linear model does as well (MLR303, MLR305) | the linear model, or a much smaller version of this one |
| features that can go (MLR306) | dropping them |
| overfitting (MLR301) | shallower trees, stronger regularization |
| underfitting, or boosting does better (MLR302, MLR304) | features that combine columns, another kind of model |
| a search stopped at its edge (MLR308) | a wider range |
| groups or dates that score badly (MLR405, MLR407) | features that tell them apart, or more rows of them |

When these run out, new information usually beats more tuning. Tell the user which data is missing.

## 4. Run the experiments

For scikit-learn style models, let plumb keep score. Add to `plumb.toml` and commit:

```toml
[research]
build = "src/train.py:build_model"   # returns an unfitted model
edit = ["src/train.py"]              # the only files an experiment may change
experiments = 20
```

If no function returns an unfitted model, split one out of the training script first, without changing
what it does. Then run `plumb research start`, which writes `.plumb/program.md`. Follow that file:
it has the loop and its rules. In short, make one change, run `plumb research try -m "what and why"`,
and let it keep or undo the change. An undone edit is saved as `.plumb/research/<tag>/NNN.patch`; the next
try starts again from the last kept version. It keeps a gain only if it is larger than chance across the
folds, or if the code got smaller and the score held.

plumb judges one metric. If people act on the probabilities or amounts themselves, also compare the
average prediction with the average outcome on the validation folds after each kept change: AUC can rise
while they get worse.

For other models, follow the same rules by hand: fixed validation folds inside train, one change at a
time, a written log of every try, and a gain counts only if it is more than two standard errors of the
fold-by-fold difference.

Either way, don't open the test data until the end, and don't try random seeds as experiments.

## 5. Finish

1. `plumb research finish` scores the first and best versions once on the test set.
2. Retrain with the project's own script, so that the saved model matches the code. Run the
   project's tests.
3. `plumb audit .`, then `plumb gate off`. It refuses while a check is open, unless the
   user decided to stop there: then add `--reason "what they said"`.
4. Report: the starting score after fixes, the final test score with its range, what was kept,
   how many experiments were tried, and what is still open. If the range includes no change, say the
   model didn't get better. A smaller model with the same score is a good result.
