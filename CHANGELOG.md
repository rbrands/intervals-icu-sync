# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.8.0] - 2027-01-02

Project and week-data schema version (`VERSION`, `schema_version`) is 1.8.0.

### Changed

- Shortened `prompts/system_prompt.md` so that it fits an 8,000-character instruction limit (for example in ChatGPT) with every discipline block. The prompt now declares the `coach-logic/` files mandatory; rules that duplicated `coach-logic/decision-process.md` were removed. **When updating, replace the system prompt and upload the two new files below together.**
- Strength entries in `coach-logic/workout-library.md` now always use `tss` 0, matching the uploader.

### Added

- `coach-logic/tss-calculation.md` (TSS rules per workout and for weekly targets) and `coach-logic/output-contract.md` (format of plan text and upload JSON, final checklist), moved out of the system prompt. The Foundry agent embeds the same two files at deploy time (`<<INSERT OUTPUT RULES HERE>>` in `foundry-agent/agent.yaml`) instead of maintaining its own copy.
- `tests/test_system_prompt_size.py` checks the prompt size per discipline, the referenced knowledge files, and the JSON example in the output contract.

## [1.7.2] - 2026-12-30

Project and week-data schema version (`VERSION`, `schema_version`) is 1.7.2.

### Fixed

- Migrated both MCP servers to the official Python SDK 2.x (`mcp[cli]>=2.4.1,<3`) so Streamable HTTP requests using protocol `2026-07-28` are no longer rejected as unsupported. Replaced `FastMCP` with `MCPServer`, moved transport configuration to the SDK 2 app/run methods, and retained legacy transports, stateless HTTP, and authentication. Updated direct tool-result handling, protocol regression tests, and deployment documentation. The hosted service requires redeployment to install the new SDK.

## [1.7.1] - 2026-12-25

Project and week-data schema version (`VERSION`, `schema_version`) is 1.7.1.

### Fixed

- `get_latest_activities` now returns each activity's `id` and includes swimming activities. Swim activities are exported with their basic fields and are not classified as rides or included in ride-only fueling analysis; documented their limits in `coach-logic/input-schema.md`.

## [1.7.0] - 2026-11-29

Project and week-data schema version (`VERSION`, `schema_version`) is 1.7.0.

### Added

- Added run-specific fields to exported `Run`, `TrailRun`, and `VirtualRun` activities (`scripts/prepare_activities_for_coach.py`): `distance_km` (two decimals), `elevation_gain_m` (integer), `avg_pace_per_km`, `gap_per_km` (grade adjusted pace) and `threshold_pace_per_km` as ready-to-read `m:ss` strings per km, `gap_intensity_pct` (GAP speed, or pace speed when GAP is missing, as % of the run threshold pace speed; not comparable to cycling IF), and `load_source` (`pace`, `hr`, or `power`: the intervals.icu load model whose value matches `icu_training_load` within 1). All fields are optional and null when intervals.icu supplies no usable value; average pace falls back from `pace` to `average_speed` to distance / moving time, and speeds slower than 30:00/km are rejected. Ride and `WeightTraining` exports are unchanged. Added the fields to the `Activity` model, regenerated JSON Schema/C# contracts, documented them in `coach-logic/input-schema.md` and `README.md`, and added export tests.
- Added `metrics.run` (`scripts/get_metrics.py`): the athlete's Run sport settings from intervals.icu with `lthr`, `max_hr`, `hr_zones_bpm` (zone upper bounds in bpm), and `threshold_pace_per_km` (`m:ss` per km). `metrics.run` is null when the athlete has no Run settings entry, and every field is null when unset or malformed. The top-level `lthr` / `max_hr` are unchanged and documented as cycling values; run heart rate is judged against `metrics.run.lthr`, and a null `threshold_pace_per_km` means run load is heart-rate based. Added the `RunSettings` model and `Metrics.run`, regenerated JSON Schema/C# contracts, and added `tests/test_get_metrics_run_settings.py`.
- Added `src/intervals_icu/pace.py` with the shared m/s → `m:ss` per km conversion used by both `prepare_activities_for_coach.py` and `get_metrics.py`.
- Added a deterministic running status (`src/intervals_icu/running.py`, pure functions): `established` (runs in at least 5 of the last 6 rolling 7-day windows), `building` (at least 2 of the last 4), `returning` (any run in the last 8 weeks), or null. Rolling windows are used instead of ISO weeks so the status does not flip on Mondays. The new `scripts/get_run_history.py` fetches a compact 8-week run history (`get_run_history_activities()` in `client.py`; STRAVA duplicates excluded) into the intermediate file `data/processed/run_history_{date}.json`; it runs after `get_activities.py` in `prepare_week_for_coach.py` and both MCP `prepare_week_data` pipelines. The raw history is not exported.
- Added `week_summary.running` (computed by `analyze_week.py`) with `status`, `status_reason`, `days_since_last_run`, `runs_per_7d_last_6`, `run_minutes_per_7d_last_6`, and `longest_run_minutes_last_28d`; null without a run in the history window, omitted when no history file exists.
- Added `activities[].run_status_before` to every exported run. The same annotation is applied to the raw activities in `analyze_week.py` and to the exported activities during consolidation (local script and both MCP servers), so a run started as `returning` is a hard session for `is_hard_session` (`hard_session_reason: "returning_run"`), `days_since_last_hard_session`, and training readiness alike. Added the `RunningSummary` model, `WeekSummary.running`, and `Activity.run_status_before`, regenerated JSON Schema/C# contracts, documented the rules and thresholds in the new `docs/running.md`, the returning-run rule in `docs/training_readiness.md`, and the fields in `coach-logic/input-schema.md` and `README.md`, and added `tests/test_running_status.py`.
- Added `run_load`, `run_sessions`, and `run_time_hours` to `training_load_history`, computed per ISO week from the run history file during consolidation (local script and both MCP servers, no additional API call); weeks without runs carry `0` / `0` / `0.0`, and the keys are omitted when no history file exists. Extended `TrainingLoadHistoryEntry` and regenerated JSON Schema/C# contracts.
- Added `activities[].hard_session_reason` next to `is_hard_session`, computed by the same function in `src/intervals_icu/training_readiness.py`: `intensity` (distribution rule), `rpe`, `load` (TSS relative to CTL), `strength_maximum`, `returning_run`, or null when the session is not hard; precedence is intensity > rpe > load > returning_run. `is_hard_session` is unchanged for all existing inputs. `returning_run` applies to a run whose `run_status_before` is `returning` and that no other rule made hard. Added the field to the `Activity` model, regenerated JSON Schema/C# contracts, and documented it in `coach-logic/input-schema.md`, `docs/training_readiness.md`, and `README.md`.
- Added a *Running* section to `coach-logic/interpretation-rules.md` for cyclists who also run: run load is not equivalent to ride load and never counts toward the Ride target, run heart rate is judged against `metrics.run.lthr`, heart-rate based load under-reads short intervals, pace is compared by `gap_per_km` without estimating a threshold pace, the meaning of the running status and of `returning_run`, and when to flag a premature intensity run or a clear jump in run volume. No numeric thresholds are restated. The single-workout and weekly analysis prompts (`prompts/library/01_single_workout_analysis.md`, `02_weekly_analysis.md`, and both language versions in `docs/prompt_library.md`) report running only when relevant.
- Added a `run_settings` area ("Run settings") to the deterministic data quality check (`check_athlete_data` in both MCP servers, `scripts/check_athlete_data.py`, notebook). It is emitted only for athletes with a run in the last 28 days (a run among the lookback activities, or any of the last four values of `week_summary.running.runs_per_7d_last_6` above 0); other athletes still get eight areas. `Warning` when `metrics.run` or `metrics.run.lthr` is missing or not positive, with a fix text recommending a run threshold heart rate; `OK` otherwise, with a hint when the run value equals the cycling `metrics.lthr`. A missing threshold pace is never a warning. Evidence: `run_lthr`, `cycling_lthr`, `runs_last_28d`. The fix ranks after W' consistency. Updated the manual rules in `prompts/library/06_consistency.md` and `docs/prompt_library.md`, the area table in `README.md`, `webservice/README.md`, and the `check_athlete_data` tool descriptions.

### Changed

- For runs with heart-rate-based load, coaching no longer names threshold or VO2max from `training_distribution`: heart-rate lag can place short intervals in lower zones. Describe intensive or interval sessions using `interval_summary` for structure; canonical `vo2max-*` and `lactate-threshold-*` tags may identify the stimulus. Hard-session classification and the cap are unchanged.
- The weekly and single-workout analysis prompts now request athlete-facing findings and consequences in plain language, avoid echoed instructions and irrelevant data caveats, and limit running discussion to four sentences. Both system prompts prohibit technical field names and code formatting in athlete-facing prose while preserving the structured upload JSON contract.
- `training_load_history` now includes Ride-only `ride_load` and reports Ride + Run in `total_training_load`, matching `week_summary`. `weekly_load_target` and `achievement_pct` remain Ride-only; CTL/ATL include all sports. The combined total is null if run history or Ride load is unavailable. Updated contracts, load accounting documentation, and the weekly analysis prompt to use `ride_load` for Ride comparisons and to report running separately.
- `is_hard_session` and `days_since_last_hard_session` now classify intensive runs as hard: a `Run`, `TrailRun`, or `VirtualRun` with a `Threshold` distribution counts as hard without the 50 TSS / RPE gate, which stays in place for rides. `HIIT`, `Polarized`, the CTL-relative load rule, and RPE >= 7 apply to runs as before; rides and `WeightTraining` are unchanged. Run loads are lower for the same recovery cost and heart-rate zones under-read short running intervals, so an interval run such as 8 x 400 m was previously exported as not hard. Documented in `docs/training_readiness.md` and `README.md`.
- Defined the run activity types once in `src/intervals_icu/activity_types.py`; `training_readiness.py`, `analyze_week.py`, `prepare_activities_for_coach.py`, and `get_activities.py` import the shared constant.
- The hard-session cap for athletes 50+ (`coach-logic/decision-process.md`) now covers rides and runs: at most 2 hard endurance sessions per ISO week, counting every completed ride or run with `is_hard_session: true` except runs with `hard_session_reason: "returning_run"`, which stay hard for day spacing and readiness only. A hard run never replaces the weekly VO2max stimulus of the VO2max age rule. Drop order, race handling, and the under-50 rule are unchanged. Aligned the cap wording in `prompts/system_prompt.md`, `foundry-agent/agent.yaml`, and the `zwift`, `gravel`, and `cross` discipline prompts.
- The hard-session cap for athletes 50+ is never exceeded: the weekly VO2max session is dropped when already completed or planned counted sessions fill the cap (previously only "two races"). Because hard runs do not satisfy the VO2max age rule, the plan text then states in one sentence that the weekly VO2max stimulus is missing because hard runs used the budget and recommends keeping one slot free for it in the following week (`coach-logic/decision-process.md`).
- Runs no longer require carbohydrate data. The data quality `activity_feedback` area now uses two denominators: RPE is expected for rides and runs, carbohydrate intake for rides only (strength stays excluded from both, decision D6). A group that is non-empty and has no value at all is `Missing`, other gaps are `Warning`, and a window with only runs that have RPE is `OK`. The explanation reports both ratios and states that runs are excluded from carbohydrate tracking; the fix text is "Record RPE for recent rides and runs and carbohydrate intake for rides."; evidence gains `rpe_applicable_activities` and `carbs_applicable_activities`, and `carbs_recorded` now counts rides only. Updated the manual rules in `prompts/library/06_consistency.md` and `docs/prompt_library.md` and the area table in `README.md`.
- Excluded runs (`Run`, `TrailRun`, `VirtualRun`) from the fueling analysis the same way as `WeightTraining`: `fueling_analysis.py` skips them, so they no longer enter `fueling_analysis.weekly_summary` (averages, long-ride and underfueled counts) or the recommendations; consolidation (local script and both MCP servers) attaches no `fueling` block to runs, and a run no longer consumes a same-day ride's fueling result; `week_summary.fueling_form_analysis` is computed from rides only and omitted in weeks without a ride. Rides are unchanged. Documented in `coach-logic/input-schema.md`, the *Running* section of `coach-logic/interpretation-rules.md`, and `README.md`.

## [1.6.3] - 2026-11-28

Project and week-data schema version (`VERSION`, `schema_version`) is 1.6.3.

### Added

- Added the `gravel` discipline profile (`prompts/discipline_gravel.md`) for gravel racers (3–6 h): steady-load aerobic durability first, a late-ride threshold block inside the long ride in Build and Peak, low-cadence threshold work, a start simulation alternating with VO2max, strict long-ride fueling, `GravelRide` as the planned activity type when the athlete's long rides use it, and handling of gravel rides without power data.
- Registered `gravel` as a runtime discipline in the Foundry agent (`agent.yaml`, `deploy_agent.py`), the Chainlit and invoke test clients, and the documentation tables.
- Added a "Late-Ride Threshold (Z2 → Z4)" structure to the workout library with low, moderate, and high doses; it replaces the week's long ride and carries a `race-specific` tag. `decision-process.md` selects it for gravel goals, the Zwift race start doubles as the gravel start simulation, and outdoor ride types named by a discipline block (`GravelRide`, `MountainBikeRide`) follow the outdoor step model.

## [1.6.2] - 2026-11-14

Project and week-data schema version (`VERSION`, `schema_version`) is 1.6.2.

### Changed

- Raised the generic hard-session load threshold from 1.5 x CTL to 2.5 x CTL (when CTL > 0); RPE >= 7 now makes any non-WeightTraining activity hard regardless of distribution.
- Coach logic now consumes `is_hard_session` instead of restating the rule.

## [1.6.1] - 2026-11-10

Project and week-data schema version (`VERSION`, `schema_version`) is 1.6.1.

### Added

- Hard-session cap for athletes 50+ in decision-process.md: at most 2 hard cycling sessions per week (races, VO2max, race-specific, threshold); threshold is dropped first, VO2max last; strength never counts toward the cap; completed rides with TSS ≥ 1.5 × CTL count as hard; openers and K1/K2 sprints do not; cap anchored in the agent instructions.

## [1.6.0] - 2026-11-04

Project and week-data schema version (`VERSION`, `schema_version`) is 1.6.0. 

### Added

- Added integer `phase_min_sessions` / `phase_max_sessions` to `week_summary.strength`: the bounds of `phase_target_sessions` for `current_phase` (adaptation 4/6, transition 2/3, maximum 8/12); both null for `maintenance` or an unset phase. `phase_target_sessions` stays the human-readable range. Regenerated JSON Schema/C# contracts.
- Added deterministic strength phase selection to `week_summary.strength`: `phase_current_week` / `phase_next_week`, `recommended_sessions_current_week` / `recommended_sessions_next_week` (2 or 1), and `phase_reason_current_week` / `phase_reason_next_week` (`continue`, `advance_min_reached`, `no_history`, `gap_reset`, `build_guard`, `beginner_build`). The phase advances when the run reaches its minimum (adaptation 4, transition 2, maximum 8). No history or a gap of 21 days or more resets to adaptation. Build/Peak weeks switch to maintenance after at least one full adaptation run; otherwise they use one beginner adaptation session. The next-week phase also counts planned WeightTraining events later this week. All three pipelines use the same logic. Regenerated JSON Schema/C# contracts and resolver/summary tests.
- Added `p5min_pct_ftp`, `estimate_representative`, and `power_profile_period_days` to `metrics.vo2max_classification`. The flag is `false` below 100% FTP, `"likely_understated"` from 100% to below 105%, `true` at or above 105%, and null without p5min or usable FTP. Coaching excludes non-representative estimates/categories from VO2max limiter and performance-trend evidence and mentions the missing maximal 5-minute effort once. Regenerated JSON Schema/C# contracts and threshold, missing-input, and export tests.
- Added anchored strength-phase inference: sessions without activity/planned tags inherit the latest earlier activity-/plan-resolved phase within 21 days (`phase_source: "inferred"`), count toward the current run, and do not anchor further inference. Sessions before the first resolved phase or at gaps of at least 21 days remain `none`.
- Added `inferred_sessions_last_16_weeks` and `phase_overdue` to the compact strength summary. Overdue means a count above 6 adaptation, 3 transition, or 12 maximum sessions, without an automatic phase switch.
- Added `strength_phase`, `strength_phase_source`, and per-session `strength_tagging_reminder_needed` to exported WeightTraining activities in local consolidation and both MCP pipelines, preserving original tags and keeping the full history internal. Regenerated JSON Schema/C# contracts.
- Added a `strength_untagged` area to the deterministic data quality check (`check_athlete_data` in both MCP servers, `scripts/check_athlete_data.py`, notebook): a `Warning` when `week_summary.strength.tagging_reminder_needed` is true, listing the untagged `WeightTraining` activities of the current and previous ISO week (date, name, id) and suggesting `strength-<current_phase>` (`strength-adaptation` when the phase is null); `OK` otherwise. The report now has eight areas.
- Added pull-request deployment of the Foundry staging agent for same-repository PRs targeting `main`; production deployment remains limited to pushes on `main` and manual runs.
- Added `WeightTraining` activities to the raw and coach activity exports when intervals.icu supplies training load. The coach export contains only the reduced strength field set and excludes ride/run power, heart-rate, zone, interval, decoupling, W'bal, power-curve, DFA, fueling, and weather analyses.
- Added per-sport Ride, Run, and Strength load/session/time totals to `week_summary`; combined totals remain Ride+Run, while strength sessions are excluded from ride-focused analyses and fueling.
- Added Ride-only planned TSS accounting with additive `counted`, `planned_ride_tss`, and `planned_other_tss` fields, plus a local MCP `check_plan_tss` tool using completed Ride load. WeightTraining plan validation requires one canonical phase tag, 30-75 minutes, no steps or library ID; local MCP validation allows one ride plus one strength session per date and optionally checks supplied athlete day constraints.
- Added Friel off-bike strength taxonomy, phase library, progression/frequency/placement rules, and compact-summary coaching across coach logic, system/discipline/weekly-analysis/planning prompts, and the Foundry agent/skill. Plans permit one ride plus one strength session per day, keep weekly TSS/hours Ride-only, and include strength in LIMITED-day caps; optional RPE generates no missing-data reminders.
- Added `planned_ride_hours` / `planned_other_hours` reporting and optional Ride-only weekly time-budget checks. Local MCP plan validation applies LIMITED-day time caps to the combined duration of all sports, including WeightTraining.
- Added internal 16-week strength history with activity/planned tag resolution and exported `week_summary.strength` phase tracking. Only `strength-maximum` WeightTraining sessions count as hard sessions; the generic TSS-to-CTL hard-session threshold is disabled for strength.

### Changed

- Reordered the strength description template in `coach-logic/workout-library.md`, `docs/strength_training.md` (4.1) and both Foundry agents: phase line → sets × reps @ % 1RM and rest → "Exercise example: <exercises> – or equivalent exercises from your own program" → progression note. The load line is the prescription; exercises are suggestions only, and the label is localized via `response_language` (German "Übungsbeispiel").
- `upload_plan.py` and both MCP `upload_week_plan` tools now overwrite `tss`, the `TSS: <n>` description mention, and `duration_minutes` of generated rides with steps with the values computed from the steps before uploading (printed as `Adjusted:` lines); `WeightTraining` entries get `tss` 0. Library workouts are unchanged.
- `check_plan_tss` (script and both MCP tools) still reports `stated_tss` vs `computed_tss` and `mismatch` per workout, but a mismatch is now informational (new `notes` list) and no longer makes the result invalid. The weekly total uses the computed values; only the weekly target deviation (or an exceeded optional Ride time budget) sets `valid` to false. `WeightTraining` reports `computed_tss` 0, and step durations/power also accept the legacy `duration`/`power` aliases and nested `workout.steps`.
- Narrowed the readiness window for current-week plans to today's date only (previously today and tomorrow) in coach logic, the system prompt, both Foundry agents and `docs/strength_training.md`: from tomorrow on, sessions follow form zone, ramp, `week_type` and `training_load_history`. When today's readiness is yellow or red and a key session or a strength session is placed on tomorrow's date, the plan adds one sentence that readiness should be re-checked in the morning (for example via next best training). The strength same-day rule (yellow: no `strength-maximum`; red: no strength) now applies to today's date only and never excludes tomorrow; next-best-training and next-week plans are unchanged.
- The coach no longer chooses the strength phase or applies the fuzzy advance rule or the cycling-phase guard. It uses the request's `Strength phase for this plan: <phase>|none`, falling back to the Python-computed week phase. The recommended session count is the default and maximum; fewer sessions are allowed only for high-risk form, a consistent one-session pattern, or no valid day left, with a one-sentence reason. Strength planning is on by default. Updated coach logic, `docs/strength_training.md`, the system prompt, the next-best-training prompt and both Foundry agents.
- Clarified D2 across coach decision rules, the system prompt and both Foundry agents: yellow/red readiness limits only the applicable day's strength session and never reduces weekly strength frequency or makes one session enough. Corrected the production agent's stale RECOVERY-week frequency reduction.
- Updated the data-quality strength-tagging summary to "Untagged strength sessions are counted as the current phase. Tag a session only if it was a different phase." Unresolved (`none`) sessions instead use "Tag the session with a strength-<phase> tag so it counts toward the phase." Mixed findings retain both instructions in text and JSON.
- Extended `tagging_reminder_needed` to inferred sessions in unplanned current/previous ISO weeks. Data quality now reports inferred sessions as "counted as <phase> - tag the session if it was a different phase"; unresolved sessions retain the suggested-tag wording. Listings remain limited to exported activities and exclude plan-resolved/suppressed sessions.
- Strength phase runs now stop at gaps of at least 21 days between sessions, preventing a recent unresolved or newly tagged session from reviving an old phase count. `untagged_sessions_last_16_weeks` still counts only `none`.
- Excluded `WeightTraining` activities from the data quality `activity_feedback` RPE check as well as the carbohydrate check (decision D6); rides and runs are unchanged. Evidence fields are now `applicable_activities` and `strength_activities_excluded` (replacing `carbs_applicable_activities`).
- Moved the strength tagging reminder out of the coach texts: `coach-logic/decision-process.md`, `coach-logic/input-schema.md`, the Foundry skill, the weekly-analysis prompt and `docs/strength_training.md` now state that `tagging_reminder_needed` is surfaced by the data quality check and the coach never mentions tagging in plans or analyses.
- Added a *Power profile validity* rule to `coach-logic/interpretation-rules.md` and a matching note in `coach-logic/input-schema.md`: `power_profile` values are 42-day training bests, not tests. A `p5min` below FTP (or clearly below `p3min`) means no maximal 5-minute effort exists in the window and must not be cited as evidence of a low 5-minute capacity or VO2max limiter, nor compared to FTP.
- Added a two-part RECOVERY-week structure: short low-intensity sessions and rest in days 1–3, short moderate/high-intensity sessions or due benchmark tests in days 4–6, and rest/easy spin on day 7; weekly TSS stays anchored to the reduced target, and strength starts on day 4.
- Updated RECOVERY-week strength guidance: preserve normal phase, dose, and frequency; count sessions toward phase progression, but schedule strength only from day 4 onward.
- Next-best-training may include one main session plus an optional same-day `WeightTraining` entry when strength opt-in applies; the easier alternative remains prose-only.
- Made strength planning opt-in: plan strength only with recent WeightTraining activity in the compact strength summary or an explicit athlete request; otherwise omit strength from plans and analysis. When activity exists but the phase is unknown, adaptation is only a working assumption.
- Ranked strength placement by rest day, easy/recovery ride, then threshold day, with explicit exclusions and spacing; athlete day preferences override ranking only. Localized the full strength description and phase counter, added phase-completion text, and require the prose day list to mirror final upload JSON.
- Scoped same-day training readiness by planning horizon: fully applicable to next-best training, limited to today/tomorrow in current-week plans, and ignored for next-week plans. Strength weekly frequency reduces only for high-risk form or consistently low completion, not for RECOVERY weeks; yellow/red readiness only limits today's same-day strength session.
- Extended strength phase fallback to the nearest planned WeightTraining event in the same ISO week (`planned_week`), preserving activity/same-date priority and preferring the earlier date on ties. Planned-event fetches cover full ISO weeks. Added compact `tagging_reminder_needed` for unresolved current/previous-week sessions without a planned strength event; analysis uses adaptation only as a working assumption when the phase is unknown. Regenerated JSON/C# contracts.
- Kept strength history internal instead of exporting its raw rows to coach/MCP clients. `week_summary.strength` now includes four completed ISO-week session counts (oldest first) and an untagged-session count for the history window. Local and hosted MCP preparation share the compact derivation; week-data schema version is now 1.7.0 and the JSON Schema/C# contracts are regenerated.

### Fixed

- Clarified the strength RACE-week rule in coach logic, the system prompt and both Foundry agents: only `week_type: RACE` limits strength to the `maintenance` phase; a planned race event in a `NORMAL` week (for example a weekly Zwift club race) excludes only the race day itself and never reduces weekly strength frequency. Previously the undefined "RACE week" wording could silently drop all strength sessions for athletes with weekly races.
- Fixed `week_summary.days_since_last_hiit`, `days_since_last_polarized`, and `days_since_last_hard_session` being null early in the week: the recency fields are now computed from all exported activities in the lookback window relative to `current_date`, not only from the current ISO week, so training readiness sees a hard session from the previous weekend again. Weekly totals stay ISO-week based, and the recency fields are now also present when the current week has no qualifying activities yet.
- Retained WeightTraining activities with null or zero training load in raw/coach exports and weekly analysis. Missing load stays null on activities and contributes zero to strength load totals; tag/date-based phase, session counts, and hard-session classification do not require load. STRAVA duplicate exclusion and ride/run filters are unchanged.

## [1.5.0] - 2026-10-31

### Added

- Added `src/intervals_icu/dfa_a1.py`, a dependency-free DFA alpha 1 analysis of the in-ride R-R intervals that intervals.icu stores as the `hrv` activity stream when HRV logging is enabled on the head unit: beat parsing, 20 % artifact filter, 120-second sliding windows (30 s step, first 10 minutes ignored), short-term scaling exponent over box sizes 4–16, and a compact summary with coverage/artifact quality gate, mean a1, time above 0.75 / below 0.5, power and HR at a1 ≈ 0.75, and `power_at_0_75_pct_ftp` relative to the activity FTP. In-ride durability intentionally stays with `decoupling` to avoid two competing durability labels.
- Added `activities[].dfa_a1_summary` to the coach export. `prepare_activities_for_coach.py` analyzes at most the three newest rides that are ≥ 60 min, were ridden as aerobic sessions (`training_distribution` `Base` or `Pyramidal`, or a canonical `aerobic-threshold-*` / `recovery-*` tag that states the intent and overrides a spiky outdoor power distribution), have heart-rate data, carry no `lactate-threshold-*`/`vo2max-*`/`race-specific-*` tag, are not races, and list `hrv` in their intervals.icu `stream_types`. Threshold workouts, HIIT and fast group rides are deliberately not analyzed so that a low aerobic share never reads as a warning. The key is omitted for all other activities; rides whose strap data fails the quality gate get `valid: false` with a `reason`.
- Added `week_summary.aerobic_threshold_estimate` in `analyze_week.py`: `rides_used` and `threshold_windows_total` as the evidence behind the estimate, `power_at_0_75` / `hr_at_0_75` weighted by each ride's `threshold_windows` (a ride that spent many windows near DFA a1 = 0.75 dominates one that barely touched the band; rides without a window count carry weight 1), the athlete's configured Zone 2 ceiling (`z2_upper_power`, `z2_upper_source` = `athlete_zones` or `ftp_75pct`), and the relative `delta_pct`. Omitted when no valid ride crossed the threshold; per-ride facts such as `time_above_0_75_pct` are not averaged at week level. No multi-week trend is computed, consistent with the lookback focus. The console report shows the weighted estimate with its ride and window counts.
- Added `metrics.power_zones_pct` (upper bounds of the configured Ride power zones in % FTP) to `get_metrics.py` as the zone reference for the aerobic-threshold estimate.
- Added `stream_types` support to `get_activity_streams` so callers can request only the streams they need (`?types=`), and documented DFA a1 reading rules and its separation from the nightly `metrics.hrv` in `coach-logic/input-schema.md` and `coach-logic/interpretation-rules.md`. Week-level `delta_pct` bands are ±10 % wide to reflect the method's individual limits of agreement (around ±20 W) and the individual LT1/FTP ratio (roughly 55–85 % FTP).
- Added a *Cross-check with FTP vs. eFTP* rule to `coach-logic/interpretation-rules.md` and `docs/dfa_a1.md`: `metrics.ftp_eftp_delta_pct` (six-week reference) and `aerobic_threshold_estimate.delta_pct` (lookback reading) are independent comparisons against the same configured FTP; read together they show whether this week's aerobic reading fits the longer-term performance picture. Covers both directions (declining and building form) and is phrased as hypotheses the coach states, not diagnoses — the dataset holds one lookback, so trend judgements stay with the athlete in intervals.icu.
- Added `tests/test_dfa_a1_analysis.py` covering the scaling exponent on synthetic series, quality gates, the activity gate, the shared stream usage for W'bal, and the weekly aggregate including its `threshold_windows` weighting.
- Added DFA a1 output instructions to the single-workout and weekly analysis prompts (`prompts/library/01_single_workout_analysis.md`, `02_weekly_analysis.md`, and both language versions in `docs/prompt_library.md`): the coach reports time above 0.75, `power_at_0_75_pct_ftp` vs. the Zone 2 ceiling and `threshold_windows` per ride, turns the week-level `aerobic_threshold_estimate` into a concrete watt/HR pacing range for long aerobic rides, and stays silent when the fields are absent.
- Added `docs/dfa_a1.md` as the single reference for the DFA a1 feature: concept and distinction from wellness HRV, device prerequisites, computation and quality gates, dataset fields, coach reading rules and the FTP/eFTP cross-check, limitations, configuration constants, and references.

### Changed

- Aligned the W'bal gate in `prepare_activities_for_coach.py` with the canonical tag taxonomy: it now triggers on `vo2max-*` / `race-specific-*` tags and activity type `Race`; the previous undefined substring match on tags containing "event" was removed. The DFA a1 gate reuses the same prefixes (plus `lactate-threshold-*`) for its exclusions.
- `prepare_activities_for_coach.py` now fetches activity streams once per ride with a type filter and shares them between the W'bal and DFA a1 analyses instead of downloading the full stream payload for W'bal alone.
- Regenerated the week-data contracts (`contracts/week-data/week-data.schema.json`, `contracts/week-data/WeekDataDto.cs`) for `ActivityDfaA1Summary`, `AerobicThresholdEstimate`, and `metrics.power_zones_pct`.

### Fixed

- Corrected the interpretation of the per-ride `activities[].activity_eftp` across coach-logic and prompts: the value is estimated from the best efforts of that single ride and is a lower-bound estimate, so values below the configured FTP are expected for any ride without near-maximal efforts and carry no signal. Added a *Per-Activity eFTP* section to `coach-logic/interpretation-rules.md`, expanded the field description in `coach-logic/input-schema.md` and `README.md`, and removed the `prompts/discipline_zwift.md` "FTP consistency" rule that told the coach to flag a trainer vs. power-meter mismatch whenever a `VirtualRide` eFTP deviated more than 5 % from FTP — that rule fired on every easy ride and produced nonsense warnings. The mismatch concept is dropped entirely rather than negated, so it cannot prime the model to raise it. Per-ride eFTP is now only mentioned when it reaches or exceeds the configured FTP (possible breakthrough / outdated FTP); trend reading stays with the athlete-level `metrics.eftp`.


## [1.4.2] - 2026-10-25

### Removed

- Removed `metrics.ew_prime`: it was read from the same Ride sport setting as `metrics.w_prime` and therefore always duplicated it. Use `metrics.w_prime` for the configured value and `metrics.rolling_w_prime` for intervals.icu's estimate; activity-level `w_prime_j` already falls back to the rolling estimate when no W' is set.

### Fixed

- Updated the data-quality check to require a non-empty macrocycle `phase` for both the current and next week; week entries or day constraints alone no longer count as a season plan.
- Added `VERSION` and the deployment workflow to the code-deployment path filters so version-only releases trigger staging deployment.

## [1.4.1] - 2026-10-21

### Added

- Added the `zwift` discipline profile (`prompts/discipline_zwift.md`) for Zwift racers: VO2max and 3–5 min power first, a Z6 → Z4 start simulation, threshold as the race base, flying K2 sprints, a cap of two races per week where each race replaces a hard session, recognition of spontaneous races from activity name or load (treated as `RACE_C` after the fact), ZRL-style series as `RACE_B`, and hints on indoor cooling, W/kg, and trainer vs. power-meter FTP consistency.
- Registered `zwift` as a runtime discipline in the Foundry agent (`agent.yaml`, `deploy_agent.py`), the Chainlit and invoke test clients, and the documentation tables; the winter-racing add-on in `docs/prompt_library.md` now points to the profile for athletes whose main goal is Zwift racing.
- Added a "Zwift Race Start (Z6 → Z4)" structure to the workout library with low, moderate, and high doses and no recovery between the Z6 opening and the Z4 block.
- Added a rule to `decision-process.md` for completed races without a calendar entry: they are treated as `RACE_C` after the fact and the comparable hard session is removed from the remaining week.

### Changed

- Extended race-specific selection in `decision-process.md` to Zwift-racing goals and to the new Zwift-race-start structure.

## [1.4.0] - 2026-10-20

### Added

- Added the `cross` discipline profile (`prompts/discipline_cross.md`) for cyclocross racers: race weekends act as the key session, standing starts and low-cadence microbursts as race-specific stimuli, race fueling rules for sub-1 h events, and a conservative handling of unseen running load. Phase and race category are followed as deliberate athlete inputs; only `RACE_A` in a Base phase is flagged.
- Registered `cross` as a runtime discipline in the Foundry agent (`agent.yaml`, `deploy_agent.py`), the Chainlit and invoke test clients, and the documentation tables.
- Added a "Standing Starts (Z7)" structure to the workout library with low, moderate, and high doses and full recovery between efforts.
- Added "Embedded Neuromuscular Sprints" to the workout library: K1 (6 s, alactic, year-round) and K2 (20 s, lactic, late Base onward) sprints placed in the first hour of a Z2 ride, keeping the ride's `aerobic-threshold` tag. Referenced from the fitness, cross, and criterium profiles and from the endurance rules in `decision-process.md`.
- Added a Z7 representation rule to `training-zones.md`: sprint steps use a nominal `power_pct_ftp` of 160 as a floor for display and TSS, while the description states "maximal effort".
- Added a "Training Environment" rule to `decision-process.md`: the coach derives an indoor/outdoor default from the `activities[].type` majority in the input window (explicit chat statements win, fewer than two rides default to outdoor) and states a data-derived default in the plan text without asking.
- Exposed `activity_type` in the coach output contract (`system_prompt.md`, `agent.yaml`): `VirtualRide` for indoor workouts, omitted for outdoor; the workout step model now follows `activity_type` instead of an unspecified indoor/outdoor notion.
- Added `tests/test_fueling_sprint_detection.py` covering sprint detection and ride classification.

### Changed

- Extended race-specific selection in `decision-process.md` to cyclocross goals and to the new standing-start structure.
- Clarified in the workout library that cyclocross microbursts are ridden from low cadence / low speed.
- `fueling_analysis.py` now detects sprint intervals via standalone seconds-only durations up to 30 s (so `6x 6s` counts) instead of a fixed pattern list, and no longer matches the seconds part of minute durations such as `5m26s`.
- Outdoor workout modeling: embedded sprints are described in the workout description rather than as steps.

## [1.3.10] - 2026-10-18

### Added

- Added `completed_tss` to `check_plan_tss` so current-week validation compares completed and planned load against the full weekly target; it defaults to zero for future weeks.

### Changed

- Clarified phase handling in the coaching logic: `phase` is an optional plan-provided training phase, distinct from `week_type`; standard periodization phase "base" applies when no usable phase is available.
- Simplified coach-facing training plan entries to include only the optional `phase` tag, removing the plan name and phase date boundaries. Updated the schema, DTO, and notebook output accordingly.

### Fixed

- Fixed the deployed MCP validation tool so the plan schema is available in the Azure App Service package: the deployment artifact now includes the `contracts/` tree, which restores access to `contracts/week-plan/week-plan.schema.json` during `validate_week_plan` checks.
- Fixed `get_latest_activities` so compact activity results also include `Run`, `TrailRun`, and `VirtualRun` entries and expose each entry's `type` field for clients that rely on the compact list.

## [1.3.9] - 2026-10-15

### Changed

- Limited next-best-training prose to 100 words and reused the weekly plan's existing output contract and save/validate/upload workflow for one workout; upload requires an explicit user request, and rest recommendations remain prose only.

### Added

- Added the `next_best_training` prompt (`prompts/library/07_next_best_training.md`): recommends exactly one training session for today (plus a fallback) based on training readiness, load balance, plan context, and missing stimuli, without follow-up questions; if a session was already completed today, it gives a preliminary recommendation for the next day.
- Registered the new prompt in the prompt loader (aliases `next`, `next_training`, `today`) and exposed it as `coach_prompt_next_best_training` in the local and hosted MCP servers.
- Documented the prompt in German and English in `docs/prompt_library.md`.

## [1.3.8] - 2026-10-15

### Added

- Added the `fitness` discipline profile (`prompts/discipline_fitness.md`) for athletes without a race goal: VO2max maintenance, stable CTL band, consistency over peaking, no taper, Peak phase reinterpreted as a benchmark week, and strength training recommended in prose only.
- Registered `fitness` as a runtime discipline in the Foundry agent (`agent.yaml`, `deploy_agent.py`), the Chainlit and invoke test clients, and the documentation tables.

## [1.3.7] - 2026-10-11

### Added

- Added deterministic athlete-data completeness and consistency checks as a shared Python function and the `check_athlete_data` tool in both local and hosted MCP servers, accepting existing JSON without additional API calls.
- Added seven-area status reports, comparison evidence, contextual 20-minute power notes, overall completeness, a single data-quality fix, and regression coverage for thresholds and missing data.
- Added a local `check_athlete_data.py` CLI with text/JSON output and a data-quality report in the weekly summary notebook, both using the shared deterministic checks.

### Changed

- Switched the production Foundry cycling coach agent to the `gpt-6-luna` model deployment.
- Made `check_athlete_data` return a native MCP structured JSON object with an output schema instead of a serialized JSON string; local CLI text/JSON output remains unchanged.
- Updated the consistency prompt to prefer the deterministic tool, added activity-feedback checks, and clarified boundary thresholds and manual fallback behavior.

## [1.3.6] - 2026-10-10

### Added

- Added criterium microburst examples to the workout library with low, moderate, and high doses, using 15 s Z6 efforts and 45 s Z2 recovery within blocks.

### Changed

- Updated race-specific selection rules to include criterium microbursts as an alternative to breakaway sets, clarifying recovery between blocks and the distinction from VO2max intervals.

### Fixed

- Prevented long workout descriptions and appended fueling guidance from being truncated during upload, preserving the complete workout notes for criterium sessions with many intervals.

## [1.3.5] - 2026-09-27

### Added

- Added `ctl_delta`, `atl_delta`, and `form_absolute_delta` to exported activities, comparing each activity with the chronologically previous exported activity. Delta fields appear beside their corresponding values and are null when no comparison is available.
- Documented activity-level delta semantics in the coach input schema.

## [1.3.4] - 2026-09-23

### Added

- Added `activities[].is_hard_session` to consolidated coach data, using the same CTL, distribution, load, and RPE rules as hard-session recency.
- Added post-activity `ctl`, `atl`, and `form_absolute` (CTL − ATL) to every exported activity, sourced from intervals.icu `icu_ctl`/`icu_atl`, so the fitness/fatigue/form trajectory is visible per session instead of only as the current `week_summary` snapshot. JSON Schema and C# DTO contracts were regenerated accordingly.

## [1.3.3] - 2026-09-19

### Changed

- Added CTL-relative load to hard-session detection: any session with TSS at least 50% above current CTL now resets hard-session recency, alongside the existing intensity-distribution and RPE rules.

## [1.3.2] - 2026-09-11

### Added

- Added `RACE_A`, `RACE_B`, and `RACE_C` calendar events to the curated current- and next-week coaching dataset, including race priority and taper-aware coaching rules.

## [1.3.1] - 2026-09-09

### Fixed

- Improved week-plan schema validation errors so temporary file paths and complete plan contents are not included in the output; nested errors now identify the relevant field and location.

## [1.3.0] - 2026-09-06

### Added

- Added explainable `week_summary.training_readiness` output for today's or the next session, combining form, hard-session recency, HRV, resting heart rate, and sleep.
- Added weighted readiness scoring with safety vetoes, confidence based on available inputs, per-signal contributions, and explicit handling for missing wellness data.
- Added generated JSON Schema and C# DTO contract support plus focused regression coverage for readiness classification and overrides.
- Added an English, blog-ready guide explaining the Training Readiness traffic light, its scoring model, safety rules, confidence, and limitations.

### Changed

- Updated coaching rules and the metrics/wellness prompt to consume the readiness result without duplicating or re-deriving its thresholds.
- Refined hard-session recency so `Threshold` rides count as hard only at 50+ TSS or RPE 7+, while `HIIT` and `Polarized` sessions remain hard regardless of load.
- Added the training-readiness traffic light, score, confidence, contributing signals, and safety limits to the weekly summary notebook.

### Fixed

- Restored the intended decoupling validity rule: activities must be both at least 90 minutes long and endurance-oriented (`Base`, `Pyramidal`, or `Threshold`), excluding long `HIIT` and `Polarized` rides from labels and weekly averages.

## [1.2.11] - 2026-09-05

### Fixed

- Fixed durability decoupling validity so activity labels and weekly `avg_decoupling` use an explicit 90-minute minimum duration instead of deriving validity from training distribution or zone balance.
- Fixed `fueling_form_analysis` so `durability_limited_by_fueling: true` takes precedence in the interpretation and no longer reports fueling as adequate at the same time.
- Aligned fueling-related durability checks with the same valid-decoupling rule, preventing short high-decoupling rides from setting `durability_limited_by_fueling`.

## [1.2.10] - 2026-09-04

### Added

- Added optional `activity_type` support to planned activity uploads, allowing week-plan entries to create `Run`, `TrailRun`, `VirtualRun`, and `WeightTraining` events while preserving `Ride` as the default for existing plans.
- Added schema and regression coverage for optional upload activity types, including run and weight-training entries without workout steps.
- Updated local and hosted MCP tool descriptions to document optional `activity_type` support for plan validation and upload.

### Fixed

- Fixed the deployed MCP validation tool so the plan schema is available in the Azure App Service package: the deployment artifact now includes the `contracts/` tree, which restores access to `contracts/week-plan/week-plan.schema.json` during `validate_week_plan` checks.
- Fixed `get_latest_activities` so compact activity results also include `Run`, `TrailRun`, and `VirtualRun` entries and expose each entry's `type` field for clients that rely on the compact list.
- Restricted decoupling to power-based activities only: runs without power data no longer expose `decoupling` or weekly decoupling aggregates, while power-enabled runs and rides preserve the metric.
- Omitted `interval_hr_analysis` from activities without power data, since the interval drift analysis requires power-based interval intensity.

## [1.2.9] - 2026-09-04

### Added

- Added running activity support for `Run`, `TrailRun`, and `VirtualRun` in the activity fetch, coach export, and weekly analysis filters.
- Added HR-zone fallback handling for activities where `icu_zone_times` is missing but `icu_hr_zone_times` is populated, preserving Z1/Z2, Z3/Z4, and Z5+ distribution for runs without power data.
- Added regression coverage for running activities with HR zones and low training load.

### Changed

- Changed running activity filtering so runs are included whenever intervals.icu supplies `icu_training_load`, even when the load is below the cycling threshold of `20`.
- Omitted power-specific fields, including FTP, power, polarization index, power curve, and W'bal details, from coach exports for activities without power data.

## [1.2.8] - 2026-09-03

### Fixed

- Fixed `metrics.ftp` in the MCP coach data to use the manually configured Ride FTP from `sportSettings`, while keeping `metrics.rolling_ftp` as the separate rolling estimate.
- Fixed `metrics.w_prime` to use the current manually configured Ride W' from `sportSettings` instead of the value stored on the latest activity.

### Added

- Added `type` to each exported activity, preserving the original intervals.icu activity type for future multi-sport support.
- Added `activity_ftp` and `activity_eftp` to each exported activity, preserving the FTP and activity-specific eFTP values supplied by intervals.icu.
- Added `metrics.ew_prime` for the effective Ride W' value from the current intervals.icu sport settings.
- Added `metrics.ftp_eftp_delta_pct`, the relative percentage difference between the configured FTP and effective FTP (eFTP).
- Added day-based recency fields to `week_summary`: `days_since_last_hiit`, `days_since_last_polarized`, and `days_since_last_hard_session`.

## [1.2.7] - 2026-08-31

### Fixed

- Fixed client-side request cancellations (e.g. .NET `TaskCanceledException`) during `prepare_week_data` in the webservice MCP server: the blocking script pipeline now runs in a worker thread instead of stalling the ASGI event loop for the whole call.
- Fixed `TypeError: '>' not supported between instances of 'NoneType' and 'int'` in `prepare_activities_for_coach.py` and `analyze_week.py` when intervals.icu returns activities with `icu_training_load: null`, missing `moving_time`, `start_date_local`, or zone-time entries without `secs`.
- Fixed recurring `400 Bad Request: Missing session ID` responses on `/mcp` by running the Streamable HTTP transport in stateless mode (`MCP_STATELESS_HTTP`, default `true`); MCP sessions were kept in memory per instance and were lost on restarts, slot swaps, and scale-out.

### Added

- Added an overall time budget for `prepare_week_data` (`PREPARE_WEEK_TIMEOUT_SECONDS`, default `180`) and a configurable per-script timeout (`SCRIPT_TIMEOUT_SECONDS`, default `120`), so long-running pipelines return a JSON error instead of a dropped connection.
- Added exception telemetry for failed `prepare_week_data` pipeline steps: subprocess failures and pipeline timeouts are now recorded on the tool span, so they appear correlated under Application Insights "Failures" instead of only as an error trace.

### Changed

- Tightened the tag-based exception in the ride filters (`get_activities.py`, `prepare_activities_for_coach.py`, `analyze_week.py`): tagged activities below the 20-load threshold are now only kept when they carry at least one usable metric (training load, average/normalized power, heart rate, or zone times), so empty placeholder entries no longer reach the coach input.
- Added regression coverage in `tests/test_activity_metric_filtering.py` for the metric-aware ride filter.

## [1.2.6] - 2026-08-20

### Added

- Added a new prompt, `06_consistency.md`, for data-quality checks of athlete completeness and internal consistency.
- Added the new consistency prompt to the MCP registration and prompt loader so it is available like the other library prompts.
- Added the new prompt section to the prompt library documentation in both German and English.
- Added CTL/ATL/Form (TSB) trend context to the data consumed by prompt workflows via `training_load_history`, in addition to current readiness snapshot values.

### Changed

- Updated the prompt library to include the new data-consistency workflow alongside the weekly analysis, planning, fueling, and metrics summary prompts.
- Kept the consistency prompt aligned with the MCP data-fetch pattern by loading data via `prepare_week_data` instead of a manual placeholder.
- Extended the metrics summary prompt to assess whether the athlete's discipline goal fits the current power profile and to highlight the main gap between the current profile and the target discipline demands.
- Extended the metrics summary prompt to include recent CTL/ATL/Form (TSB) history context so readiness interpretation is anchored in short-term trend development, not only current snapshot values.

## [1.2.4] - 2026-08-17

### Changed

- Updated automatic training-plan prompts to derive phase, week type, day constraints, and the authoritative weekly TSS target from the target-week entry in `week_summary.training_plan` instead of the legacy next-week fields.
- Updated German and English prompt-library examples to prohibit falling back to another week's target or using a time target as a replacement for the weekly TSS target.

## [1.2.3] - 2026-08-16

### Added

- Added MCP tool `check_plan_tss` plus the local CLI `scripts/check_plan_tss.py` to validate per-workout TSS against deterministic step-based math and weekly load against a target tolerance.
- Added the tool to the MCP landing-page method list so it is visible on the server homepage.
- Added regression coverage to assert the checker catches mismatched workout TSS and weekly target deviations.

### Changed

- Updated the README usage and script list to include the new TSS-check workflow.

## [1.2.2] - 2026-08-16

### Fixed

- Fixed planned library workouts that omit `workout_doc`/`steps` so the stored library TSS is preserved instead of being dropped from the weekly load total.
- Added regression coverage to ensure a library-backed workout without explicit steps still carries its `icu_training_load` value into the uploaded planned event.

### Added

- Added a new MCP tool, `get_activity_streams_sampled`, to fetch compact, down-sampled activity streams for a single activity without returning the full raw payload.
- Added the matching local entrypoint `scripts/get_activity_streams_sampled.py`, which follows the repo's normal `python scripts/...py` workflow and accepts the same single-activity filters (`--id`, `--streams`, `--max-points`, `--start-time-s`, `--end-time-s`, `--start-distance-m`, `--end-distance-m`).
- Added the `id` field to the compact activity list returned by `scripts/get_latest_activities.py`, so the output can be used directly as the input for the stream-sampling script.
- The new tool supports filtering by `stream_types`, `max_points`, `start_time_s`, `end_time_s`, `start_distance_m`, and `end_distance_m`, which makes it practical to inspect sub-km variations in time, distance, altitude, heart rate, and velocity.
- Documented the tool in both MCP server entry points and the webservice README so the parameters and intended usage are clear to clients.

## [1.2.0] - 2026-08-15

### Added

- Added `library_workout_id` to MCP workout-library results and week-plan uploads so the agent can select a tagged library workout and copy its stored structure to the calendar.
- Added a deterministic workflow to the concrete planning prompts that queries the workout library once per plan after deriving all required tags, validates exact tag suitability, and falls back to generated workout steps when no match exists.

### Changed

- Updated manual and automatic planning prompts to calculate TSS consistently from generated workout steps, selected library workout TSS, and anchored planned workouts.
- Added final planning self-checks for per-workout TSS consistency, manual duration limits, and automatic weekly load targets within ±10% unless constraints or fatigue justify a deviation.
- Synchronized the executable planning prompts and all German/English examples in `docs/prompt_library.md`, while keeping workout-library orchestration out of the system prompts.

### Removed

- Removed the unsupported shared workout library script and MCP tool because intervals.icu does not expose shared folder workouts through its public API.
- Removed the corresponding Foundry agent tool registration, prompts, deployment configuration, and documentation.

## [1.1.0] - 2026-08-10

### Added

- Added top-level `training_load_history` to coach input payloads with target load, actual Ride load, and achievement percentage for the last four completed calendar weeks.
- Added server-side weekly load aggregation through the intervals.icu athlete-summary API, without relying on historical local exports.

### Changed

- Updated weekly analysis and automatic planning guidance to use the four-week load history as secondary context, identify repeated target deviations, and never compensate for missed historical load.

## [1.0.1] - 2026-08-03

### Changed

- Updated `scripts/get_metrics.py` to normalize athlete weight to kilograms (kg) when intervals.icu reports `weight_pref_lb=true`.
- Updated `scripts/get_metrics.py` to apply the same lbs→kg normalization to `metrics.wellness_trends.weight` values (`current`, `avg_7d`, `avg_prev_7d`).
- Updated `README.md` and `coach-logic/input-schema.md` to document that exported weight values are always in kg.

## [1.0.0] - 2026-08-02

### Added

- Added optional `day_constraints[].max_training_time_hours` export derived from intervals.icu `max_training_time` for constrained days.
- Added regression test `tests/test_week_summary_readiness_fields.py` to enforce that consolidated `coach_input` keeps `ctl`/`atl` under `week_summary` (and not under `metrics`).
- Added regression coverage in `tests/test_training_plan_phase_regressions.py` to ensure NOTE constraints prefer explicit availability over label keyword inference.

### Changed

- Updated `scripts/get_training_plan.py` so day constraints include the per-day training time cap when provided by intervals.icu.
- Fixed day-constraint derivation in `scripts/get_training_plan.py`: for `NOTE` events, explicit `training_availability` (for example `LIMITED`) now takes precedence over keyword-based label classification (for example `Reisetag`/`Abreise`).
- Updated planning docs/prompts to enforce `max_training_time_hours` as a hard daily duration cap on constrained days.
- Updated `README.md` to document the precedence rule for NOTE-based day constraints.
- Removed `metrics.w_prime_wellness` from exported week data (`scripts/get_metrics.py`) and aligned schema/contracts/docs accordingly.
- Moved readiness snapshot fields `ctl` and `atl` from top-level `metrics` to `week_summary` in consolidated `coach_input` payloads (no duplicated values); aligned generation scripts, schema/contracts, notebook, and docs.
- Pinned `mcp[cli]` to `<2` in dependency files to keep compatibility with `from mcp.server.fastmcp import FastMCP` used by the MCP server entrypoints.

## [0.6.9] - 2026-07-24

### Changed

- Updated `scripts/get_metrics.py` so `metrics.w_prime` falls back to `icu_rolling_w_prime` when `icu_w_prime` is missing or `0`.
- Updated `scripts/prepare_activities_for_coach.py` to apply the same fallback for ride-level W' fields (`w_prime_j`, `w_prime_bal_min_j`, `w_prime_usage_pct`) and for W'bal computation.
- Updated `README.md` to document the ride-level W' fallback behavior.

## [0.6.8] - 2026-07-20

### Changed

- Fixed week phase inheritance in the webservice MCP path so next-week planning no longer reuses the previous week's phase when intervals.icu has no active phase for the current week.

## [0.6.7] - 2026-07-19

### Changed

- Updated weekly training-plan target handling so TSS remains the primary goal when present, while time targets act as an upper cap and time-only targets use `weekly_time_target_hours`.
- Clarified the phase summary so boundary-week phases are not inherited into the next week when no active next-week phase exists.

## [0.6.6] - 2026-07-11

### Changed

- Removed `ride_type` from the generated training-plan JSON contract in `prompts/system_prompt.md` and `foundry-agent/agent.yaml`; ride intent is now derived from workout tags downstream.
- Simplified the generated plan contract to require only a non-empty `tags` array; a single tag must now also be emitted as a one-item `tags` list.
- Updated `scripts/fueling_planner.py` to derive the primary fueling ride type from workout tags when `ride_type` is absent, while still honoring legacy payloads that include `ride_type`.
- Updated documentation (`README.md`, `docs/gen_ai_setup_step_by_step.md`, `coach-logic/decision-process.md`) to match the tag-only plan format and the tag-derived ride-type behavior.
- Updated decoupling (aerobic durability) classification to be zone-distribution aware instead of duration/ride-type based: only classifies durability for rides with Z1+Z2 ≥ 80% (full validity); shows `"limited durability signal"` for rides with Z1+Z2 60–80% (marginal endurance); returns `null` for rides with Z1+Z2 < 60% (not applicable).
- Updated `scripts/prepare_activities_for_coach.py` to pass `z1_z2_pct` to `_classify_decoupling()` and use zone distribution instead of duration/ride classification.
- Updated `scripts/analyze_week.py` to filter decoupling values to only include rides with Z1+Z2 ≥ 80% when computing weekly average; shows `"no durability data"` if no eligible rides exist.
- Updated documentation (`README.md`, `coach-logic/interpretation-rules.md`) to reflect zone-based decoupling validity thresholds.
- Added `metrics.ftp_classification` in `scripts/get_metrics.py` based on FTP W/kg, age group, and sex (including `w_per_kg`, `category_range`, `next_category`, and `delta_to_next`).
- Updated week-data contracts and schema models (`src/intervals_icu/week_data_schema.py`, `contracts/week-data/week-data.schema.json`, `contracts/week-data/WeekDataDto.cs`) to include `metrics.ftp_classification` and keep FTP W/kg only inside `ftp_classification.w_per_kg`.
- Updated documentation (`README.md`, `coach-logic/input-schema.md`) to describe FTP W/kg as part of `ftp_classification`.
- Added regression coverage in `tests/test_get_metrics_ftp_classification.py` for FTP classification mapping.

### Added

- Added regression coverage in `tests/test_workout_tag_conventions.py` for tag-based fueling-plan inference, including multi-tag sessions.
- Added upload-plan JSON Schema at `contracts/week-plan/week-plan.schema.json`, covering both accepted input shapes (`[...]` and `{ "week": "...", "workouts": [...] }`) and workout/step fields used by `scripts/upload_plan.py`.
- Added `scripts/validate_plan.py` to validate plan JSON files against `contracts/week-plan/week-plan.schema.json` before running `upload_plan.py`.
- Documented the validation step and new script usage in `README.md`.
- Added MCP tool `validate_week_plan` in both local and webservice MCP servers to validate plan JSON against the upload schema before `upload_week_plan`.
- Added `metrics.vo2max_classification` in `scripts/get_metrics.py` based on VO2Max (ml/kg/min), age group (teen 13–19, adult 20–29, master 30–39, 40–49, grand master 50–59, senior 60+), and sex (male/female). Classification categories: *very poor*, *poor*, *average*, *good*, *very good*, *excellent*. Includes `ml_per_kg_min`, `age_group`, `sex`, `category`, `category_range` (min/max), `next_category`, and `delta_to_next`.
- Updated week-data contracts and schema models (`src/intervals_icu/week_data_schema.py`, `contracts/week-data/week-data.schema.json`, `contracts/week-data/WeekDataDto.cs`) to include `metrics.vo2max_classification`.
- Updated documentation (`README.md`, `coach-logic/input-schema.md`) to describe VO2Max classification.
- Added regression coverage in `tests/test_get_metrics_vo2max_classification.py` for VO2Max classification mapping across all age groups and sex combinations.

## [0.6.5] - 2026-07-05

### Changed

- Updated `prepare_week_data` outputs (local and webservice MCP tools) to merge per-activity fueling details from `fueling_analysis.activities` into each `activities[]` item as nested `fueling`, matched by `date`.
- Removed `fueling_analysis.activities` from consolidated `coach_input` output; kept `fueling_analysis.weekly_summary` and `fueling_analysis.recommendations`.
- Updated local consolidation script `scripts/prepare_week_for_coach.py` to apply the same merge/removal behavior for file-based `coach_input` generation.
- Updated schema models/contracts to reflect the new shape: added `FuelingDetail`, added `activities[].fueling`, and removed `FuelingAnalysis.activities`.
- Updated `scripts/fueling_planner.py` to use `activities[].fueling` (with backward-compatible fallback to legacy `fueling_analysis.activities`).
- Replaced per-segment activity export field `interval_segments` with compact `interval_hr_analysis` in `scripts/prepare_activities_for_coach.py`, including `hr_start_avg`, `hr_end_avg`, `hr_drift_pct`, and `hr_power_decoupling`.
- Added eligibility thresholds for interval HR analysis so only WORK intervals with at least 120 seconds and at least 95% FTP intensity are considered.
- Added optional `lookback_days` parameter (default `7`) to MCP tool `prepare_week_data` in both local and webservice servers.
- Switched activity/fueling preparation windows to a sliding lookback filter (`activity.date >= current_date - timedelta(days=lookback_days)`) in `prepare_activities_for_coach.py` and `fueling_analysis.py` (without changing calendar-week `week_summary` aggregation).
- Updated the week-data contracts and schema models (`src/intervals_icu/week_data_schema.py`, `contracts/week-data/week-data.schema.json`, `contracts/week-data/WeekDataDto.cs`) to use `interval_hr_analysis`.
- Updated documentation (`README.md`, `coach-logic/input-schema.md`) to describe the new interval HR summary fields and their thresholds.
- Updated `notebooks/week_summary.ipynb` to display `interval_hr_analysis` instead of `interval_segments`.

### Fixed

- Fixed notebook loading in `notebooks/week_summary.ipynb` to support both consolidated `coach_input` payloads (dict) and activities-only exports (list), preventing `TypeError: list indices must be integers or slices, not str`.

## [0.6.3] - 2026-06-26

### Changed

- Clarified tag usage rules in `prompts/system_prompt.md` and `foundry-agent/agent.yaml`: workouts may use multiple tags, each tag maps independently to ride intent, and plan outputs must include at least one valid canonical tag.
- Updated coach-logic guidance (`coach-logic/interpretation-rules.md`, `coach-logic/decision-process.md`, `coach-logic/workout-library.md`) to align limiter detection and workout selection with the canonical tag scheme (`<domain>-<level>`).
- Refined documentation in `README.md` and `docs/gen_ai_setup_step_by_step.md` to make tag-driven prompt behavior and practical tag usage clearer for manual and MCP-based workflows.

## [0.6.2] - 2026-06-22

### Added

- Added individually exposed MCP prompt endpoints backed by version-controlled files in `prompts/library/` for single workout analysis, weekly analysis, manual and automatic training-plan generation, fueling analysis, and metrics/wellness summary.
- Added Azure Table Storage persistence for OAuth dynamic client registrations in the webservice, using the existing storage account plus dedicated infrastructure wiring for the client registry table and RBAC assignments.

### Changed

- Updated prompt loading so coach prompts are resolved from `prompts/library/`, including deployment packaging for those prompt assets.
- Updated OAuth client handling so registrations survive app restarts and slot swaps via persistent storage, with application-managed cleanup of entries older than 200 days.

## [0.6.1] - 2026-06-13

### Changed

- Simplified wellness trend export in `scripts/get_metrics.py` to `current`, `avg_7d`, `avg_prev_7d`, and `trend_7d` for weight, resting HR, and HRV.
- Updated `notebooks/week_summary.ipynb` to display the simplified wellness trends in the athlete metrics section.
- Updated `coach-logic/input-schema.md` and `README.md` to document the simplified wellness trend fields.
- Added `docs/prompt_library.md` as a curated prompt library with copy-paste example prompts in German and English.
- Removed `training_availability` from coach-facing weekly plan payloads produced by the webservice MCP server and the file-based consolidation; planning now uses `week_type` + `day_constraints` (ensure the local `scripts/mcp_server.py` consolidation matches this schema as well).

## [0.6.0] - 2026-06-08

### Added

- Added version-controlled Foundry agent package (`foundry-agent/`) including `agent.yaml`, deployment/invocation scripts, requirements, and dedicated documentation.
- Added Foundry infrastructure-as-code (`foundry-agent/infra/main.bicep`, `foundry-agent/infra/main.bicepparam`) for account, project, model deployment, and role assignment setup.
- Added GitHub Actions workflows for Foundry agent deployment and Foundry infrastructure deployment (`.github/workflows/deploy-agent.yml`, `.github/workflows/infra-agent.yml`).
- Added runtime structured inputs for agent behavior and per-request auth forwarding: `discipline`, `response_language`, `intervals_athlete_id`, `intervals_api_key`.
- Added root-level deployment helper scripts (`setup.ps1`, `config.example.ps1`) to centralize local parameter generation and GitHub secret setup.
- Added Chainlit web app for testing the Foundry agent via simple chat application.

### Changed

- Updated `foundry-agent/agent.yaml` prompt behavior for deterministic application flow: no proactive "what next" prompts; final statements unless required input is missing.
- Updated MCP connector configuration in Foundry agent deployment to use the hosted Streamable HTTP endpoint and runtime header templating.
- Updated project documentation (`README.md`, `foundry-agent/README.md`, `webservice/README.md`) to reflect new structure, Foundry workflow, and RBAC requirements.
- Consolidated setup/config flow at repo root and removed legacy `webservice/setup.ps1`.

### Fixed

- Fixed workout-tag convention tests to align with renamed/updated workout library source (`coach-logic/workout-library.md`) and current table-based tag definitions.

## [0.5.1] - 2026-06-07

### Changed

- `metrics.sleep_quality` is now exported as a label (`GREAT`, `GOOD`, `AVG`, `POOR`) instead of the raw intervals.icu scale `1–4`, to avoid misinterpretation by the coach (`scripts/get_metrics.py`).
- `coach-logic/input-schema.md` updated to document the new `sleep_quality` label values.

## [0.5.0] - 2026-06-05

### Changed

- `prompts/system_prompt.md` optimized for clearer MCP-first workflow and more robust coaching outputs.
- Entire `coach-logic/` documentation set was refactored to remove redundancies and improve structure/clarity.
- Coach-logic module naming was standardized and updated in documentation references (`README.md`, `docs/gen_ai_setup_step_by_step.md`) to the new file set:
    - `coaching-principles.md`
    - `interpretation-rules.md`
    - `decision-process.md`
    - `training-zones.md`
    - `input-schema.md`
    - `workout-library.md`

## [0.4.0] - 2026-06-02

### Added

- New local script `scripts/list_workouts.py`: lists workout-library entries with key fields (`folder`, `name`, `duration`, `tss`, `tags`).
- New local script `scripts/list_shared_workouts.py`: lists workouts shared by a selected athlete ID (`--athlete-id`) with key fields (`shared_from`, `folder`, `name`, `duration`, `tss`, `tags`).
- New MCP methods `list_library_workouts` and `list_standard_library_workouts` in both `scripts/mcp_server.py` and `webservice/mcp_server.py`.
- Optional workout-tag filtering arguments for both MCP methods: `tag_prefixes`, `match_mode` (`any`/`all`), `include_untagged`, and `limit`.
- New regression test `tests/test_workout_tag_conventions.py` to validate workout tag format, known prefixes, and required dose suffix coverage.

### Changed

- Root and webservice documentation updated for the new workout scripts and MCP methods, including filter arguments and landing-page method descriptions.
- Webservice deployment wiring extended to propagate `STANDARD_LIBRARY_ATHLETE_ID` end-to-end (`webservice/config*.ps1`, `webservice/setup.ps1`, `webservice/infra/main.bicep`, `webservice/infra/modules/appservice.bicep`, `.github/workflows/infra.yml`).
- `coach-logic/workouts.md` now includes a tag naming hint section to document stable tag prefixes and dose suffixes used by prefix-based workout filters.
- `prompts/system_prompt.md` now documents all MCP coach methods: `prepare_week_data`, `get_latest_activities`, `list_library_workouts`, `list_standard_library_workouts`, and `upload_week_plan`.
- `prompts/system_prompt.md` now states that library workouts can be used as suggestions when their tags match the current goal, limiter, or requested session type.

## [0.3.5] - 2026-06-01

### Added

- Per-interval HR data in `coach_input` export: each activity now contains an `interval_segments` list with `avg_hr`, `max_hr`, `avg_power`, `intensity_pct`, `zone`, `type` (WORK/RECOVERY), and timing fields, fetched from the intervals.icu `/activity/{id}/intervals` endpoint.
- New local script `scripts/get_latest_activities.py`: reads the current `coach_input_{monday}.json` and prints a compact JSON summary (8 fields per activity) matching the output format of the webservice MCP tool `get_latest_activities`. Supports `--limit N` argument.
- `interval_segments` added to `coach-logic/input_schema.md` with full field documentation.

### Changed

- `notebooks/week_summary.ipynb`: new cell added to display the full `interval_segments` table and a WORK-only filtered view per activity.
- `README.md` and `coach-logic/input_schema.md` updated to reflect new fields and new script.
- Schema/project version bumped to `0.3.5`.
- Expanded cycling activity type filters to include `MountainBikeRide` and `GravelRide` (in `get_activities.py`, `prepare_activities_for_coach.py`, `analyze_week.py`, and `wbal_analysis.py`) so tagged MTB/gravel sessions are no longer dropped.
- Expanded `notebooks/week_summary.ipynb` with additional section explanations to improve readability and interpretation across key analysis blocks.
- Added repo-level pre-commit configuration (`.pre-commit-config.yaml`) with `nbstripout`, included tooling in `requirements.txt`, and documented setup in `README.md` to avoid notebook output-only diffs and commits.

## [0.3.4] - 2026-05-27

### Added

- New MCP tool `get_latest_activities(limit=10)` in `webservice/mcp_server.py` that returns a compact, latest-first activity list (`date`, `name`, `duration_hours`, `training_load`, `rpe`, `tags`) to reduce client-side truncation risk in long tool outputs.
- Landing page method list (`/`) now includes `get_latest_activities` alongside `prepare_week_data` and `upload_week_plan`.

### Changed

- Schema/project version bumped to `0.3.4` (source of `schema_version` in consolidated coach input payloads).
- Activity export order changed to newest-first in `scripts/prepare_activities_for_coach.py` so recent rides are visible first in truncated client responses.
- Documentation updated in `README.md` and `webservice/README.md` to reflect the new MCP method and activity ordering behavior.

## [0.3.3] - 2026-05-25

### Added

- `docs/gen_ai_setup_step_by_step.md`: new step-by-step guide for setting up GenAI tools as coach — covers coach logic preparation, MCP server setup (Claude.ai, ChatGPT, Microsoft Copilot Studio), and the typical weekly workflow with example prompts.
- Download link for `coach-logic/` directory as ZIP via download-directory.github.io added to the setup guide.

### Changed

- `README.md`: replaced MCP Server section with a structured "How to Use" section describing three usage options (Bits-and-Bytes, Managed MCP Server, Integrated Web App — coming soon).
- `README.md`: introduction updated to reflect that the project includes a publicly hosted MCP server, ready-to-use system prompts, and a coaching logic library.
- `prompts/system_prompt.md`: added "Date Handling (CRITICAL)" section instructing the model to derive all dates exclusively from `current_date` and `week_starting` in the input JSON, preventing date confusion in ChatGPT and Copilot.

## [0.3.2] - 2026-05-23

### Added

- Weather data section in coach input JSON (`prepare_activities_for_coach.py`): each activity now contains a `weather` object with `average_weather_temp`, `average_feels_like`, and `max_rain` from the intervals.icu weather service; `null` for indoor/GPS-less rides.
- Weather fields documented in `coach-logic/input_schema.md`.

### Improved

- MCP server authentication hardened: improved credential handling in the web service.

## [0.3.1] - 2026-05-20

### Added

- Activity notes (`description` field from intervals.icu) are now included in the coach input JSON and documented in `coach-logic/input_schema.md`.

## [0.3.0] - 2026-05-17

### Added

- MCP web service (`webservice/`) deployable as Azure App Service (Linux, Python 3.12).
- ASGI middleware stack: CORS + per-request credential injection via `X-Intervals-Athlete-Id` / `X-Intervals-Api-Key` headers.
- Azure Bicep infrastructure (`webservice/infra/`) with App Service Web App and deployment slots (`staging`, `dev`).
- GitHub Actions workflows: `infra.yml` (Bicep deploy), `preview.yml` (What-If PR comment), `deploy.yml` (selective zip deploy to slots).
- Renamed MCP tools: `prepare_week_data` (was `prepare_week_for_coach`) and `upload_week_plan` (was `upload_plan`).

## [0.2.0] - 2026-05-11

- First public release of the toolkit.
- Added W'bal (anaerobic work capacity) analysis script (`wbal_analysis.py`).
- Refined coaching prompts and coach-logic documentation.
- Added discipline-specific prompts (climber, criterium, marathon, road race).
- Improved MCP server with additional tools for AI assistant workflows.

## [0.1.0] - 2026-05-08

- Added scripts to fetch activities, athlete metrics, and training plans from intervals.icu.
- Added a weekly analysis workflow based on Joe Friel principles.
- Added a coach export pipeline for activities and planned workouts.
- Added fueling analysis and fueling planner workflows.
- Added a plan upload workflow back to intervals.icu.
- Added MCP server integration for AI assistant workflows.
- Added a Jupyter notebook for interactive weekly training review.
- Added coaching prompts and supporting coaching documentation.
