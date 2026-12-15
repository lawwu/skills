---
name: ml-adr
description: Draft, review or revisit a short architecture decision record (ADR) for a consequential machine learning choice. Use when documenting why a team chose a label, feature cutoff, evaluation split, baseline, deployment policy or agent evaluation protocol.
---

<!-- Inspired by Matt Pocock's ADR format in the domain-modeling skill.
https://github.com/mattpocock/skills/blob/main/skills/engineering/domain-modeling/ADR-FORMAT.md -->

# ML decision records

Preserve the reasoning a future engineer or agent needs to avoid undoing a deliberate choice. Follow the project's ADR format and add the evidence that makes the ML decision understandable and testable.

## Decide whether an ADR helps

Check the relevant glossary, existing decisions, implementation and study evidence. Apply [Matt Pocock's three criteria](https://github.com/mattpocock/skills/blob/main/skills/engineering/domain-modeling/ADR-FORMAT.md).

- **Costly to reverse.** Changing the choice would invalidate comparisons, require relabeling or alter serving behavior.
- **Surprising without context.** A future maintainer could plausibly undo it while trying to improve the system.
- **A real trade-off.** The team weighed credible alternatives and accepted a downside.

Separate results from commitments. A run that lost to a simple baseline belongs in the study. A decision about the baseline all future candidates must beat may deserve an ADR. If the choice is open, name the missing decision and label any requested draft as a proposal. A favorable metric, comment or passing test alone cannot establish approval.

## Draft the record

Use a short title and one to three sentences for the scope, choice, reason and cost. Include only evidence that would change a future implementation. See the [worked example with a cutoff test](references/0001-use-recorded-deliveries.md) when a concrete case would help.

- **Labels and features** — identify the prediction unit, cutoff and information actually available at that instant. Distinguish event time from availability time.
- **Evaluation** — identify the comparator, population, split, horizon, metric and uncertainty that mattered. Check that comparisons used compatible data and evaluation conditions.
- **AI agents** — distinguish finding a source from using a supplied source. Record the held-out tasks, tools, context and success criteria relevant to the choice.
- **Deployment** — explain the operating constraint, cost of errors and fallback or rollback condition that determined the decision.

Link the smallest durable evidence available, such as a versioned contract, exact run or regression test. Give a counterexample with expected behavior when the rule can be tested. Identify an observable reason to revisit the choice. Mark any suggested trigger as a proposal if the team has yet to agree on it. Leave unsupported thresholds, owners and results out.

~~~markdown
# [State the choice]

For [scope], we chose [policy] because [evidence or constraint].
We accept [cost] because [the alternative's failure mode].

**Evidence** — [Link to the versioned source or comparison]

**Check** — [A case that distinguishes the options and its expected result]

**Revisit if** [observable change in data, operations or evidence].
~~~

## Store and revisit

For a draft, return the text. When asked to record a settled choice, follow the owning repository's naming and supersession rules. With the numbered convention, increment the highest number in `docs/adr/` and use `NNNN-slug.md`. Preserve a link to the prior revision when historical studies depend on it.

When reviewing a change, cite the applicable rule and check its counterexample. If new evidence meets the reopening condition, surface it for review. Distinguish the current decision from a proposed replacement.

Keep one canonical record. Link to it from the knowledge base. Where appropriate, attach the accepted decision to the affected table or column using `odcl.describes` as illustrated in the `data-lessons` skill. Publishing, indexing and approving a study are separate actions.
