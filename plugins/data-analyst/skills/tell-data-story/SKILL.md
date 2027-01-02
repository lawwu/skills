---
name: tell-data-story
description: Turn analysis findings into a write-up a decision-maker acts on. Leads with the answer and its number, gives one finding per section with the one chart that proves it, quantifies impact as a low, base and high range with the assumptions written down, says what is uncertain and what would change the conclusion, and ends on a recommendation with a next step. Numbers are filled from the analysis files and never typed. Use when someone asks to write up or summarise an analysis, wants a one-page executive summary, needs to present results to leadership or stakeholders, asks what a finding is worth in money or time, or needs a statistical result or a method explained in plain language.
argument-hint: "<the findings, and who will read them>"
---

<!-- Draws on:
     nimrodfisher/data-analytics-skills (MIT, © 2026 Nimrod Fisher), data-storytelling, executive-summary,
       impact-quantification and explain-methodology, https://github.com/nimrodfisher/data-analytics-skills
     plannotator/effective-html (MIT, © 2026 plannotator), one-pager and big-pics-little-words,
       https://github.com/plannotator/effective-html
     Leonxlnx/taste-skill (MIT, © 2026 Leonxlnx), taste-copywriting and data-picture,
       https://github.com/Leonxlnx/taste-skill
     The bind-and-check idea is from agentic-ml's build-review-page in this repository. -->

# Tell a data story

A **story** here is an argument for a decision: the answer, the evidence, what it is worth, how sure we are, and what to do. It is finished analysis, rearranged for a reader who has two minutes and was not there for the work.

The findings come from elsewhere (`explore-data`, `explain-metric-movement`, `analyze-ab-test`). This skill adds no new numbers except the impact range. With findings that are still drafts, such as queries that never ran, say so and write the outline only.

## 1. Name the decision and the reader

Write two lines before any prose:

- **The decision**: what the reader will do differently depending on the answer. "Keep or roll back the redesign", "fund a second warehouse".
- **The reader**: their role, what they already believe, and the first question they will ask.

If there is no decision, ask the person who requested the write-up what happens next with it. A write-up with no decision becomes a tour of the data.

Choose the length from the reader: a **one-page summary** for someone deciding (the answer, up to three findings, the range, the recommendation), or a **longer write-up** for someone who will check the work (the same page first, then the detail). The longer form always opens with the one-page form.

Done when the decision is one sentence and the answer to it is one sentence with a number in it.

## 2. Sort the findings

List every finding as a fact with its number. For each, write the **so what**: what it means for the decision. Then:

- Keep the findings that change the decision or its size. Three is usually the limit for one page.
- Move the rest to an appendix or drop them. Work that was hard to do is not a reason to show it.
- Order by what the reader needs first, which is rarely the order the work was done in.
- Mark each finding's strength: measured in a controlled comparison, observed in a before and after, or inferred. A strong claim on weak evidence is a `high` finding against your own write-up.
- Where two findings pull in different directions, show both and say what would settle it.

Done when each kept finding has a number, a so-what and a strength, and removing any one would change the decision or its size.

## 3. Put a range on the impact

The reader will ask "how much?". Answer with a low, base and high, built from named inputs:

1. Write the chain from finding to outcome as a product: who is affected, how much each changes, what a unit is worth, for how long.
2. Give each input a low, base and high, mark it `measured` or `assumed`, and name its source. A measured lift uses its interval's ends, never only its point estimate.
3. Compute the range and the sensitivity:

   ```bash
   uv run "${CLAUDE_SKILL_DIR}/scripts/impact_range.py" impact.json --json impact-range.json
   ```

Traps that inflate an impact number:

- Applying a lift to everyone when only one segment was tested or is eligible.
- Assuming the effect lasts. Novelty fades; say what was assumed about persistence, and make it an input.
- Adding the impacts of overlapping initiatives as if they were independent.
- Counting gross gain and leaving out what it displaces (cannibalised sales, cost to serve).
- Annualising a result from a seasonal peak.

Report all three numbers together, name the input the range is most sensitive to, and list every assumed input. When the range crosses zero, say the data does not show the direction. When a single number is demanded, give the base case with the range in the same sentence.

Done when every input has a basis and a source, and the range is in a JSON file.

## 4. Draft with slots for numbers

Write the draft with a slot wherever a number goes, bound to the file that holds it: `{{metrics.conversion.after|.1%}}`. Gather the findings' numbers into one or more JSON files in the analysis folder (a skill's `--json` output is one already). A number that exists in no file does not go in the story: produce it, or cut the sentence.

- **For a page**: copy [assets/story.html](assets/story.html) and fill its blocks in order. Figures are inline, each drawn by code that regenerates it from the data.
- **For Markdown**: the same order as headings, as `findings.md` in the analysis folder ([reporting.md](../../references/reporting.md)).

The order, in either form:

1. **The answer** as the title, with its number. Then three bullets: the finding against its comparison, the range, the recommendation with its main caveat. A reader who stops here leaves correct.
2. **One section per finding.** The heading states the finding. The one chart that proves it comes next, then the so-what, then anything the chart cannot show. A second chart means a second finding.
3. **What it is worth**: the range, the most sensitive input, the table of inputs with assumed ones marked.
4. **What is uncertain**: what was not measured, and "this conclusion changes if ...", naming a result someone could observe.
5. **The recommendation**: one action. The next step is shaped for an owner: a role, a concrete act, a date, and how we will know it worked. Name a role the evidence points to and leave the person to the reader.
6. **Method and checks**, last: the method in a few plain sentences, what passed, what was not checked, definitions and query paths.

Writing rules:

- Every number carries what [reporting.md](../../references/reporting.md) requires, stated once near its first use.
- State a comparison with both numbers and the difference: "5.3%, up from 4.7%" tells more than "up 13%".
- Uncertainty stays attached to its number in the same sentence. Keep the interval, the sample size, "after" where the evidence does not support "because", and the range that crosses zero, even when the story would read cleaner without them. If the person asking wants it rounded off, give them the plain sentence with the caveat in it and say why it stays.
- Translate statistics into what the reader can act on, and keep the caveat in the translation. [references/plain-language.md](references/plain-language.md) has the phrasings; read it when the story carries a p-value, an interval, a model coefficient or a forecast.
- Plain words, short sentences, no build-up. Cut any sentence that would be true of a different analysis.

Fill the slots:

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/fill_story.py" draft.md --numbers metrics.json impact-range.json --out findings.md --strict
```

`--strict` fails on a typed number. Bind it, or declare one a person chose as `{{=95%|interval level}}`.

Done when the fill exits 0 under `--strict` and the title alone answers the decision.

## 5. Check, then share

- Read the title and the three bullets only. They have to be true and sufficient by themselves.
- Run the fill with `--check` after any edit to the filled file; it fails when a number no longer matches its source.
- Hand the write-up to `check-analysis` before it goes to anyone. Fix what it finds in the analysis, then fill again.

When a review surface is bound ([systems.md](../../references/systems.md)), publishing there is a `needs-approval` action: say where it would go and who could read it, and wait. Unbound, give the file's path. When the story leads to a settled decision and a knowledge base is bound, offer to record the decision there.
