# Performance

Contents: [The loop](#the-loop) · [Comparing two versions](#comparing-two-versions) · [What to
measure with](#what-to-measure-with) · [Web pages](#web-pages) · [Prompts](#prompts) · [Explain
the number](#explain-the-number) · [False wins](#false-wins) · [Keeping it fast](#keeping-it-fast)

Reading code and guessing at what's slow mostly finds things that don't matter. Lighthouse's
design is the model here, for any kind of repo: **gather** evidence from a real run, **audit**
it against specific checks, and **report** ranked opportunities with an estimated saving each.

## The loop

1. **Goal and workload.** Settle what is slow, for whom, and how fast is enough: "the search
   page with 10,000 notes, under 200 ms". Look first for benchmarks, performance docs and
   production numbers already in the repo. If nothing says what matters, propose one workload
   that resembles real use and confirm it, or go ahead and say so if the user told you to.
2. **Baseline.** Measure the unchanged code on that workload. Record the commit, machine,
   runtime version, data size, command, number of runs, median and spread. If you wrote the
   benchmark, check that it can see the problem: slow the suspect code on purpose, and the
   result has to move.
3. **Profile.** Find where the time goes. Start with the program's own timings if it has any,
   and time a trivial command such as `--version`, which exposes slow startup. Then separate
   waiting (network, database, disk, locks) from computing with `/usr/bin/time -l <command>`
   (`-v` on Linux): CPU time far below real time means waiting, and a CPU profile won't show it.
   CPU time far above real time with little gain means threads are competing: try 1, 2 and all.
4. **Rank.** Make a table of up to 10 opportunities and stop for the user to choose:

   | # | Opportunity | Evidence | Expected saving | Trade-offs | Effort |
   |---|---|---|---|---|---|

   The saving can't exceed the share the profile shows: making something that takes 8% of the
   time infinitely fast saves 8%. Before proposing an item, check open pull requests, issues
   and recent commits on the default branch (`gh pr list -R <owner>/<repo>`), in case it is in
   progress or already fixed. Then search the docs, comments and `git log` for why the slow code
   is that way. Some slowness is deliberate, such as a repeated run that checks reproducibility,
   and a documented choice wins. List fewer than 10 if fewer are real.
5. **Fix one at a time.** For each item, try the kinds of fix in this order and stop when the
   goal is met:

   1. Don't do the work: nothing uses the result.
   2. Do it less often, or on less data.
   3. Do it later, only when it's needed.
   4. Do it once and reuse the result. If it can go stale, see "A cache instead of a fix" in
      [False wins](#false-wins).
   5. Do it in the background, when nobody is waiting.
   6. Do it in parallel.
   7. Make the work itself cheaper.

   One commit each, the same measurement after each. Keep a change only if the tests pass and
   the gain is real: clearly larger than the spread between runs, or faster in nearly every
   before/after pair. Revert the rest.

   Log every attempt, kept or not, in a file outside the repo: the idea, the change, before, after,
   test result, verdict. Write each row before starting the next attempt, while the numbers are
   at hand. Put the failures in the report: "tried, no gain" saves the next person the time.
6. **Profile again.** The next cost was hidden behind the first. Keep going until the goal is
   met or what is left isn't worth its trade-offs. Slow imports are easy to miss: check
   `python -X importtime` once the main work is fast.
7. **Report.** First answer the questions in [Explain the number](#explain-the-number) and check
   [False wins](#false-wins). Then give before and after medians with the spread, the command to
   reproduce them, what it costs in memory, complexity or freshness, and what was tried and
   dropped.

If the user already said to go ahead and fix things, choose the top items yourself at step 4
and say which. Stop when the goal is met.

## Comparing two versions

`<skill-dir>` is the folder that holds SKILL.md.

```bash
git worktree add --detach <scratch>/before <base commit>
uv run <skill-dir>/scripts/compare_runs.py <scratch>/before . --runs 7 -- <command>
```

It alternates the two versions, and prints medians, ranges, CPU time, how many pairs improved
and the machine's load. On a busy machine, trust CPU time over elapsed time. Set up each
checkout's own environment first, and confirm that each runs its own code: for Python, print the
module's `__file__`. If `PYTHONDONTWRITEBYTECODE` is set in your shell, unset it for the
timings: Python then compiles every module on each run, which makes startup look slow.

It stops after `--seconds` (60 by default) even if runs are left. For a slow command, set it to
at least 2 × runs × the time one run takes, plus the warm-up of each side.

Run timings alone. Start nothing else until they end, and run long ones as a single background
job, so a tool's time limit doesn't leave one running under the next. If the machine is busy,
say so, add runs, and trust the pairs more than the medians.

## What to measure with

| Target | Baseline | Find the cause |
|---|---|---|
| Web page | Lighthouse, median of 5 | Lighthouse report, trace in Chrome DevTools |
| HTTP API or server | The repo's benchmark, or a load tool against a local copy | Server-side timing, then a CPU profile |
| Command or script | `compare_runs.py`, or `hyperfine` if it's installed | `python -X importtime` for startup; a profiler |
| Python function | `pytest-benchmark` | `cProfile`, py-spy, or `python -m profiling.sampling` (3.15+) |
| Python memory | Peak memory on the workload | memray, `tracemalloc` |
| Node | The repo's benchmark, `node --test` timings | `node --cpu-prof`, `--heap-prof` |
| Database query | Time and rows at a realistic size | `EXPLAIN (ANALYZE, BUFFERS)`, `EXPLAIN QUERY PLAN` |
| BigQuery | Bytes processed, slot time | Dry run, the query plan's slowest stage |
| Test suite | Total time, `pytest --durations=20` | Slow fixtures, sleeps, network; then `pytest-xdist` |
| CI | Job times from `gh run view <id> --json jobs` | Longest job, setup steps, cache misses |
| Docker build | Time after a one-line code change | Layer order, build context size, image layers |
| Model inference | Latency at the median and 95th percentile, throughput | Batch size, data loading, moves between devices |

Use what the repo already has before adding a tool, and run one-off tools without adding them
as dependencies (`uvx py-spy`, `npx`). Some profilers need root on macOS: give the user the
command to run instead of using `sudo`.

Never load-test or profile production, or run a query that costs money, without approval. Use a
local copy, with data of a realistic size and no private data committed.

Causes that come up often in code, to check against the profile:

- A search through a list inside a loop (`x in list`, `list.index(x)`). Use a set or dict.
- One database query or request per row. Fetch them together.
- An array or data frame that grows inside a loop, which copies it each time. Collect the
  pieces in a list and build it once.
- A blocking call in async code (`requests`, `time.sleep`, heavy computing), which holds up
  every other request.
- Slow imports at startup that most runs don't need.

## Web pages

Measure a production build served locally, not a dev server. [Lighthouse
CI](https://github.com/GoogleChrome/lighthouse-ci) does repeated runs and picks a
representative one:

```bash
npx -y -p @lhci/cli lhci collect --url=http://localhost:3000/ --numberOfRuns=5
npx -y -p @lhci/cli lhci upload --target=filesystem --outputDir=./lhci-report
```

`manifest.json` in the output folder marks the run to read with `isRepresentativeRun`. For a
single look: `npx -y lighthouse <url> --output=json --output=html --output-path=./lh
--chrome-flags="--headless" --no-enable-error-reporting`. Keep the reports and `.lighthouseci/`
out of git.

- Run one at a time: parallel runs on one machine compete and skew the scores.
- Test the pages people land on, and both mobile (the default) and `--preset=desktop`.
- Work from the metrics, not the score: Largest Contentful Paint, Total Blocking Time and
  Cumulative Layout Shift. Then the audits with the largest estimated savings.
- Usual causes, roughly in order: large or late images, unused or render-blocking JavaScript
  and CSS, web fonts, missing compression or cache headers, a slow first response, elements
  that move the layout.
- Lighthouse loads a page in a lab. Slowness after loading (typing, filtering, scrolling) needs
  a DevTools trace of that interaction. Real-user data outranks both.
- It also reports accessibility, best practices and SEO. Mention serious failures; fixing them
  is a separate change.

## Prompts

For handing a piece to a subagent, or for the user to reuse. Fill in the brackets.

**Find opportunities (no code yet)**

> Profile [app or command] in [repo] on this workload: [command, data size]. Don't change any
> code. Give me a numbered table of up to 10 optimizations, largest expected speedup first,
> with the evidence from the profile, the expected speedup, and the trade-offs. Leave out
> anything already covered by an open pull request, an issue or a recent commit. Say what the
> profile can't see.

**Fix the chosen ones**

> Fix [2, 3 and 7]. For each: its own commit, tests passing, and the same benchmark before and
> after, [10] runs each, alternating. Drop any whose gain isn't clearly beyond the noise, and
> tell me which you dropped.

**Challenge a result**

> Here is a claimed speedup: [diff, numbers, command]. Try to prove it wrong. Rerun it, check
> that the output is identical, that the benchmark runs the changed code, that caches and data
> size are the same on both sides, and whether something else got slower.

**Find a regression**

> [Workload] took [X] at [good commit] and takes [Y] now. Confirm the difference on this
> machine first. Then use `git bisect run` with a script that takes the median of [5] runs, and
> explain the commit it finds.

**Why is it slow under load?**

> For [service] under [load], check each resource (CPU, memory, disk, network, connection pool,
> locks) for how busy it is, whether work is queuing, and errors. Name the first one to run
> out, with the numbers.

Give the "challenge" prompt to a fresh subagent with only the diff, the numbers and the
command. An agent that made the change tends to agree with itself.

## Explain the number

Before reporting a number, answer these from a run, not from reading the code:

- **What limits it now?** Name what stops it from being twice as fast: one core, the disk, a
  query, a lock. If you can't, call the result inconclusive.
- **Was each side set up as in production?** Release build, real settings, the same versions and
  data. Otherwise it compares settings, not code.
- **Did the work happen?** Have the benchmark print how much it did (rows, requests, files) and
  how many errors it hit. See "Less work" below.

## False wins

AI-written performance analysis often sounds right and isn't. Check for these before reporting:

- **Noise.** Run before and after alternately, at least 5 times each. If the ranges overlap and
  the pairs disagree about which is faster, there is no result yet.
- **Warm against cold.** Caches, JIT, connection pools and the first import favor whichever
  runs second.
- **Less work.** It is faster because it returns fewer rows, skips validation or swallows an
  error. Compare the outputs, ignoring timestamps and timings. If the output varies on
  its own, compare the old version with itself first to see how much.
- **Small data.** A win at 100 rows can be a loss at 100,000. Test at two sizes.
- **Moved cost.** Lower latency with more memory, slower writes, stale results or a slower
  start. Measure the side that pays.
- **A faster part, the same whole.** Report the end-to-end time, not only the function's.
- **A cache instead of a fix.** It needs an invalidation rule and a size limit. Try doing less
  work first.

## Keeping it fast

Offer this after a real improvement, not before:

- Commit the benchmark with a note on how to run it and the numbers from this change.
- **Web:** `lhci autorun` in CI, with a `lighthouserc.json` like the one below. Start at `warn`,
  and set limits a little above today's median.

  ```json
  {"ci": {"collect": {"staticDistDir": "./dist", "numberOfRuns": 5},
          "assert": {"assertions": {
            "largest-contentful-paint": ["warn", {"maxNumericValue": 2500, "aggregationMethod": "median"}],
            "total-blocking-time": ["warn", {"maxNumericValue": 200, "aggregationMethod": "median"}],
            "cumulative-layout-shift": ["warn", {"maxNumericValue": 0.1, "aggregationMethod": "median"}]}},
          "upload": {"target": "filesystem", "outputDir": "./lhci-report"}}}
  ```

- **Everything else:** shared CI machines are too noisy for small timing limits. Prefer counts
  that don't vary (queries per request, bytes sent, bundle size, rows scanned), or compare both
  commits in the same job and fail only on large changes.
- Avoid `--target=temporary-public-storage` for Lighthouse reports of private pages: it uploads
  them to a public link.
