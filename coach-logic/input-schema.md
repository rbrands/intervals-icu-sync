# Input Schema

Reference for reading the coach input JSON. Only NON-OBVIOUS fields are
documented — self-explanatory fields (ftp, weight, avg_power, avg_hr,
duration_hours, etc.) are omitted.

How values are INTERPRETED (thresholds, classifications) is in
interpretation-rules.md. This file only explains what a field IS, its
unit, and how it is derived.

---

## Top-Level Structure

schema_version, week_starting, lookback_days, current_date, metrics, week_summary,
training_load_history, activities, fueling_analysis, planned_workouts

- `week_starting` / `current_date` (YYYY-MM-DD) are the ONLY authoritative
dates. Derive all dates from these (see system prompt, Date Handling).

- `lookback_days`: sliding activity/fueling window size used during data
  preparation. `week_summary` remains calendar-week based.

---

## Units & Conventions (CRITICAL)

- Durations: activities → hours; planned steps → minutes; output → seconds.
- Power: always relative to FTP (%).
- Weight in `metrics.weight` and `metrics.wellness_trends.weight.*` is always kilograms (kg).
- Tags override interval detection and automatic classification.
- Planned workouts take precedence over new planning.
- Activities are ordered newest-first.

---

## metrics — non-obvious fields

- `ftp` / `rolling_ftp` / `eftp`: set FTP (W), 42-day rolling estimate,
  and effective FTP from recent rides. Use `ftp` for zones unless told
  otherwise.
- `ftp_eftp_delta_pct`: percentage difference between `ftp` and `eftp`,
  calculated as `((eftp - ftp) / ftp) * 100`. Positive values mean eFTP is
  above FTP. Read together with
  `week_summary.aerobic_threshold_estimate.delta_pct` when both are present
  (see interpretation rules, *Cross-check with FTP vs. eFTP*).
- `ftp_classification`: age- and sex-adjusted FTP category based on FTP
  W/kg, including `w_per_kg`, `category`, `category_range`,
  `next_category`, and `delta_to_next`.
- `w_prime` / `rolling_w_prime`: W' (J) from the current Ride sport
  settings, and intervals.icu's rolling W' estimate. Activity-level
  `w_prime_j` falls back to the rolling estimate when no W' is set.
- `power_zones_pct`: upper bounds of the athlete's configured Ride power
  zones as % FTP, Z1 first (e.g. `[55, 75, 90, 105, 120, 150, 999]`). The
  second entry is the Zone 2 ceiling used by
  `week_summary.aerobic_threshold_estimate`. Null when no zones are set.
- `hrv`: nightly / resting HRV (RMSSD, ms) from wellness data — a recovery
  signal. It is NOT the in-ride DFA a1 reported in
  `activities[].dfa_a1_summary`; the two must never be mixed.
- `rolling_p_max`: rolling max 1-second power (42-day).
- `power_profile.p15s` … `p20min`: best efforts over the last
  `period_days` (42) from normal training, not tests. Any value can be
  sub-maximal when no all-out effort of that duration occurred in the
  window (e.g. `p5min` below FTP). See interpretation rules, *Power profile
  validity*, before using them as capacity evidence.
- `power_profile.curve_slope`: slope of the power-duration curve.
  Less negative (≈ −0.45) = anaerobic/puncheur; more negative (≈ −0.70)
  = aerobic/climber.
- `vo2max_classification.ml_per_kg_min`: VO2Max estimated as
  `16.6 + 8.87 * (p5min watts / weight kg)` (ml/kg/min).
- `vo2max_classification`: age- and sex-adjusted VO2Max category based on VO2Max
  (ml/kg/min), including `ml_per_kg_min`, `age_group`, `sex`, `category`,
  `category_range`, `next_category`, and `delta_to_next`. Age groups:
  teen_13_19, adult_20_29, master_30_39, master_40_49, grand_master_50_59,
  senior_60_plus. Categories: very_poor, poor, average, good, very_good, excellent.
  Additional estimate-quality fields:
  - `p5min_pct_ftp`: `p5min watts / FTP * 100`, rounded to one decimal.
  - `estimate_representative`: `false` below 100% FTP,
    `"likely_understated"` from 100% to below 105%, and `true` at or above
    105%. Thresholds use the unrounded ratio. Null when p5min or FTP is
    missing (also for non-finite inputs or non-positive FTP); the percentage
    is null in those cases too.
  - `power_profile_period_days`: copied from `power_profile.period_days`,
    null when unavailable.
  When `estimate_representative` is not exactly `true` (including null or
  absent), do not use the VO2Max value or category as evidence of a VO2max
  limiter or a performance trend. Say once that a maximal 5-minute effort
  is missing. See interpretation rules, *Power profile validity*.
- `sleep_secs`: SECONDS (÷3600 for hours).
- `sleep_quality`: one of `GREAT`, `GOOD`, `AVG`, `POOR` (mapped from intervals.icu scale 1–4; GREAT = best).
- `lthr` / `max_hr`: CYCLING lactate threshold heart rate and max heart
  rate (bpm), as stored with the latest ride that has a rolling FTP. They
  apply to rides only. Run heart rate must be judged against
  `metrics.run.lthr` (and `metrics.run.max_hr`), never against these
  top-level values.
- `run`: the athlete's Run sport settings in intervals.icu (valid for `Run`,
  `TrailRun`, and `VirtualRun`). Null when the athlete has no Run settings
  entry; each field is null when the value is not set.
  - `lthr`: run threshold heart rate (bpm). This is the reference for run
    heart rate (`activities[].avg_hr` / `max_hr` of run types).
  - `max_hr`: run max heart rate (bpm).
  - `hr_zones_bpm`: upper bounds of the configured run heart rate zones in
    bpm, Z1 first (e.g. `[140, 150, 158, 167, 172, 177, 188]`). Null when no
    zones are set.
  - `threshold_pace_per_km`: run threshold pace as a `min:sec` string per
    kilometer (e.g. `"4:10"`). Null when no threshold pace is set; run load
    is then heart-rate based (see `activities[].load_source`, unless a run
    has power data) and `activities[].gap_intensity_pct` is null.
- `wellness_trends`: keys `weight`, `resting_hr`, `hrv`, each with:
  - `current`: latest available value.
  - `avg_7d`: mean of the last 7 days.
  - `avg_prev_7d`: mean of days 8–14 before the latest point.
  - `trend_7d`: `up`, `down`, or `stable` based on `avg_7d` vs `avg_prev_7d`.
- `ctl`/`atl` are intentionally not part of `metrics` in consolidated
  `coach_input`; they are grouped in `week_summary` with form fields.

Activity-level FTP fields are separate from the current athlete Metrics:
`activities[].activity_ftp` is the FTP value stored with the activity, and
`activities[].activity_eftp` is the eFTP intervals.icu estimates from the
best efforts of that single ride. It is a lower-bound estimate: rides
without near-maximal efforts always produce values well below the real FTP,
which is expected and carries no signal. Only a value at or above
`metrics.ftp` is noteworthy (see interpretation rules, *Per-Activity eFTP*).
`activities[].is_hard_session`: computed in code from load relative to CTL, intensity distribution, RPE and strength phase; authoritative.
`activities[].hard_session_reason`: why the session is hard, computed in code
together with `is_hard_session`; null when the session is not hard. Use it as
given and never derive the reason yourself. When several reasons apply, the
first of `intensity`, `rpe`, `load`, `returning_run` is reported.
- `intensity`: the intensity distribution of the session makes it hard
  (intervals, threshold or race-like work).
- `rpe`: the athlete rated the session as hard.
- `load`: the training load of the session is high relative to current
  fitness (a long or heavy session).
- `strength_maximum`: a strength session in the maximum phase.
- `returning_run`: an otherwise easy run that is hard only because the
  athlete is returning to running. A returning runner who runs intervals gets
  `intensity` instead.
`activities[].ctl` / `activities[].atl` / `activities[].form_absolute` are the
fitness, fatigue and form (CTL−ATL) values *after* that activity, as reported
by intervals.icu. Read them in date order to see the CTL/ATL/TSB trajectory;
`week_summary.ctl`/`atl` remain the current (today) snapshot.
`activities[].ctl_delta` / `activities[].atl_delta` /
`activities[].form_absolute_delta` are the current activity's values minus those
of the chronologically previous *exported* activity (the next entry in the
newest-first list). Positive values indicate an increase; negative values a
decrease. Each delta is rounded to one decimal place and is null if either
value is missing or no previous exported activity exists.

---

## week_summary — non-obvious fields

- `total_training_load`, `number_of_activities`, `total_time_hours`, and
  `longest_activity_hours` aggregate Ride and Run activities together; they
  exclude `WeightTraining`.
- `ride_load`, `ride_sessions`, and `ride_time_hours` are Ride totals for
  `Ride`, `VirtualRide`, `MountainBikeRide`, and `GravelRide`.
- `run_load`, `run_sessions`, and `run_time_hours` are Run totals for `Run`,
  `TrailRun`, and `VirtualRun`.
- `strength_load`, `strength_sessions`, and `strength_time_hours` are
  `WeightTraining` totals. Sessions count even when load is null or zero;
  null load contributes zero to sums and remains null on activity rows.
- `vo2_sessions`, `threshold_sessions`, `endurance_sessions`, decoupling
  fields, `aerobic_threshold_estimate`, `days_since_last_hiit`, and
  `days_since_last_polarized` remain scoped to
  ride training analysis; WeightTraining activities do not contribute.
- `ctl` / `atl`: current fitness/fatigue snapshot copied from daily metrics to
  keep readiness (`ctl`, `atl`, `form_*`) together in one section.
- `form_absolute` / `form_pct` / `form_zone`: CTL−ATL, its ratio, the zone
  label (thresholds in interpretation-rules.md).
- `training_readiness`: explainable readiness for today's or the next session,
  derived from form, hard-session recency, HRV, resting HR, and sleep. It contains
  `status` (`green`, `yellow`, `red`, or `unknown`), numeric `score`, `confidence`,
  `recommendation`, `reasons`, `safety_vetoes`, and per-domain `signals` with
  `name`, `status`, `contribution`, and `reason`. Missing domains lower confidence
  but do not count negatively. Weight trend is context only and is not scored.
- `days_since_last_hiit`: integer number of calendar days since the last ride
  whose `training_distribution` is `HIIT`. `0` means the athlete had a HIIT
  session today.
- `days_since_last_polarized`: integer number of calendar days since the last
  ride whose `training_distribution` is `HIIT` or `Polarized`.
- `days_since_last_hard_session`: integer number of calendar days since the
  last activity with `is_hard_session: true`. All three recency fields are
  computed from the whole exported lookback window relative to `current_date`,
  not only from the current ISO week.
- `running`: compact summary of the athlete's running routine, derived in
  code from an internal run history (`Run`, `TrailRun`, `VirtualRun`). The raw
  history is not exported. Null when the athlete has not run recently; the
  key is missing when the run history is unavailable.
  - `status`: computed in code; use it as given and never derive it from the
    activity list.
    - `established`: the athlete runs regularly, week after week.
    - `building`: the athlete has started running again and has a few recent
      weeks with runs, but no stable routine yet.
    - `returning`: the athlete is just starting to run again after a break, or
      runs only sporadically. The legs are not yet used to running.
  - `status_reason`: short sentence explaining the status.
  - `days_since_last_run`: calendar days since the most recent run.
  - `runs_per_7d_last_6`: number of runs in each of the last six rolling
    7-day periods, oldest first, the most recent period last. These are not
    ISO weeks.
  - `run_minutes_per_7d_last_6`: run minutes in the same periods and order.
  - `longest_run_minutes_last_28d`: longest run of the last 28 days in
    minutes; null when there is none.
- `strength`: compact summary derived from internal completed strength history
  and the per-sport totals in this object. The raw history is not exported.
  - `current_phase`: phase (`adaptation`, `transition`, `maximum`, or
    `maintenance`) of the most recent resolved strength session, including
    inference; null when no recent resolved session is available.
  - `phase_started`: date of the oldest session in the current consecutive
    phase run; null when the phase is unset or reset.
  - `phase_session_count`: number of resolved sessions in the current phase
    run, including `inferred` sessions. Only `none` rows are skipped; a
    different phase or a gap of at least 21 days between sessions ends the run.
  - `phase_target_sessions`: phase target from the strength taxonomy: `4-6`,
    `2-3`, `8-12`, or `ongoing`; null when there is no current phase.
  - `phase_min_sessions` / `phase_max_sessions`: integer bounds of
    `phase_target_sessions` for `current_phase` (adaptation 4/6, transition
    2/3, maximum 8/12); both null for `maintenance` or an unset phase.
  - `phase_overdue`: true only when the count exceeds the phase maximum
    (6 adaptation, 3 transition, 12 maximum). False for maintenance or an
    unset phase.
  - `phase_current_week`: deterministic strength phase for all strength
    sessions of the current ISO week, computed from the session run before
    this Monday and the cycling phase in `training_plan[].phase` of this week.
  - `phase_next_week`: deterministic phase for next week, computed from the
    run including this week's completed sessions plus planned WeightTraining
    events later this week, and next week's cycling phase.
  - `recommended_sessions_current_week` / `recommended_sessions_next_week`:
    default strength session count for that week: 1 for `maintenance` and
    `beginner_build`, otherwise 2.
  - `phase_reason_current_week` / `phase_reason_next_week`: short code for the
    phase decision: `continue`, `advance_min_reached` (minimum reached:
    adaptation 4, transition 2, maximum 8), `no_history`, `gap_reset` (last
    session at least 21 days before the week start), `build_guard`
    (Build/Peak after a completed adaptation run: maintenance), or
    `beginner_build` (Build/Peak without a completed adaptation run:
    adaptation, 1 session).
  - `sessions_this_week`: current-week count copied from `strength_sessions`.
  - `days_since_last_strength`: calendar days since the most recent completed
    strength session; null when history is empty or no date is available.
  - `last_session_tags`: canonical strength tags for the most recent completed
    strength session; an empty list when that session has no resolved phase tag.
  - `weekly_strength_load`: current-week load copied from `strength_load`.
  - `sessions_per_week_last_4`: four integer counts of all completed
    WeightTraining sessions, tagged or not, in the last four completed ISO
    weeks, oldest first and aligned with `training_load_history` weeks.
  - `untagged_sessions_last_16_weeks`: number of unresolved sessions in the
    internal history (16 weeks by default). Only `phase_source: "none"` counts,
    not inferred sessions.
  - `inferred_sessions_last_16_weeks`: number of sessions whose phase was
    inferred from a recent earlier activity- or plan-resolved session.
  - `tagging_reminder_needed`: true only when the current or previous ISO
    week contains completed strength sessions with source `none` or `inferred`
    and no planned
    WeightTraining event existed in that same week (even an untagged planned
    event suppresses it). False otherwise. This flag is surfaced by the data
    quality check (`check_athlete_data`, area `strength_untagged`), not by
    the coach.
  - Phase state resets when `days_since_last_strength` is at least 21: phase
    becomes null, count becomes zero, and `phase_started` becomes null.
  - Internal `phase_source` resolution: canonical activity tags (`activity`)
    win, then same-date planned WORKOUT tags (`planned`), then nearest-date
    planned WeightTraining tags in the same ISO year/week (`planned_week`).
    Equal-distance ties prefer the earlier date; never cross a Monday/Sunday
    boundary for planned-event matching. Next, inherit the phase of the most
    recent earlier session resolved by `activity`, `planned`, or `planned_week`
    if the gap is less than 21 days (`inferred`). Inferred sessions do not
    become new inference anchors. Before the first resolved session or after
    a gap of at least 21 days, tags are empty and source is `none`. Legacy
    `strength` tags are ignored; the raw history is not exported.
  - The coach never mentions tagging in plans or analyses; tagging gaps are
    reported by the data quality check. For analysis with `current_phase`
    null and `strength_sessions > 0`, describe adaptation as a working
    assumption, not a finding, inside the Strength bullet. Never mention
    missing RPE.
- `aerobic_threshold_estimate`: week-level aggregate of the per-ride
  `dfa_a1_summary` entries (see activities). Present ONLY when at least one
  valid ride in the lookback actually crossed DFA a1 = 0.75 (i.e. has a
  `power_at_0_75`); omitted otherwise — valid but entirely easy rides keep
  their per-ride summary but produce no week estimate. No multi-week trend
  is provided — the focus is the current lookback.
  - `rides_used`: number of rides the estimate is based on (1 = a single
    day's reading, 3 = a pattern).
  - `threshold_windows_total`: sum of `threshold_windows` over those rides —
    the total evidence behind the estimate.
  - `power_at_0_75` / `hr_at_0_75`: power (W) and HR (bpm) at which DFA a1
    ≈ 0.75, averaged across the rides and weighted by each ride's
    `threshold_windows` (a ride with many threshold windows dominates one
    that barely touched the band) — the current aerobic threshold (LT1/VT1)
    estimate.
  - `z2_upper_power` / `z2_upper_source`: the athlete's configured Zone 2
    ceiling in watts (`athlete_zones` = from `metrics.power_zones_pct`,
    `ftp_75pct` = fallback to 75 % FTP when no zones are set).
  - `delta_pct`: `(power_at_0_75 − z2_upper_power) / z2_upper_power × 100`.
    Negative = LT1 estimate below the Z2 ceiling (interpretation in
    interpretation-rules.md).
- `training_plan`: optional entries for the current and next week. An entry may
  contain a phase, weekly targets, and/or day constraints; a phase is not
  required for targets or constraints to be present.
- `training_plan[].week`: Monday of the represented ISO week (YYYY-MM-DD).
- `training_plan[].phase`: label of the active intervals.icu `PLAN` phase
  (or set by the athlete). Optional; it is supplied by the plan, not
  inferred from the week type or targets.
- `training_plan[].weekly_load_target` / `weekly_time_target_hours`: weekly
  Ride targets in TSS and hours. They are independent and may both be present;
  use the time target as an upper limit, not as a conversion from TSS.
- `training_plan[].week_type` / `week_note`: week classification
  (`NORMAL`, `RECOVERY`, `RACE`) and its note, when present. This is separate
  from the training phase.
- `training_plan[].day_constraints`: date-specific availability or time
  limits. Each entry includes `date`, `type`, `training_allowed`, and may
  include `max_training_time_hours` and source details.

---

## training_load_history

- Top-level array containing the last four completed ISO calendar weeks, oldest first.
- `weekly_load_target`: Ride load target from the intervals.icu TARGET event;
  null when no target exists for that week.
- `ride_load`: Ride training load from the intervals.icu athlete summary;
  zero when the week has no Ride load.
- `total_training_load`: `ride_load + run_load`, excluding strength and other
  sports, like `week_summary.total_training_load`. Null if Ride load or run
  history is unavailable; do not infer Ride load by subtraction.
- `achievement_pct`: `ride_load / weekly_load_target * 100`, rounded
  to one decimal; null when no positive target exists. Target and achievement
  are Ride-only: runs never count toward the weekly target.
- `run_load` / `run_sessions` / `run_time_hours`: training load, number, and
  duration in hours of the runs (`Run`, `TrailRun`, `VirtualRun`) in that ISO
  week; `0` / `0` / `0.0` when the week has no run. They are reported next to
  the Ride values and included in `total_training_load` but not
  `achievement_pct`. The keys are missing when the run history is unavailable.
- `ctl` / `atl`: last available daily fitness and fatigue values in the week.
  They include all sports (rides, runs, and other activities with training
  load), including strength and sports excluded from `total_training_load`.
- `form_absolute` / `form_pct` / `form_percent_display`: form values calculated
  identically to `week_summary`: `ctl - atl`, `(ctl - atl) / ctl`, and the
  percentage display value. They are null when the underlying wellness data is
  unavailable.
- The current, incomplete week is intentionally excluded because its load and
  target are already available in `week_summary`.

---

## activities — non-obvious fields

- `id` identifies the activity in intervals.icu; `type` contains the source
  activity type (for example `Ride`, `Run`, or `VirtualRide`).
- `Swim` activities are included in `activities[]` with basic, sport-neutral
  fields; ride-specific `training_distribution` is not set. They are not
  included in the ride/run weekly activity totals or ride-only fueling
  analysis. Intervals.icu's all-sport `ctl` / `atl` values may still reflect
  their training load, and generic per-activity annotations based on RPE or
  training load may still apply.
- `WeightTraining` entries carry only `id`, `type`, `date`, `name`,
  `duration_hours`, `training_load`, CTL/ATL/form and their deltas, `rpe`,
  `tags`, and `notes`, plus strength metadata added during consolidation:
  - `strength_phase`: the resolved phase, including inference, or null.
  - `strength_phase_source`: `activity`, `planned`, `planned_week`, `inferred`,
    or `none`. Original activity `tags` remain unchanged.
  - `strength_tagging_reminder_needed`: true for `none` or `inferred` sessions
    with no planned WeightTraining event in their ISO week. The data quality
    check additionally restricts reminders to the current/previous ISO week
    and requires the summary's `tagging_reminder_needed` flag. For `inferred`,
    it says "counted as <phase> - tag the session if it was a different phase";
    for `none`, it suggests `strength-<current_phase>` or `strength-adaptation`
    when the current phase is null. Only exported activities can be listed;
    no extra history rows are exported to extend the activity window.
- `notes`: free-text athlete description; qualitative context (effort,
  conditions, how legs felt); null if unset.
- `weather`: null for indoor rides (no GPS). `max_rain` > 0 = wet.
- Run-only fields: present ONLY on `Run`, `TrailRun`, and `VirtualRun`
  activities; rides and `WeightTraining` never carry these keys. All values
  are precomputed (do not convert units or derive pace yourself), and each is
  null when intervals.icu supplies no usable source value.
  - `distance_km`: distance in kilometers (two decimals).
  - `elevation_gain_m`: total ascent in whole meters.
  - `avg_pace_per_km`: average pace as a `min:sec` string per kilometer, for
    example `"5:32"` = 5 min 32 s per km. A smaller value is a faster pace.
  - `gap_per_km`: grade adjusted pace (GAP) in the same `min:sec` per km
    format: the flat-equivalent pace after correcting for climbs and
    descents. Null when intervals.icu reports no GAP; it is never filled
    with the plain pace.
  - `threshold_pace_per_km`: the athlete's run threshold pace valid for that
    activity, same `min:sec` per km format.
  - `gap_intensity_pct`: GAP speed (plain pace speed when `gap_per_km` is
    null) as a percentage of the threshold pace speed, for example `82.5`;
    100 = threshold pace. It is relative to the run threshold pace only and
    is NOT comparable to the cycling intensity factor or to % FTP. Null when
    no threshold pace is set.
  - `load_source`: which intervals.icu load model produced `training_load`:
    `"pace"`, `"hr"`, or `"power"`. `"hr"` = load estimated from heart rate,
    which is less precise for intervals. Null when the source cannot be
    determined.
  - `run_status_before`: the running status the athlete had going into this
    run (`established`, `building`, or `returning`; same meaning as
    `week_summary.running.status`), computed in code. A run started as
    `returning` is hard for the legs even when it was slow and short.
- `w_prime_bal_drop_j`: max W'bal depletion during the activity (J).
- `w_prime_bal_min_j`: lowest W'bal reached (= w_prime_j − drop).
- `w_prime_usage_pct`: drop as % of W'.
- `wbal_summary`: present ONLY for high-intensity activities (z5_plus_pct
  ≥ 8, an interval ≥ 105% FTP for ≥ 2 min, a `vo2max-*` or
  `race-specific-*` tag, or activity type Race); null otherwise.
  Key field: `wbal_min_j` = lowest W'bal reached.
- `power_curve`: best mean-maximal power per duration; null if no power.
  p3m ≈ VO2max proxy, p5m = gold-standard VO2max effort, p20m ≈ FTP proxy.
- `decoupling`: aerobic decoupling in %, calculated only for activities with
  power data. The field is omitted for activities without power data,
  including HR-only runs.
- `decoupling_label`: classification of `decoupling`; omitted together with
  `decoupling` when power data is unavailable, and null when the ride does
  not meet the decoupling validity conditions.
- `interval_hr_analysis`: compact WORK-interval HR durability summary;
  omitted when power data is unavailable or no suitable structured intervals
  are available.
  Suitable means: WORK intervals with at least 120 seconds duration and at
  least 95% FTP intensity.
  - `hr_start_avg`: avg HR of first half of WORK intervals.
  - `hr_end_avg`: avg HR of second half of WORK intervals.
  - `hr_drift_pct`: HR drift from first to second half in %.
  - `hr_power_decoupling`: HR drift (%) minus power drop (%) across WORK reps.
- `dfa_a1_summary`: in-ride DFA alpha 1 analysis of the recorded R-R
  intervals (`hrv` stream, requires HRV logging on the head unit and a chest
  strap). Present ONLY for rides that were ridden as aerobic sessions:
  ≥ 60 min, HR data, not a race, no `lactate-threshold-*` / `vo2max-*` /
  `race-specific-*` tag, and aerobic intent established either by a
  canonical `aerobic-threshold-*` / `recovery-*` tag (tags override the
  automatic classification — outdoor terrain often pushes an easy ride's
  power distribution into Z3/Z4) or by `training_distribution` `Base` or
  `Pyramidal`; at most the three newest such rides per export. Threshold workouts,
  HIIT and fast group rides are deliberately NOT analyzed, so a
  `dfa_a1_summary` never describes an intentionally hard ride. The key is
  omitted entirely when the ride has no `hrv` stream or fails this gate.
  This is NOT the nightly `metrics.hrv`.
  - `valid`: false when the data failed the quality gate; `reason` then says
    why (coverage < 50 %, artifact rate > 10 %, too few valid windows) and
    all other fields are absent. Use this to flag strap/contact problems.
  - `artifact_pct` / `coverage_pct`: share of rejected beats (> 20 % jump to
    the previous interval) and share of ride seconds with R-R data.
  - `windows_total` / `windows_valid`: 120-second analysis windows (30 s
    step) and those kept after the first 10 minutes with ≤ 5 % artifacts.
  - `avg`: mean DFA a1 over valid windows (dimensionless, ~0.3–1.5; falls
    with intensity).
  - `time_above_0_75_pct` / `time_below_0_5_pct`: share of valid windows
    above the aerobic-threshold marker 0.75 and below the 0.5 marker.
  - `power_at_0_75` / `hr_at_0_75` / `threshold_windows`: mean power and HR
    of the windows with DFA a1 in 0.65–0.85 (today's LT1 estimate for this
    ride) and how many windows supported it (≥ 3 required; null otherwise).
  - `power_at_0_75_pct_ftp`: `power_at_0_75` as % of `activity_ftp` (the FTP
    valid on that day), e.g. `73.6`. Compare directly with the athlete's Zone
    2 ceiling in % FTP (`metrics.power_zones_pct[1]`, default 75) — this is
    the per-ride counterpart of `week_summary.aerobic_threshold_estimate.delta_pct`.
    Null when no crossing or no activity FTP.
  - In-ride durability is NOT derived from DFA a1; use `decoupling` /
    `decoupling_label` for that.

---

## fueling_analysis — non-obvious fields

- `fueling_analysis` now carries aggregate week-level outputs only
  (`weekly_summary`, `recommendations`).
- Fueling fields exist for rides only. Runs (`Run`, `TrailRun`, `VirtualRun`)
  and `WeightTraining` carry no `activities[].fueling` block and are not part
  of `fueling_analysis.weekly_summary` (averages, long-ride and underfueled
  counts), the recommendations, or `week_summary.fueling_form_analysis`. The
  raw `carbs_used_g` / `carbs_ingested_g` values may still appear on a run but
  are not assessed.
- Per-activity fueling details are nested under `activities[].fueling`.
  - `carbs_classification`: classification of absolute intake rate
    (`carbs_per_hour`).
  - `ratio_classification`: classification of intake adequacy relative to
    estimated carbohydrate use (`fueling_ratio`).
  - `fueling_ratio`: carbs_ingested / carbs_used (classification thresholds
    in interpretation-rules.md).
  - `flags`: may indicate underfueling or other issues.

---

## planned_workouts — non-obvious fields

- `steps[].duration_min`: MINUTES (note the unit difference vs activities
  in hours and output in seconds).
- Planned workouts must be considered BEFORE adding or modifying sessions.
- `current_week.race_events[]` and `next_week.race_events[]`: intervals.icu
  race calendar events. `priority` preserves the source category (`RACE_A`,
  `RACE_B`, or `RACE_C`). Treat these as fixed events, not planned workouts.
