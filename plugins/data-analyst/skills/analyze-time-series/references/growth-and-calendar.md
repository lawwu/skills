# Growth arithmetic and calendar alignment

## Growth formulas

| Quantity | Formula | Note |
|---|---|---|
| Period growth | `(y_t − y_{t−1}) / y_{t−1}` | Both periods complete and the same length |
| Year over year | `(y_t − y_{t−m}) / y_{t−m}`, m = periods per year | Aligned as below |
| Compound rate over n periods (CAGR when the period is a year) | `(y_end / y_start)^(1/n) − 1` | n is the number of intervals: 2021 to 2024 is n = 3 |
| Average growth rate | Geometric: `(Π (1 + g_i))^(1/n) − 1` | The arithmetic mean of `g_i` is biased upward |
| Annualised from a monthly rate | `(1 + g)^12 − 1` | Multiplying by 12 understates it |
| Two-year stack | `(y_t / y_{t−2m})^(1/2) − 1` | Removes a one-year base effect |
| Log growth | `ln(y_t / y_{t−1})` | Adds across periods and across multiplicative factors |
| Contribution to growth | `(part_t − part_{t−1}) / total_{t−1}` | Sums across parts to total growth |

Worked check: 100 → 150 → 75. Period growth +50%, −50%. Arithmetic mean 0%. Geometric mean `(1.5 × 0.5)^(1/2) − 1 = −13.4%` per period, which reproduces 100 → 75.

Counting n: the most common CAGR error is using the number of data points. Five annual values span four intervals.

A share of a total and the total's growth move separately. A segment can grow 40% and lose share when the total grew 60%. Quote growth and share together.

For a ratio metric (conversion, average order value), compute the ratio from summed numerators and denominators for each period and then take growth. Growth of the average of daily ratios is a different number.

## Aligning periods

**Daily data, year over year.** Compare with 364 days earlier (52 weeks), which is the same weekday. The same calendar date falls on a different weekday, and for most business metrics weekday matters more than date. The cost: each year the 364-day comparison slips one day (two after a leap day) against the calendar, so fixed-date events (the 1st of the month, 25 December, a payday) drift out of alignment. Compare those days date to date, and say so.

**Weekly data.** ISO weeks run Monday to Sunday; week 1 holds the year's first Thursday. Some years have 53 weeks (2020, 2026, 2032). In a 53-week year, either compare week 53 with week 1 of the following year, or shift the whole comparison by one week, and state the choice. A week that straddles a year boundary belongs wholly to one ISO year; grouping by calendar year and week number together splits it in two partial weeks.

**Monthly data.** Months differ in length (28 to 31 days) and in how many weekends they hold (four or five). February against January is 9.7% shorter in a common year. For a metric with a weekly cycle, compare on a per-day basis, or per weekday type, or use 4-4-5 retail periods when the business reports that way. A leap day adds 3.6% to February.

**Moving holidays.** Easter moves between 22 March and 25 April, so it crosses the first-quarter boundary. Lunar New Year falls between 21 January and 20 February. Ramadan moves about eleven days earlier each year. Thanksgiving in the United States is the fourth Thursday of November, which puts the following Monday in November in some years and December in others. Align the holiday window with last year's holiday window, and the surrounding ordinary weeks with ordinary weeks.

**Time zones and daylight saving.** A day in local time is 23 or 25 hours long on the switch dates. Hourly series in local time have a missing or repeated hour. Series stored in UTC and reported by local day shift their daily boundary twice a year.

## Seasonality without a model

- **Seasonal index**: the mean of the metric at each cycle position divided by the overall mean, computed over whole cycles. Dividing the series by its index gives a seasonally adjusted view. With a strong trend, compute the index on the ratio to a centred full-cycle moving average, or the trend leaks into the later positions.
- **Multiplicative or additive**: when the seasonal swing grows with the level, work in ratios or logs. `seasonal_naive.py` works on differences; for a series whose swing scales with its level, pass the log of the value and exponentiate the results.
- **Two cycles at once** (weekly within yearly) on daily data: a 7-day trailing mean removes the weekly cycle, and year over year at 364 days then handles the annual one.

## Reading a level shift

After a shift, the seasonal difference stays large for one full season, then returns to normal as the comparison base moves past the shift date. A run of flagged points one season long, all on the same side, is one event. Date it at the first flagged point, and compute the range for later points from the history after it.
