---
name: analyze-time-series
description: "Describe and explain one metric over time: complete periods only, trend separated from seasonality and noise, year-over-year on aligned periods, anomalies judged against an expected range, growth rates computed correctly, and a simple forecast only with an interval and a naive benchmark. Use when someone asks whether a metric is growing or the rise is seasonal, what the growth rate is, whether a spike or dip is unusual, how this year compares with last, or for a rough projection for planning."
argument-hint: "<metric> [day|week|month] [period]"
---

<!-- Draws on time-series-analysis in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) and on the
trend, growth and forecasting sections of statistical-analysis in anthropics/knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0, Anthropic).
scripts/seasonal_naive.py follows the seasonal naive method and interval in Hyndman and
Athanasopoulos, Forecasting: Principles and Practice. -->

# Analyze Time Series

A series is level, **trend**, **seasonality** and noise read together. Most wrong statements about a metric over time come from comparing two points that differ in season, length or completeness. Make the periods comparable first.

## 1. Make the series regular and complete

Pull the metric from the warehouse at one grain (day, week or month), one row per period, with its definition from the knowledge base standard when one is bound ([systems.md](../../references/systems.md)).

- **Complete periods only.** Drop the current period, and any period whose data is still arriving. A partial last point reads as a drop on every chart.
- **No gaps.** A period with no rows is missing from a `GROUP BY`. Join to a calendar so each period appears, and decide per gap whether it is a true zero or missing data.
- **One definition throughout.** A step on a single date that every segment shares is usually a tracking, definition or pipeline change. Find those dates and either restate the earlier data or analyse each side separately.
- **Enough history.** Seasonality needs two full cycles to tell from coincidence: two years for an annual pattern, a few weeks for a weekly one.

Done when the series has one row per period with no gaps, ends on a complete period, and each known break in definition is dated.

## 2. Separate seasonality from trend

Find the cycle before describing direction. Average the metric by position in the cycle (weekday, day of month, month of year) and plot the years over one another on the same axis.

Then read trend from a view that holds the season fixed:

- A **trailing sum or mean over one full cycle** (7 days, 28 days, 12 months). A 30-day window on daily data holds four or five weekends depending on the date, and wobbles for that reason alone.
- **Year over year on aligned periods.** For daily data compare with 364 days earlier, the same weekday. For months, account for the number of weekdays and weekend days in each. Holidays that move (Easter, Lunar New Year, Ramadan, Thanksgiving week) shift between weeks and months from year to year; compare holiday period with holiday period.

[references/growth-and-calendar.md](references/growth-and-calendar.md) has the alignment rules for 53-week years, leap days and month length; read it when the comparison spans a year boundary or a holiday.

Done when you can state the cycle length, the size of the seasonal swing relative to the level, and the trend from a season-free view.

## 3. Compute growth correctly

- **Compare like with like**: a full period with a full period of the same season. Month over month on a seasonal metric measures the season.
- **Compound growth** between two points n periods apart is `(end / start)^(1/n) − 1`. The mean of the period growth rates overstates it: +50% then −50% averages to zero and ends at 75% of the start.
- **Endpoints**: a compound rate uses only the first and last values. When either is unusual, compute it between trailing-cycle averages, and show the series.
- **Base effects**: growth against a depressed base looks like acceleration. When last year held a dip or a spike, show the two-year stack (growth against two years earlier, annualised) beside year over year.
- **Annualising** a weekly or monthly rate compounds its noise: 2% a month is 27% a year, and a month that happened to be 3% reads as 43%. Annualise only a rate measured over several periods.
- **Small or negative bases**: growth from near zero is unbounded and from a negative value is meaningless. Report the change in units.
- **Rates of rates**: a conversion rate moving from 4% to 5% is one percentage point and 25%. Say which.

Done when every growth figure names its two periods, its formula, and whether the periods are complete and seasonally matched.

## 4. Judge anomalies against an expected range

A point is unusual relative to what was expected for that position in the cycle, with the usual size of the miss as the yardstick. Looking at the chart, or a z-score on the raw level, flags every seasonal peak and misses a quiet Monday that should have been busy.

```
uv run "${CLAUDE_SKILL_DIR}/scripts/seasonal_naive.py" series.csv --date day --value orders --season 7
```

The script expects each point to equal the same point one season earlier plus the median change, sets the range at three robust standard deviations of that difference, and lists points outside it. A flagged point becomes the base for the point one season later; the script marks that later flag as an **echo**.

For each flagged point, check the calendar first (a holiday, a moved holiday, a period boundary), then the data causes in `explain-metric-movement`, which also finds the driver. Separate a **spike** (one period, then back) from a **level shift** (every later point sits at a new level). A level shift is the more important finding, and after it the earlier history is a poor guide to the range.

Done when each point outside its range is explained, attributed to the calendar or the data, or listed as unexplained.

## 5. Forecast only on request, with an interval and a benchmark

A projection for planning comes from the same script with `--horizon N` (add `--drift` for a series with steady growth):

- The forecast is **seasonal naive**: the value one season earlier, with a prediction interval that widens with each full season ahead. Give the interval with every number.
- The script prints the mean absolute error of seasonal naive and plain naive over the history. The lower one is the **benchmark**. Any other method (a trend line, smoothing, a model) is used only after it beats the benchmark on periods held out from fitting, with both errors shown.
- Keep the horizon within one cycle, or two with the interval shown. Past that the interval is wider than most decisions can use; say so.
- A forecast extends the past pattern. List what it does not know: planned launches, price changes, campaigns, a level shift in the last cycle.

Hand off to `select-approach` in the agentic-ml plugin, which leads to its `build-baseline`, when the forecast will be produced on a schedule, feeds a system or a budget commitment, covers many series, depends on drivers such as price or spend, or needs an interval narrower than this one.

Done when each forecast value has an interval and its level, the benchmark errors are shown, and the assumptions are listed.

## 6. Answer

Lead with the direction and its size on a season-free basis: "orders are up 12% year over year on matched weeks; December's rise is the usual seasonal one". Then, following [reporting.md](../../references/reporting.md):

- The metric, grain, period covered and the last complete period.
- Cycle and seasonal swing, trend, growth figures with their formulas.
- Points outside the expected range and what explains each.
- The forecast with interval and benchmark, when one was asked for.
- Breaks in definition, and what was not checked.

Hand off to `build-chart` for the chart (raw series, the trailing-cycle line and the expected range on one axis), to `explain-metric-movement` for the cause of a shift, and to `check-analysis` before sharing.
