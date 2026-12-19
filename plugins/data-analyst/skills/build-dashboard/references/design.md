# Dashboard design

Read this before editing the template beyond its colour tokens, or when a built page looks wrong. The template already follows these rules; the point of this file is to keep an edit from undoing them.

## What the page is for

The reader arrives with one question, looks for about ten seconds, and leaves or digs in. So the page reads top to bottom in the order of that visit: the purpose sentence, the headline with its trend, the drivers, the breakdowns, the detail table, the definitions. Nothing on the page is there to fill space.

## Type

- One sans-serif system stack for everything, and a monospace stack for field names. No web fonts: the page loads nothing.
- Numbers use tabular figures so digits line up down a column and do not shift when a filter changes them.
- Four sizes carry the hierarchy: the headline value, a driver value, body text, and small muted text for period, as-of and definitions. Adding a fifth size is usually a sign that two things are competing for the same rank.
- Labels are sentence case, as the team says the metric aloud: "Net revenue", not "NET REVENUE" or "Net Revenue KPI".
- Chart text is drawn in real pixels at 12 px or more. The line charts are redrawn at the container's width, so text keeps its size on a phone.

## Spacing and structure

- A tile is type sitting on a hairline rule. The headline's rule is heavier. That one difference is the hierarchy; boxes, shadows and backgrounds around every tile flatten it again.
- Space separates groups: tight within a tile, wider between tiles, widest between sections. Keep the three steps distinct.
- The grid reflows by itself. Tiles and charts take the columns that fit, and a single column on a phone. Avoid fixed widths.
- The filter bar stays in reach while scrolling and states the current view in words, so a screenshot of the page says what it shows.

## Colour

- Ink, a muted ink, a rule colour and a background do nearly all the work. Colour is reserved for meaning.
- Series colours are assigned in a fixed order and each series is named at the end of its line, so colour is never the only way to tell two lines apart. The first two series are blue and orange, which stay apart for colour-blind readers.
- Good and bad colours appear only on a change that is larger than the usual swing, for a measure whose spec says which direction is good. Each also carries an arrow and a sign, so the meaning survives greyscale.
- Light and dark values are defined together in `:root`. When changing a token, change both and check the contrast of muted text on the background in each.

## Charts on a dashboard

- A total is drawn from zero. A rate may use a narrower axis, with every tick labelled.
- One measure per chart, one axis per chart. Two measures on two axes is two charts.
- A line is labelled at its end with its name and latest value. There is no legend.
- More than four lines become small multiples on a shared scale, so panels can be compared by eye.
- Ranked bars are horizontal, largest first, with the value at the tip.
- An event that explains a move is drawn on the chart as a dashed rule with a short label, from the spec's `annotations`.
- Every line chart has a "Show the numbers" table under it, which is also what a screen reader gets.

## What makes a dashboard look generated

Each of these says "nobody decided anything here". The template has none of them; keep it that way.

| Pattern | Do this |
|---|---|
| A grid of equal cards, each with a shadow, a rounded corner and an icon | Type on a rule, with one headline larger than the rest |
| A gradient header, or a coloured banner behind the title | The title in ink on the page background |
| Emoji or pictograms on tiles | The label alone |
| A different bright colour for every series and every tile | One accent order for series, ink for values |
| Green and red on every change | Colour only on a change beyond the usual swing |
| Donuts, gauges, 3D, a pie with many slices | Ranked bars, or the number itself |
| A sparkline on every tile for decoration | One real chart beside the headline |
| Count-up animations, entrance transitions, hover lifts | A page at rest |
| A title like "Analytics Dashboard" or "Insights Overview" | The subject: "Checkout health" |
| An "Insights" box with sentences that would be true of any data | Nothing. A finding belongs in a write-up, with its evidence |
| Twelve metrics because twelve were available | The headline, its drivers, and a table for the rest |
| A number with no period, no definition and no as-of time | Each tile carries all three |

## Copy

- The purpose sentence is the only prose above the fold. It names the reader and the decision.
- Controls say what they do in two or three words: "Last 28 days", "Reset".
- An empty state says why it is empty: "No rows match these filters."
- A definition is written for someone new to the team, and says what is excluded.

## When changing the template

- Keep every `{{slot}}` and the embedded data block; the build stops if one is missing.
- Keep the script's arithmetic as it is. It mirrors the build script, and on load the page compares the two and shows a warning in place of the dashboard when they disagree.
- Add no `<link>`, `<img>`, web font, or script loaded from a file or another host. The build refuses a page that loads anything.
- After any change, rebuild the sample, run `--check`, and look at it in light and dark and at phone width.
