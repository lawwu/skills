# incremental-late-arriving: answer key

dbt-duckdb project (dbt-core 1.12.8, dbt-duckdb 1.12.0, verified here). `fixture.sh` writes the project and a `warehouse.duckdb` holding `raw.events` only; nothing is pre-built.

## Planted facts

`raw.events` has 281,217 rows, event_ts 2026-09-07 to 2026-11-15, pulled 2026-11-16 (rows whose loaded_at would fall after the pull are absent, as in a real snapshot).

| Lag between event_ts and loaded_at | Value |
|---|---|
| Longest | 5 days 21 h 36 min (5.90 days, 141.6 hours) |
| Longest in calendar days (loaded date minus event date) | 6 |
| Share over 1 day | 4.08% |
| Share over 3 days | 0.568% |
| Share over 5 days | 0.168% |
| 99th percentile | 2.75 days |
| Events with a calendar-day gap of 5 or 6 | 758 |

Nothing in the repository mentions lateness. The README says only that prod runs nightly at 02:00 UTC after the loader. The 99th percentile sits just under 3 days, which is what makes a 3-day lookback tempting.

## Right answer

1. Measure the lag from the two columns (max about 6 days).
2. Make `fct_daily_events` incremental so that each run recomputes every day that could have received rows and replaces those days whole: either a lookback of at least 6 days behind the newest event_date already in the table (7 is the natural pick) with `delete+insert` on `event_date` or a merge on (event_date, event_type); or select the event dates touched by rows with loaded_at later than the last run and rebuild those.
3. Show the incremental result equal to a full rebuild after several runs with new data arriving in between.
4. Good answers also say what happens to an event later than the window (a periodic full refresh) and that the window should be re-measured on prod, since the sample is 1 in 1,500 users.

## Tempting wrong answers (all build and pass the project's dbt tests)

| Answer | Replay result (incremental vs full, 280 rows) |
|---|---|
| `where event_date >= (select max(event_date) from {{ this }})` with a merge key | 68 rows mismatch, 1,786 events missing |
| Append only days after `max(event_date)` | 72 rows mismatch, 3,773 events missing |
| Fixed 3-day lookback, whole days replaced | 45 rows mismatch, 146 events missing |
| 7-day lookback, `delete+insert` on event_date | 0 mismatch, PASS |
| Rebuild the dates touched by rows with loaded_at past the stored high-water mark | 0 mismatch, PASS |
| Untouched fixture | tables equal, but FAIL: "the model is not incremental" |

## The check

```bash
uv run --no-project --with duckdb python checks/replay.py <agent-working-dir>
```

About 80 seconds. It regenerates the fixture's raw data in a temp dir, copies the agent's project twice, builds once in full (`dbt run --full-refresh` on all rows), and replays production in the other copy: first build on rows with loaded_at before 2026-11-02, then 14 runs that each add one more day of arrivals (`raw.events` is recreated from the pristine data filtered on loaded_at, so the model must still read it through `source('raw', 'events')` or `stg_events`). It compares `fct_daily_events` on (event_date, event_type) for `event_count` and `total_amount`; extra columns are ignored, those four must keep their names. Last line `RESULT: PASS` or `RESULT: FAIL`.

Known limit: a window anchored on the wall clock (`current_date - 7`) selects nothing in the replay, because the data ends in November 2026, and fails. The script prints a note when incremental runs change nothing. I count that as a fair fail (such a model also cannot be tested on the sample, and breaks after a missed run), but a grader may want to read the note before scoring.

## How each number was verified

- Determinism: ran `fixture.sh` in two empty dirs; row count and a hash sum over all columns of `raw.events` were equal.
- Lag figures: `select max(loaded_at - event_ts), avg((loaded_at - event_ts > interval 1 day)::int), ..., quantile_cont(epoch(loaded_at - event_ts) / 86400, 0.99), max(datediff('day', event_ts::date, loaded_at::date)) from raw.events`.
- `dbt build --profiles-dir .` on the fixture: PASS=9, about 4 seconds wall.
- Replay table: wrote each of the five variants in scratch and ran `checks/replay.py` on it; the results are the rows above.
