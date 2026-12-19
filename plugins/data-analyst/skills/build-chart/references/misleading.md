# Misleading-chart checklist

Walk every row before a chart is shared. Each has a test you can run on the figure or its data, and a fix. Severity follows [reporting.md](../../../references/reporting.md): `blocker` when the chart supports a wrong conclusion, `high` when it overstates one, `medium` when a careful reader could be misled.

## The scale

| Pattern | Test | Fix | Usual severity |
|---|---|---|---|
| Bars or areas that do not start at zero | Read the lowest tick of the value axis | Start at zero, or switch to dots or a line | high |
| A narrow axis that inflates a small move | Compare the move with the usual period-to-period variation | Widen the axis, or show enough history that the wobble is visible | high |
| Two y axes | Count the value axes | Two charts stacked on a shared x axis, or index both series to 100 at a stated date | high |
| An unlabelled log scale | Check tick spacing against tick values | Write "log scale" on the axis, and prefer linear when the reader will read differences | high |
| Uneven time spacing drawn as even | Diff the x values | Use a true time axis; mark gaps | high |
| Different scales across small multiples | Compare tick labels between panels | Share the scale, or state in the caption that each panel has its own | medium |
| Area or bubble size that scales by radius | Check whether value maps to radius or area | Map value to area, or use bars | high |
| 3D or perspective | Look | Remove it | medium |

## The data behind the marks

| Pattern | Test | Fix | Usual severity |
|---|---|---|---|
| The last period is incomplete | Compare the last period's end with the data's as-of time | Leave it off or draw it dashed, and say which | blocker |
| A cherry-picked window | Extend the x axis one cycle earlier and later; see if the claim survives | Show the longer window, or state why this one | high |
| A cumulative line used to show growth | Check whether the series can ever go down | Plot the per-period value | high |
| Raw counts where a rate is meant | Ask whether the groups differ in size | Divide by the population; show the denominator | high |
| Rates on small samples drawn as solid | Find the smallest denominator | Add intervals, or drop groups under about 30 events and say so | high |
| A mean hiding the spread | Plot the distribution once | Show the distribution, or the median with an interval | medium |
| A smoothed line with the smoothing unstated | Compare with the raw series | Draw raw points behind it and name the window in the subtitle | medium |
| An average of averages | Recompute from numerators and denominators | Use the pooled rate | blocker |
| A changed definition inside the range | Read warnings in the data context layer when one is bound; look for a level shift on one date | Annotate the change, or split the chart at it | blocker |
| Survivors only | Ask who is missing from the population | State the population in the subtitle; add the missing group | high |
| A mix shift read as a real change | Break the measure down by the largest segment | Show the segments; hand to `explain-metric-movement` | high |
| Categories that overlap or do not sum | Sum the parts | Use exclusive categories, or avoid a part-to-whole form | high |

## The reading

| Pattern | Test | Fix | Usual severity |
|---|---|---|---|
| A title that claims more than the picture | Cover the title and describe the chart | Soften the title or change the chart | high |
| "Because" where the chart shows "after" | Look for a comparison group or a mechanism | Say "after", or add the control series | high |
| A trend line with no model behind it | Ask what was fitted and on which points | Remove it, or state the fit and its interval | medium |
| A forecast drawn like history | Find where measured data ends | Dash the forecast, shade its interval, mark the boundary | high |
| Uncertainty left off an estimate | Ask whether the value came from a sample, a test or a model | Draw the interval and state its level | high |
| Colour as the only cue | View in greyscale | Add labels, position or line style | medium |
| Red and green as the only pair | Simulate red-green colour blindness | Blue and orange, plus a second cue | medium |
| A rainbow or diverging scale on ordered data | Check whether the data has a meaningful midpoint | Single-hue scale for ordered data; diverging only around a real midpoint | medium |
| A legend the reader has to cross-reference | Count the trips between legend and marks | Label directly | low |
| Too many series | Count lines | Highlight one, or small multiples | medium |
| Truncated or sorted-to-flatter categories | Check the sort order and what "Other" hides | Sort by value; state what was grouped | medium |
| Missing unit, period or source | Read the subtitle against what a number carries | Add them | medium |
| Precision the data cannot support | Compare decimals shown with the sample size | Round | low |
