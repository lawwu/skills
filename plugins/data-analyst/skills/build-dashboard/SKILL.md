---
name: build-dashboard
description: Build a single-file HTML dashboard a team can open from disk, share and trust. One headline metric, a few drivers, detail on demand, filters that recompute every number, and each tile showing its definition, period and data-as-of time. Numbers are filled from a saved query's result by a script and never typed. Use when someone asks for a dashboard, a KPI page or a metrics overview for a team, wants a recurring report they can open without a BI tool, wants an existing wall of charts cut down to what a decision needs, or asks whether a dashboard page still matches its data.
argument-hint: "<who reads it and what they decide from it>"
---

<!-- Draws on:
     nimrodfisher/data-analytics-skills (MIT, © 2026 Nimrod Fisher), dashboard-specification and recurring-report,
       https://github.com/nimrodfisher/data-analytics-skills
     anthropics/knowledge-work-plugins data plugin (Apache-2.0, Anthropic), build-dashboard,
       https://github.com/anthropics/knowledge-work-plugins/tree/main/data
     plannotator/effective-html (MIT, © 2026 plannotator), the single self-contained file contract,
       https://github.com/plannotator/effective-html
     Leonxlnx/taste-skill (MIT, © 2026 Leonxlnx), data-picture and workspace,
       https://github.com/Leonxlnx/taste-skill
     The bind-and-check idea is from agentic-ml's build-review-page in this repository. -->

# Build a dashboard

A dashboard is a **standing answer** to one question a named reader keeps asking. You write a **spec** that names fields and a query that produces one tidy table. A script computes every number from that table, writes one HTML file, and the page recomputes the same numbers in the browser under each filter. The spec holds no metric values.

For a one-off finding, use `tell-data-story`. For a single figure, use `build-chart`.

## 1. Name the reader and the decision

Write one sentence: "Each [how often], [who] reads this to decide [what]." It goes at the top of the page as `purpose`.

- If the sentence needs "and" between two readers or two decisions, build two dashboards. More filters do not serve a second audience.
- If the request is "everything about X", ask which decision comes first and build for that one. Say what you left out and why.
- Ask what the reader does when the headline moves. A metric nobody would act on is detail.

Done when the sentence names one reader, one cadence and one decision, and the person who asked has agreed to it.

## 2. Choose the metric hierarchy

- **Headline**: the one number the decision turns on.
- **Drivers**: up to six numbers that explain a move in the headline, ideally its factors (conversion = orders / sessions, so sessions and orders are drivers).
- **Charts**: up to four. The first sits beside the headline and shows it over time. Each of the others answers "where?" for the headline or a driver.
- **Detail**: one table by one dimension, closed until opened.

The build stops above these limits. That is the guardrail against a wall of charts; cut, or split by audience.

Take each definition from the team's standard: read a standard in the knowledge base when one is bound, and read warnings in the data context layer for the tables involved. With neither bound, write the definition you used and mark it as yours in the spec. Each definition names what is counted, the filters, and for a ratio the numerator and denominator ([reporting.md](../../references/reporting.md)).

Done when every metric has a definition a newcomer could recompute from, and every driver and chart can be tied to a move in the headline in one clause.

## 3. Write one query, at the grain the page filters on

The page needs one table: one row per period and per value of each filter dimension, holding **additive** columns only (counts and sums). The page builds ratios from those sums, so a rate stays right under any filter.

- Carry numerators and denominators, never a precomputed rate or average. A mean of daily rates is the classic wrong total.
- A distinct count over days, a median or a percentile does not add up across rows. Leave it off, or compute it in the warehouse for a fixed period with no filter and say so in its definition. The script accepts sums and ratios of sums only.
- Aggregate in the warehouse and embed aggregates. The page ships its data to everyone it is shared with, so no row-level or personal data goes in.
- Set `complete_through` to the last period that will not change. A partial day drawn as a drop is the most common false alarm on a dashboard.

Save the query under the analysis folder's `queries/`, estimate it, run it through the warehouse binding and save the result under `data/`. Run `review-sql` on it first: every number on the page inherits its mistakes. With the warehouse unbound and a file supplied by the user, record where the file came from as `origin` in place of `query`.

Done when the result is one row per period and dimension value, its totals reconcile to a number the team already trusts, and the query file is saved.

## 4. Write the spec and build

Write `spec.json` beside the query and data folders. [references/spec.md](references/spec.md) lists every key with a worked example; read it before writing the first spec.

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/build_dashboard.py" --spec spec.json --out dashboard.html
```

The build fails, with the fix in the message, when:

- a tile, chart or filter names a field that is not in the data
- rows repeat for one period and dimension value (a fan-out, so totals would double count)
- a value is null or not a number
- the data has no as-of time, no complete-through date, or no saved query or stated origin
- a target has no source (a target is the one number a person types, so it says who set it)
- the page would load anything from outside itself

Fix the query or the spec and build again. Editing a number in the built page is never the fix; the check below catches it.

For a different look, copy [assets/dashboard.html](assets/dashboard.html), change the colour tokens in `:root`, and pass the copy with `--template`. Read [references/design.md](references/design.md) before changing anything else.

Done when the build exits 0 and its printed tile values match what the query returns for the default period.

## 5. Check the page

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/build_dashboard.py" --check dashboard.html --data data/<file>
```

This recomputes each tile from the rows the page embeds, compares it with what the page shows, confirms the page loads nothing from outside, and confirms the data file has not changed since the build.

Then open the page in a browser when one is available:

- Pick one filter value and one period. Compare the headline with the same slice computed in the warehouse. A filter that leaves a number unchanged is a defect.
- Narrow the window to a phone's width: no sideways scrolling, no chart text under 12 px.
- Look in dark mode.
- Read each change line. A change is coloured only when it is larger than the usual swing between earlier periods of the same length; with too little history it stays plain. A rate shows its raw counts, and says "small sample" under 30 events.

Say plainly when no browser was available and the layout was not looked at.

Done when the check exits 0 and one filtered number has been reconciled against the warehouse.

## 6. Hand it over

Give the path, the purpose sentence, what was left off and why, and the refresh command (the query, then the build). Each refresh rebuilds the whole page from a fresh result.

When a review surface is bound ([systems.md](../../references/systems.md)), publishing there is a `needs-approval` action: say where the page would go and who could read it, and wait. Unbound, the file's path is its address.

When the reader needs the reason behind a move the dashboard shows, that is `explain-metric-movement`, and the write-up is `tell-data-story`.
