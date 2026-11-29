Fetch the current data from intervals via prepare_week_data. Check the athlete data for completeness and internal consistency.
This is a data-quality check, not a coaching interpretation — do not give training
recommendations here, only report what is present, missing, or inconsistent
and why it matters for future assessments and plans.
If current-week data from prepare_week_data is already present in this chat and still relevant, reuse it and do not call prepare_week_data again.

If check_athlete_data is available, pass the existing complete JSON as its
athlete_data argument and use its checks and summary as authoritative (eight
areas, plus Run settings for athletes with a run in the last 28 days).
Present the compact report in the requested response language without changing
statuses or thresholds. Do not fetch again solely to run this check.
If the tool is unavailable, apply the manual rules below.

Evaluate each area below. For each one, report a status (`OK`, `Warning`, or
`Missing`) and a one-sentence explanation of the practical impact if it is not
`OK`. Use the exact thresholds given; do not invent your own.

**Season plan / macrocycle**
- `OK` if `week_summary.training_plan` is present and contains an entry for
  the current week.
- `Missing` if `week_summary.training_plan` is absent, empty, or has no current-week entry.
- Impact when `Missing`: no phase, weekly load target, or day constraints are
  available; plan generation falls back to a readiness-based plan without a
  target to work toward.

**FTP consistency**
- Compare `ftp` against `rolling_ftp` and `eftp`.
- Missing or non-positive comparison values produce `Missing`.
- Calculate absolute percentage differences relative to `ftp`.
- `OK` if both differ from `ftp` by less than 10%.
- `Warning` if either differs by 10-20% (inclusive).
- `Missing`/flag as inconsistent if either differs by more than 20%.
- Additionally check `metrics.power_profile.p20min.watts`: if this best
  20-minute power over `period_days` implies a threshold far below `ftp`
  (more than 20% lower after applying a 0.95 factor), note this explicitly,
  but frame it as context (e.g. plausible for sprint/puncheur-type riders who
  did not perform a sustained effort in this window), not as an error.

**W' consistency**
- Compare `w_prime` against `rolling_w_prime`.
- Missing or non-positive comparison values produce `Missing`.
- Calculate the absolute percentage difference relative to `w_prime`.
- `OK` if they differ by less than 10%.
- `Warning` if they differ by 10-20% (inclusive).
- `Missing` with an inconsistent flag if they differ by more than 20%.

**Wellness tracking**
- Check `resting_hr`, `hrv`, and `sleep_secs`.
- `OK` if at least one of these three is non-null.
- `Missing` if all three are null.
- Impact when `Missing`: form/readiness assessments cannot use recovery
  signals and rely on training load metrics (CTL/ATL/TSB) alone.

**Recent activity density**
- Count entries in `activities` within the `lookback_days` window.
- Include dates from `current_date - lookback_days` through `current_date`,
  including both boundaries; exclude future activities.
- `OK` if 3 or more activities are present.
- `Warning` if 1-2 activities are present.
- `Missing` if 0 activities are present.
- Impact when `Warning` or `Missing`: recent-load and intensity-distribution
  interpretations are based on very little data and have low confidence.

**Activity feedback tracking**
- In the same lookback window, check `rpe` for rides and runs and
  `carbs_ingested_g` for rides only. Runs (`Run`, `TrailRun`, `VirtualRun`)
  are excluded from carbohydrate tracking; both fields are optional for
  `WeightTraining`. Report both ratios with their own denominators.
- `OK` if every ride and run has a non-null `rpe` and every ride a non-null
  `carbs_ingested_g`; recorded zero counts. A window with only runs that all
  have RPE, or with only strength activities, is `OK`.
- `Missing` if there are no activities at all, if rides or runs are present
  and none has `rpe`, or if rides are present and none has `carbs_ingested_g`.
- `Warning` otherwise if a value is missing for any applicable activity.
- Impact: subjective exertion and actual fueling cannot be reliably compared with load.
- Fix: "Record RPE for recent rides and runs and carbohydrate intake for rides."

**Load target history**
- Check `weekly_load_target` across all entries in `training_load_history`.
- `OK` if at least one entry has a non-null `weekly_load_target`.
- `Missing` if every entry is null.
- Impact when `Missing`: no historical target-vs-achievement trend is
  available; this is consistent with (and expected alongside) a missing
  season plan above.

**Strength tagging**
- `Warning` (never `Missing`) if `week_summary.strength.tagging_reminder_needed`
  is true: list eligible exported `WeightTraining` activities from the Monday
  of the previous ISO week through `current_date` (date, name, id).
  Exclude activity-/plan-resolved sessions and activities with
  `strength_tagging_reminder_needed: false`. For `strength_phase_source: "none"`
  (or legacy payloads without metadata), suggest `strength-<current_phase>`,
  or `strength-adaptation` when `current_phase` is null.
  For `strength_phase_source: "inferred"`, say "counted as <strength_phase> -
  tag the session if it was a different phase", using the session's phase.
  The activity listing cannot extend beyond the exported activity window.
- `OK` if the flag is false or the strength summary is absent.
- If strength tagging is the suggested fix, use: "Untagged strength sessions
  are counted as the current phase. Tag a session only if it was a different
  phase." For unresolved (`none`) sessions, use: "Tag the session with a
  strength-<phase> tag so it counts toward the phase." Include both instructions
  for mixed findings. This is the only place tagging is mentioned.

**Run settings**
- Report this area ONLY when the athlete has a run (`Run`, `TrailRun`,
  `VirtualRun`) in the last 28 days: an activity in the lookback window, or
  any of the last four values of `week_summary.running.runs_per_7d_last_6`
  above 0. Otherwise omit the area entirely and do not mention running.
- `Warning` (never `Missing`) if `metrics.run` is null or `metrics.run.lthr`
  is null or not positive. Impact: run heart rate zones and run load fall
  back to unsuitable values. Fix: "Set a run threshold heart rate in the
  intervals.icu Run sport settings. Starting point: cycling threshold heart
  rate plus about 5-10 bpm, or the lactate threshold estimate from your
  watch; refine it after a few weeks of regular running."
- `OK` otherwise. If `metrics.run.lthr` equals the cycling `metrics.lthr`,
  stay `OK` and add that identical values usually mean the cycling value was
  copied and that run threshold heart rate is typically a few beats higher.
- A missing `threshold_pace_per_km` is never a warning; do not mention it.

**Summary**
End with one line: overall data completeness as `Good` (all areas `OK`),
`Partial` (only `Warning`/`Missing` areas, no more than two), or `Limited`
(three or more `Warning`/`Missing` areas). Follow this with one sentence on
which single fix would improve the data quality most (e.g. "connecting a
wellness tracker" or "setting up a season plan in intervals.icu").
Prioritize `Missing` over `Warning`, then season plan, wellness, FTP, W',
run settings, activity feedback, activity density, historical targets, and
strength tagging.
If all areas are `OK`, state that no data-quality fix is required. The p20min
context alone does not lower any status or overall completeness.

Keep the response compact: one short line per area, not a full paragraph.
