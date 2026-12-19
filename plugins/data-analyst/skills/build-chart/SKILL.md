---
name: build-chart
description: Make one chart that says one thing, as code that regenerates the figure from the data. Picks the form from the comparison being made, puts the takeaway in the title, labels marks directly, keeps axes honest, draws uncertainty where it exists and stays readable for colour-blind readers and in light and dark. Use when someone asks to chart, plot, graph or visualise a result, asks which chart type fits their data, wants a chart fixed because it is cluttered or hard to read, asks whether a chart is misleading, or needs a figure for a write-up, a slide or an HTML page.
argument-hint: "<the point the chart has to make, and the data>"
---

<!-- Draws on:
     nimrodfisher/data-analytics-skills (MIT, © 2026 Nimrod Fisher), visualization-builder,
       https://github.com/nimrodfisher/data-analytics-skills
     anthropics/knowledge-work-plugins data plugin (Apache-2.0, Anthropic), create-viz and data-visualization,
       https://github.com/anthropics/knowledge-work-plugins/tree/main/data
     plannotator/effective-html (MIT, © 2026 plannotator), figures that carry the explanation,
       https://github.com/plannotator/effective-html
     Leonxlnx/taste-skill (MIT, © 2026 Leonxlnx), data-picture,
       https://github.com/Leonxlnx/taste-skill -->

# Build a chart

A chart is an argument: one **claim**, and the picture that lets the reader check it in a few seconds. The deliverable is the script that draws it from the data, so the figure can be rebuilt when the data changes and nobody has to trust a hand-placed mark.

For several figures around a decision, use `tell-data-story`. For a page a team reopens, use `build-dashboard`.

## 1. Write the claim first

Finish this sentence before choosing anything: "In a few seconds the reader should see that ...". It names a change, a difference, a share, a spread, a relationship or a gap from a reference.

- If the sentence has an "and", it is two charts.
- If the claim is one number, write the number in the text and draw nothing.
- If the reader needs exact values to look up, give a table.
- If you cannot write the sentence yet, the analysis is unfinished: go back to `explore-data` or the skill that owns the question.

The data has to be trusted before it is drawn. A chart of a partial last period, a fanned-out join or a changed definition makes a wrong number persuasive. Run the data checks first, and `review-sql` on the query behind the figure.

Done when the claim is one sentence and you can name the two things being compared.

## 2. Pick the form from the comparison

| The claim is about | Draw |
|---|---|
| Change over time | Line, time on the x axis |
| Ranking | Horizontal bars, sorted |
| Part to whole | Sorted bars of shares, or one stacked bar |
| Distribution | Histogram, or a dot strip for few points |
| Relationship | Scatter |
| Deviation from a reference | Bars or dots around a zero or target line |

[references/chart-choice.md](references/chart-choice.md) has the variants (two points in time, composition over time, many groups, intervals, funnels) and what each form needs from the data. Read it when the claim does not fall cleanly into one row.

More than four lines on one plot is spaghetti. Either draw the one series the claim is about in colour with the rest in grey, or draw small multiples on a shared scale.

Done when the form follows from the claim's comparison, and you can say why the nearest alternative is worse here.

## 3. Draw it from the data

Write a script that reads the saved result and draws the figure. Type no data values into the script: the takeaway in the title is words, and any number in it is checked against the data in step 4.

- **A file for a write-up or a slide**: copy [assets/chart.py](assets/chart.py) next to the analysis, edit its `CHART` block, and run it. It draws a highlighted line chart with end labels, an annotated event and an optional interval band, in light and dark. For another form, keep its `style()`, `label_ends()` and saving code and replace the drawing. Plotly is fine when the reader needs hover; keep the same rules.

  ```bash
  uv run chart.py --data data/<result>.csv --out figures/<name>
  ```

- **A figure inside an HTML page**: have the script compute coordinates from the data and emit an inline `<svg>` or HTML rows. Use `currentColor` and the page's CSS variables so it follows light and dark, keep text at 12 px or more at phone width, and add no external asset. A Matplotlib SVG carries its own fonts, colours and metadata, so draw page figures directly.

Rules for every chart:

- **The title states the takeaway** as a sentence: "App conversion rose after the redesign while web stayed flat", where a label would say "Conversion by platform". The subtitle carries what a number needs: the definition, unit, period, population and source ([reporting.md](../../references/reporting.md)).
- **Label marks directly.** Name each line at its end and each bar at its tip. A legend makes the reader match colours across the plot.
- **Colour carries meaning.** One accent for the series the claim is about, grey for context. Use a palette that survives colour blindness (the template's is Okabe-Ito), and encode any distinction a second way: position, a label, or line style.
- **Axes are honest.** Bars start at zero. A line may use a narrower axis when every tick is labelled. One y axis per chart. A log scale says "log scale" on the axis.
- **Uncertainty is drawn** wherever the number is an estimate: an interval band or error bars with the level stated, and the sample size in the subtitle. Draw raw points when there are fewer than about 30.
- **Annotate the event** that explains the move, on the chart, at its date.
- **Mark an incomplete period** by leaving it off or drawing it dashed, and say which.
- **Remove what carries nothing**: borders, a background, heavy gridlines, tick marks, a second decimal the data cannot support.

Done when the script runs from a clean checkout of the analysis folder and writes the figure with no manual step.

## 4. Check the picture against the claim

Open the rendered figure and look at it. A chart nobody looked at is a draft.

- Cover the title. Say what the picture shows. If that differs from the title, change the chart or change the claim.
- Recompute any number in the title or an annotation from the data and confirm it matches at the precision shown.
- Walk [references/misleading.md](references/misleading.md). Each pattern there has a test and a fix. Report any that remain, using the severity levels in [reporting.md](../../references/reporting.md).
- View it at the size it will be read: a slide from the back of a room, a phone for a page. Check light and dark where both will be used.
- Check it in greyscale or with a colour-blindness simulator when colour separates more than two series.

Done when the title survives the cover test, every pattern in the checklist is cleared or reported, and both themes have been looked at.

## 5. Hand it over

Give the figure, the script's path, the data file and query behind it, and one line on what the chart does not show (the segments left out, the period before the axis starts). With no data to hand, deliver the script and the claim it would test, and say nothing was drawn.

A figure that goes into a write-up is checked with the rest of it by `check-analysis`.
