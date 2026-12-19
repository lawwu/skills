# Funnel query patterns

Generic SQL. Adjust interval arithmetic and parameter syntax to the dialect in the warehouse binding. Each pattern returns one row; add a segment column to every `select` and `group by` to split it.

## Strict order, fixed window, user as unit

Each step is the first occurrence after the previous step's time and before the window closes. The window is measured from entry.

```sql
with entry as (                      -- first step-1 event per user in the entry period
  select user_id, min(event_ts) as t1
  from events
  where event_name = 'view_cart'
    and event_ts >= :period_start
    and event_ts <  :period_end      -- :period_end <= last complete moment minus the window
  group by user_id
),
step2 as (
  select e.user_id, min(ev.event_ts) as t2
  from entry e
  join events ev
    on  ev.user_id = e.user_id
    and ev.event_name = 'start_checkout'
    and ev.event_ts >= e.t1
    and ev.event_ts <  e.t1 + interval '7' day
  group by e.user_id
),
step3 as (
  select s.user_id, min(ev.event_ts) as t3
  from step2 s
  join entry e on e.user_id = s.user_id
  join events ev
    on  ev.user_id = s.user_id
    and ev.event_name = 'purchase'
    and ev.event_ts >= s.t2          -- after step 2, which is what makes it strict
    and ev.event_ts <  e.t1 + interval '7' day
  group by s.user_id
)
select
  count(*)        as step1_users,
  count(s2.t2)    as step2_users,
  count(s3.t3)    as step3_users
from entry e
left join step2 s2 on s2.user_id = e.user_id
left join step3 s3 on s3.user_id = e.user_id;
```

What this guarantees: counts never rise from step to step; each user is counted once per step; no user is counted at step 3 without step 2.

What it chooses, and what to say about it:

- **First entry.** A user who abandons on Monday and completes from a new cart on Friday converts if Friday is inside Monday's window, and not otherwise. For "every attempt", make the unit the session or the cart and join on that id.
- **`>=` on the step time.** Two events with the same timestamp count as ordered. Where steps are logged in one request with equal timestamps this is right; where it lets a step match itself (the same event name used for two steps), switch to `>` or order by an event sequence number.
- **Window from entry.** The alternative, a window between consecutive steps, admits conversions that take arbitrarily long in total.

## Loose order

Did the user do each step at least once in the window, in any order? One pass:

```sql
select
  count(distinct case when event_name = 'view_cart'      then user_id end) as step1_users,
  count(distinct case when event_name = 'start_checkout' then user_id end) as step2_users,
  count(distinct case when event_name = 'purchase'       then user_id end) as step3_users
from events
where event_ts >= :period_start and event_ts < :period_end;
```

This is what many dashboard tiles compute. It is cheaper, it is not a funnel of the same users, and a later step can exceed an earlier one. Use it to detect instrumentation gaps and to reconcile with a dashboard, and report conversion from the strict version.

## Session as unit

Replace `user_id` with `session_id` in every join, and drop the window (the session bounds it). Check how sessions are cut: a 30-minute inactivity rule splits a checkout interrupted by a payment redirect into two sessions, and the second starts at step 3.

## Time to convert

Keep `t1`, `t2`, `t3` from the strict query and take percentiles of `t2 − t1` and `t3 − t2` among users who reached the later step. Report the median and the 75th and 95th percentiles; the mean is pulled by the tail. To choose a window, run the strict query once with a very long window on an old entry period and read off the time by which 95% of eventual converters had converted.

## Checks on the result

- `step1_users` equals `count(distinct user_id)` for the step-1 event over the entry period.
- Each step's count is no larger than the step before.
- Rerunning with the entry period moved one window earlier gives conversion within the usual period-to-period variation. A jump means the later period was not mature or the tracking changed.
- With identity stitching (anonymous id to user id), the count of step-1 units falls after stitching. If it rises, the mapping is one-to-many.
