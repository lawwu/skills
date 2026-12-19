# The dashboard spec

`spec.json` tells `build_dashboard.py` what to show. It names fields of the data file. It holds no metric values: the only numbers a person types are a target (with its source) and the period lengths.

Paths are relative to the spec file.

## Worked example

```json
{
  "title": "Checkout health",
  "purpose": "Each Monday the checkout team reads this to decide whether last week's releases stay on.",
  "owner": "Checkout analytics",
  "refresh": "daily at 06:00 UTC",
  "dataset": {
    "file": "data/checkout_daily.csv",
    "query": "queries/checkout_daily.sql",
    "date": "date",
    "grain": "day",
    "dimensions": ["region", "platform"],
    "as_of": "2026-12-18T06:00:00Z",
    "complete_through": "2026-12-17",
    "timezone": "UTC"
  },
  "filters": [{"field": "region", "label": "Region"}, {"field": "platform", "label": "Platform"}],
  "windows": [7, 28, 90],
  "default_window": 28,
  "headline": "conversion",
  "drivers": ["sessions", "orders", "revenue"],
  "charts": [
    {"title": "Checkout conversion by platform", "type": "line", "measure": "conversion", "split": "platform",
     "annotations": [{"date": "2026-11-24", "label": "App checkout redesign"}]},
    {"title": "Net revenue by region", "type": "bars", "measure": "revenue", "by": "region"}
  ],
  "table": {"by": "region", "measures": ["revenue", "sessions", "orders", "conversion"]},
  "measures": {
    "conversion": {"label": "Checkout conversion", "agg": "ratio", "num": "orders", "den": "sessions",
      "format": ".2%", "good": "up",
      "definition": "Share of checkout sessions that end in a paid order.",
      "target": {"value": 0.04, "source": "2026 plan, checkout planning standard"}},
    "sessions": {"label": "Checkout sessions", "agg": "sum", "field": "sessions", "format": ",d",
      "definition": "Visits to the checkout, counted once per session id."},
    "orders": {"label": "Paid orders", "agg": "sum", "field": "orders", "format": ",d", "good": "up",
      "definition": "Orders with a captured payment, before refunds."},
    "revenue": {"label": "Net revenue", "agg": "sum", "field": "revenue", "format": ",.0f", "prefix": "$",
      "good": "up", "definition": "Order value after discounts and before refunds, in US dollars."}
  }
}
```

## Keys

| Key | Required | Meaning |
|---|---|---|
| `title` | yes | The dashboard's name: the subject, in two or three words. |
| `purpose` | yes | The sentence from step 1: who reads it, how often, to decide what. |
| `owner`, `refresh` | yes | Who to ask when a number looks wrong, and when the data is rebuilt. |
| `dataset.file` | yes | The query result, `.csv` or `.json` (a list of row objects). |
| `dataset.query` or `dataset.origin` | one of | The saved query that produced the file (it has to exist), or one sentence on where a supplied file came from. |
| `dataset.date` | yes | The period column, ISO dates. For weeks or months, the first day of each. |
| `dataset.grain` | yes | The word for one period: `day`, `week`, `month`. Used in labels and in the gap check for days. |
| `dataset.dimensions` | when filtered | Every non-additive column that makes a row unique besides the date. Rows have to be unique per date and these. |
| `dataset.as_of` | yes | When the data was read from the warehouse, ISO 8601. |
| `dataset.complete_through` | yes | The last period that will not change. Later rows are dropped and the footer says so. |
| `dataset.timezone` | yes | The time zone the periods are cut in. |
| `filters` | no | Up to four `{field, label}`; each field is a dimension. |
| `windows`, `default_window` | no | Period lengths in units of the grain, and the one shown first. Left out, the page shows all the data and no comparison. |
| `headline` | yes | The id of one measure. |
| `drivers` | no | Up to six measure ids. |
| `charts` | no | Up to four. The first sits beside the headline. |
| `table` | no | `{by, measures}`: the detail table, closed until opened. |
| `measures` | yes | Each metric, defined once and referred to by id everywhere else. |

## Measures

| Key | Meaning |
|---|---|
| `label` | The name on the tile, as the team says it. |
| `definition` | What is counted, with its filters, in a sentence or two. The build adds the formula. |
| `agg` | `sum` with `field`, or `ratio` with `num` and `den`. A ratio is the sum of `num` over the sum of `den` within the period and filters. |
| `format` | `,d`, `,.0f`, `.2f`, `.1%`: an optional thousands comma, a precision, then `f`, `d` or `%`. Use the precision the data supports. |
| `prefix`, `suffix` | A unit around the number: `"$"`, `" ms"`. |
| `good` | `up` or `down`. Leave it out when neither direction is better; the change then stays uncoloured. |
| `target` | `{value, source}`. Drawn as a dashed line on the measure's line charts and stated in the footer with who set it. |

## Charts

| `type` | Needs | Draws |
|---|---|---|
| `line` | `measure`, optional `split` (a dimension), optional `annotations` (`{date, label}`) | The measure per period. Up to four values of `split` share one plot with labels at the line ends; more become small multiples on one scale. A total starts at zero; a rate uses a narrower labelled axis. |
| `bars` | `measure`, `by` (a dimension) | Horizontal bars from zero, largest first, value at the tip. The first twelve are drawn; the rest are in the table. |

A chart title names the measure and the breakdown. It cannot state a finding, because the data under it changes with every refresh and filter.

## What the page computes

- **Value**: the measure over the latest window, under the filters.
- **Change**: against the window of equal length just before. A rate (a ratio with a `%` format) changes in percentage points; everything else in percent of the earlier value.
- **Usual swing**: the median absolute change between up to twelve earlier pairs of windows under the same filters. Shown once three earlier changes exist. A change gets its good or bad colour only when it is larger than this.
- **Raw counts**: a ratio shows its numerator and denominator, and "small sample" when the numerator is under 30.

The view (filters and period) is kept after `#` in the page's address, so a filtered view can be shared and reloaded.
