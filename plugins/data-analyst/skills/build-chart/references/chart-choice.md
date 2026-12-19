# Choosing the form

Start from the comparison in the claim, find its row, then read what the form needs from the data. The last column is the usual wrong choice and why it fails.

## By comparison

| The claim | Draw | Needs from the data | Usually wrong here |
|---|---|---|---|
| A measure changed over time | Line, time on x | Equal, complete periods; one row per period and series | Bars for many periods (clutter); an area for a rate (the fill means nothing) |
| It changed at an event | Line with the event marked, and enough history before it to show the usual wobble | At least as many periods before as after | Two bars, before and after: hides whether the move is unusual |
| Two points in time, many groups | Slope chart, or dumbbell (two dots joined) sorted by the change | One value per group and time | Grouped bars: the reader compares bar pairs one at a time |
| A ranking | Horizontal bars, largest first, value at the tip | One value per category | Vertical bars with rotated labels; alphabetical order |
| A ranking of rates with different sample sizes | Dots with interval bars, sorted | Numerator and denominator per group | Bars: a 40% from 10 users looks as solid as a 40% from 10,000 |
| Shares of one whole | Sorted bars of the shares, or a single stacked bar for three or fewer parts | Parts that sum to the whole, and are exclusive | Pie or donut with more than three slices; any 3D |
| Composition over time | Stacked bars or area with at most four parts, the part of interest at the bottom; or small multiples of each part | Parts that sum to the whole each period | A stack of eight colours: only the bottom layer can be read |
| How values are spread | Histogram with sensible bins; a dot strip under about 50 points | Row-level values or binned counts | A bar of the mean: hides skew, outliers and two peaks |
| Spread compared across groups | Box plots or small-multiple histograms on a shared x axis | Row-level values per group, n per group | Bars of means with no interval |
| Two measures move together | Scatter; log axes if either spans decades; a fitted line only when a model was fitted | One row per unit, both measures | Two lines on two y axes: the crossing point is an artefact of the scales |
| Distance from a target or from zero | Bars or dots around the reference line, coloured by side | The reference value, with its source | A gauge; red and green as the only cue |
| An estimate with uncertainty | Point with an interval bar; a band along a line | Lower and upper bounds, the level, n | A bare bar or line that reads as exact |
| Steps of a funnel | Horizontal bars of the count at each step, with the step-to-step rate written between them | The same population followed through each step | A tapering funnel shape: the areas do not match the numbers |
| Two categorical dimensions | Heatmap with a single-hue scale and the value written in each cell | A full grid, few enough cells to read | A rainbow colour scale; cells with no numbers |
| Retention by cohort | Cohort table shaded by value, or one line per cohort with the newest highlighted | Cohorts of equal definition; incomplete cells left blank | Averaging across cohorts of different ages |
| Many series, same measure | Small multiples on a shared scale, ordered by the measure | Same grain for every series | One plot with a legend of twelve colours |
| A place matters | A map only when geography is the claim; otherwise ranked bars | Regions the reader recognises | A choropleth of raw counts: it draws population |

## Decisions that come up

**Line or bars for time?** A line when the reader should see the trend and there are more than about eight periods. Bars when each period is a separate total to compare and there are few.

**Does the axis start at zero?** Bars, areas and anything read as a length: always. Lines and dots: the axis may start higher when the variation is the point, with every tick labelled. Then check that the visual size of the move matches how much it matters; a 0.2 point wobble stretched to full height is a misleading chart with a truthful axis.

**One chart or small multiples?** Up to four series share a plot if each can be labelled at its end without overlap. Past that, highlight one and grey the rest when the claim is about one series, or use small multiples when the reader should compare shapes. Small multiples share axes unless the claim is about shape alone, and the caption says which.

**How much history?** Enough for the reader to see the usual variation before the event: a full cycle of whatever seasonality the measure has (a week of days, a year of months).

**How many categories?** Rank and show the top eight to twelve; group the rest as "Other" only when its total is small, and say how many it holds.

**Table or chart?** A table when the reader looks up exact values or there are fewer than about six numbers. A chart when the shape is the message.

**Static or interactive?** Static for a write-up or slide: the reader sees what you chose to show. Interactive only when the reader will ask their own follow-up, and then the default view still states the claim with no interaction.
