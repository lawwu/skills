---
name: analyze-cohorts
description: "Measure retention by cohort: define the cohort event, the return event and the period, build the cohort by age triangle with immature cells marked, and compare cohorts at equal age with their sizes and mix in view. Use when someone asks whether retention is improving, how many users are still active N days, weeks or months after signup or first purchase, when users drop off after joining, or whether users from one channel, plan or launch stay longer than another."
argument-hint: "<cohort event> <return event> [day|week|month]"
---

<!-- Draws on cohort-analysis in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) for the
cohort and retention-event definitions and its pitfalls; scripts/retention.py follows the idea of
its cohort_builder.py and retention_matrix.py. Survivorship and small-sample cautions follow the
statistical-analysis skill in anthropics/knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0, Anthropic). -->

# Analyze Cohorts

A blended retention rate mixes users of every age, so it moves when signups surge even if nobody behaves differently. A **cohort** fixes who is being followed; **age** is how long since they joined. Every comparison in this skill is between cohorts at the same age.

## 1. Define three things before any query

- **Cohort event**: what puts a user into a cohort and on which date (signup, first purchase, first use of a feature). One cohort per user.
- **Return event**: what counts as retained. Choose an action that reflects value (a purchase, a core action), since a login or a background sync keeps nearly everyone "active". Read the team's definition of active as a standard in the knowledge base when one is bound ([systems.md](../../references/systems.md)).
- **Period**: day, week or month, set by how often a healthy user returns. Monthly periods on a daily-use product hide the first week, where most of the loss happens.

Then choose the retention type and say which in every table:

- **Bounded** (classic): active in period k. Can rise and fall. The default.
- **Unbounded** (rolling): active in period k or any later one. Never rises with age, and grows the longer a cohort is watched, so it is read against one fixed horizon for all cohorts.

[references/retention-definitions.md](references/retention-definitions.md) covers calendar against relative periods, bracketed day-N retention, and revenue retention; read it when the person's wording ("day 7", "30-day", "net retention") leaves the definition open.

Done when the cohort event, return event, period, type and time zone are written in one sentence the person who asked agrees with.

## 2. Pull events at the right grain

From the warehouse, pull one row per user per active day (not per event): user id, activity date, signup date, and any attribute to split by, taken as of signup. Include every user in the cohort population, with a row for the cohort event itself, so a user who joined and never returned still counts in the cohort size.

Check before building: one cohort date per user, no activity dated before the cohort date, and cohort sizes that match the known signup counts for those periods.

Done when cohort sizes reconcile to an independent count of the cohort event.

## 3. Build the triangle

```
uv run "${CLAUDE_SKILL_DIR}/scripts/retention.py" events.csv --user user_id --date activity_date \
    --signup signup_date --period month --as-of 2024-03-31
```

`--as-of` is the last date with complete data. Add `--mode unbounded --horizon N` for rolling retention, `--counts` for users in place of rates, `--json` to save the matrix. The script prints cohort size and one column per age.

**Right-censoring**: a recent cohort has not lived long enough to have a value at higher ages. The script prints those cells as `..`. A cell whose period is still open is immature too, because a partial period always reads low. Carry the marking into every table and chart; an immature cell drawn as zero, or as a partial rate, turns into "retention collapsed in the latest cohort".

Cohorts flagged `!` are under the minimum size. Report their counts, and merge small cohorts into a longer period before reading a trend from them.

Done when the matrix shows a size for every cohort and every cell is a rate from a closed period or marked immature.

## 4. Read it at equal age

- **Down a column** (one age across cohorts): is retention at age k changing for newer cohorts? This is the "is retention improving" answer. Use only complete cells, so the newest cohorts drop out of the later columns.
- **Along a row** (one cohort as it ages): where does the curve fall fastest, and does it flatten? A curve that flattens above zero has a retained core; one that keeps falling does not.
- **Along a diagonal** (one calendar period across cohorts): a dip on a diagonal is something that happened on that date to everyone, such as an outage, a holiday or a tracking change. Rule it out as in `explain-metric-movement` before reading it as behaviour.

Give differences between cohorts with their counts. Two cohorts of 400 at 22% and 25% differ by 12 users, and the 95% interval on that 3-point difference is about ±6 points.

Done when each claim names the age, the cohorts compared and the counts behind both rates.

## 5. Check size and mix before explaining a change

A cohort that retains differently may simply be made of different users.

- **Size**: a cohort several times larger than its neighbours usually came from a campaign, a launch or an import, and brings lower-intent users with it.
- **Mix**: split the cohort by acquisition channel, plan, platform or country as of signup and build the matrix per group. When each group's retention is flat and the blend moved, the change is mix. Size it with the mix and rate method in [decomposition.md](../explain-metric-movement/references/decomposition.md).
- **Survivorship**: users retained at age 6 are the ones who survived to it. Comparing "users active in month 6" across cohorts, or correlating a behaviour with retention among survivors, selects on the outcome.

Done when the headline change is stated as rate, mix or both, with the split shown.

## 6. Answer

Lead with the comparison at equal age: "month-3 retention is 31% for the January to March cohorts and 36% for April to June". Then, following [reporting.md](../../references/reporting.md):

- The definitions from step 1, the as-of date and which cohorts are immature.
- The matrix with cohort sizes.
- The mix check and any diagonal effect.
- What was not checked.

An average across cohorts is weighted by cohort size and covers only the ages all of them have reached; say both when quoting one. Projecting lifetime or lifetime value from a curve that has not flattened is extrapolation: give it as a range, or decline.

Hand off to `build-chart` for the heatmap or curves, to `explain-metric-movement` when one cohort's change needs a cause, and to `check-analysis` before sharing.
