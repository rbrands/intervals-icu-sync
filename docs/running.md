# Running Status

> **Language:** English

This document is the single reference for the deterministic running status in
the week data: what it is for, how it is computed, and which numbers it uses.
The coach-logic files and prompts describe the meaning of the values only and
do not restate these thresholds.

## Why a Running Status?

The typical athlete of this project is a cyclist who also runs, often only in
winter. The first runs after a break put a high muscular and tendon load on
the legs although their training load is low, because running is weight-bearing
and eccentric and the aerobic system is far ahead of the musculoskeletal
system. The coach therefore needs to know whether the athlete runs regularly
or is just starting again, and it must not derive that from a handful of
activities itself.

The pattern is the same as for strength training: the history is fetched
separately, the rules live in code, and only a summary reaches the coach.

## Data Source

`scripts/get_run_history.py` fetches a compact run history from intervals.icu
and writes it to `data/processed/run_history_{date}.json`.

- Activity types: `Run`, `TrailRun`, `VirtualRun`
  (`RUN_ACTIVITY_TYPES` in `src/intervals_icu/activity_types.py`).
- Fields: `id`, `type`, `start_date_local`, `moving_time`, `distance`,
  `icu_training_load`, `source`.
- Activities with `source` = `STRAVA` are excluded, as everywhere else.
- Window: `RUN_HISTORY_WEEKS` (8 weeks). When `LOOKBACK_DAYS` is larger than
  14, the window is extended so that the oldest exported run still has its
  full history.

The file is an intermediate input for `analyze_week.py` and the consolidation
step. It is not part of the coach dataset; the raw history is never exported.

A separate request is used instead of the 16-week strength history request,
because the two are consumed at different points of the pipeline: the strength
history is fetched during consolidation, while the run history must already
exist when `analyze_week.py` computes the hard-session recency from the raw
activities.

## Rolling 7-Day Windows

All rules use rolling 7-day windows counted back from a reference day, not ISO
weeks. With ISO weeks the status would flip every Monday, when the new week
starts empty.

- Window 0: the 7 days ending on the reference day (the reference day included).
- Window 1: the 7 days before window 0, and so on.

"Week" in the exported `status_reason` text means one of these windows.

## Status Rules

`run_status(run_dates, as_of)` in `src/intervals_icu/running.py` evaluates the
rules in this order; the first match wins.

| Status | Rule | Constant |
|---|---|---|
| `established` | At least one run in 5 or more of windows 0–5 | `RUN_ESTABLISHED_MIN_WEEKS` = 5 of 6 |
| `building` | Otherwise: at least one run in 2 or more of windows 0–3 | `RUN_BUILDING_MIN_WEEKS` = 2 of 4 |
| `returning` | Otherwise: at least one run within the last 8 weeks | `RUN_HISTORY_WEEKS` = 8 |
| null | No run within the last 8 weeks | |

Examples, with today as the reference day:

| Run history | Status |
|---|---|
| One run yesterday, nothing else | `returning` |
| One run per week for six weeks | `established` |
| Runs in windows 0 and 1 only | `building` |
| Regular runner, last run 22 days ago | `returning` |
| Regular runner after a two-week break (runs in windows 2–5) | `building` |
| No run in eight weeks | null |

## Status Before a Run

`run_status_before(run_dates, run_date)` answers how the athlete went into one
specific run. It applies the same rules to the runs strictly before the run's
date, with the day before the run as the reference day. A run without an
earlier run in the history window is a first run and is `returning`; the
function never returns null.

| Run | `run_status_before` |
|---|---|
| First run after a break | `returning` |
| Second run, one week later | `returning` |
| Third run, another week later | `building` |

## Exported Fields

### `week_summary.running`

Computed by `analyze_week.py` with today as the reference day. The whole block
is null when there is no run in the history window. The key is missing when no
run history file exists for today, so an unknown history is never reported as
"no runs".

| Field | Meaning |
|---|---|
| `status` | `established`, `building`, or `returning` |
| `status_reason` | Short sentence, for example `Runs in 1 of the last 4 weeks.` |
| `days_since_last_run` | Days since the most recent run |
| `runs_per_7d_last_6` | Number of runs in windows 5 to 0, oldest window first |
| `run_minutes_per_7d_last_6` | Run minutes in the same windows and order |
| `longest_run_minutes_last_28d` | Longest run of the last 28 days in minutes; null when there is none |

### `activities[].run_status_before`

Set on every exported run. Rides and `WeightTraining` never carry the key.

### `training_load_history[].run_load` / `run_sessions` / `run_time_hours`

Run training load, number of runs, and run time in hours per completed ISO
week, added to every `training_load_history` entry during consolidation from
the same run history file (no additional API request). Weeks without runs
carry `0` / `0` / `0.0`; the keys are missing when no run history file exists.

These three fields use ISO weeks, because `training_load_history` is a list of
ISO weeks; only the status rules use rolling windows. `ride_load` and
`weekly_load_target` are Ride-only, and `achievement_pct` uses `ride_load`;
`total_training_load` is Ride + Run. If run history is unavailable, the run
fields are omitted and the combined total is null.

## Effect on Hard Sessions

A run with `run_status_before` = `returning` counts as a hard session, with
`hard_session_reason` = `returning_run` unless intensity, RPE, or load already
made it hard (see [`training_readiness.md`](training_readiness.md)). Runs with
`building` or `established` follow the normal run rules.

The same function, `annotate_run_status_before()`, annotates both activity
lists from the same history file:

- `analyze_week.py` annotates the raw activities before it computes
  `days_since_last_hard_session`.
- The consolidation step (`prepare_week_for_coach.py` and both MCP servers)
  annotates the exported activities before `is_hard_session` is set.

`is_hard_session` and `days_since_last_hard_session` therefore always see the
same status for the same run.

## Configuration Constants

All constants are defined in `src/intervals_icu/running.py`.

| Constant | Value | Meaning |
|---|---:|---|
| `RUN_HISTORY_WEEKS` | 8 | History window in weeks |
| `RUN_ESTABLISHED_WINDOWS` | 6 | Windows checked for `established` |
| `RUN_ESTABLISHED_MIN_WEEKS` | 5 | Windows with a run required for `established` |
| `RUN_BUILDING_WINDOWS` | 4 | Windows checked for `building` |
| `RUN_BUILDING_MIN_WEEKS` | 2 | Windows with a run required for `building` |
| `RUN_SUMMARY_WINDOWS` | 6 | Windows in the exported series |
| `RUN_LONGEST_RUN_DAYS` | 28 | Period for `longest_run_minutes_last_28d` |

## Limitations

- The status counts runs, not their length or intensity. One short run per
  week is enough to become `established`.
- A rolling window can still change the status on a day without a run, when an
  old run leaves a window. It does not change systematically at the start of a
  week.
- Runs older than the history window are unknown to the status. A runner who
  paused for more than eight weeks starts again as `returning`.
