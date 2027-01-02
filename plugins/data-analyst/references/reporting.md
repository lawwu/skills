# Reporting a Number

The rules every skill in this plugin follows when it hands a number to a person.

## Writing to the person who asked

The reply is for someone who asked a question and will act on the answer. It is read once, often on the way to a meeting.

- Open with the answer and the number, in their words. The method comes after, and only as much of it as they need to trust the answer.
- Write the reply in plain language. Steps, trap names, severity labels and script names are how you worked. Say "this makes the number wrong" where your notes say `blocker`, and describe a check by what it showed.
- Give a command or a path only when the reader can run or open it as written. Save queries and checks where they can reach them, and name that place exactly.
- Keep it as short as the decision allows. A check that passed gets a line; a check that changed the answer gets a paragraph. Length that restates the question or lists every step hides the finding.
- Count what you promise: "two things to confirm" is followed by two.

## What a number carries

A number without these is a guess about what the reader will assume:

- **Definition**: what is counted or summed, and the formula for a ratio, with numerator and denominator named.
- **Population**: who or what is included, and every filter that removes rows.
- **Period**: start and end dates, the time zone, and whether the last period is complete.
- **Grain**: what one row of the source is, and what was counted distinct.
- **Source**: the table or file, and the query or command that produced the number, saved where the reader can re-run it.

State the definition once, near the first number that uses it.

## Uncertainty

- A number from a sample, an experiment or a forecast carries an interval. Give the interval and its level (95% unless the team's standard says otherwise).
- A comparison says whether the difference is larger than the usual period-to-period variation, with the variation shown.
- A count under about 30, or a rate with fewer than about 30 events in its numerator, is reported with its raw counts so the reader sees how little data sits behind it.
- Round to the precision the data supports. `12.4%` from 89 of 718 is honest; `12.3955%` is not.

## What was checked

Close every analysis with two short lists: the checks that passed (row counts reconcile to a known total, no fan-out on joins, the last period is complete), and what was **not** checked. An unchecked assumption stated plainly is worth more than a confident number.

A query that was written and never run is a **draft**. Mark every number that depends on it as unverified.

## Severity

Findings about data, a query or an analysis use four levels. The labels sort your findings and go in a review written for another analyst; a reply to a stakeholder states the consequence in words.

| Level | Meaning |
|---|---|
| `blocker` | The headline number or the conclusion is wrong, or cannot be supported |
| `high` | A number is materially off, or the conclusion holds only under an unstated assumption |
| `medium` | A number is slightly off, or a reader could be misled |
| `low` | Clarity, style or performance, with no effect on the answer |

## The analysis folder

Work larger than a single lookup gets a folder the reader can re-run: `analyses/<YYYY-MM-DD>-<slug>/`, or the place the repository already uses.

| Path | Holds |
|---|---|
| `queries/` | One `.sql` file per result, named for what it returns |
| `data/` | Extracts and derived tables. Keep raw extracts out of git when they hold personal data |
| `findings.md` | The answer, the numbers with what they carry, the checks, and what was not checked |
| `review/` | Pages published for review and `responses.jsonl` |

A lookup answered in the conversation needs no folder. It still shows the query.
