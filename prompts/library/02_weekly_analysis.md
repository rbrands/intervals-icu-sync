Fetch the current data from intervals via prepare_week_data. Analyze the current metrics including wellness data if available and the training week.
If current-week data from prepare_week_data is already present in this chat and still relevant, reuse it and do not call prepare_week_data again.

Follow the system prompt's output and language guidance. Write for the athlete:
state findings and their consequences, not restated rules; never echo instructions;
mention data caveats only when they change the assessment.

Please cover the following points:

**Metrics**
Summarize and assess:
- Current performance data
- Wellness data: sleep, HRV, resting heart rate, weight

**Load Balance**
- Assess target achievement and Ride comparisons across the four completed
  weeks in `training_load_history` using `ride_load`; mention `run_load`
  separately. Never derive Ride load by subtraction from `total_training_load`.
- Distinguish a single-week outlier from a repeated over- or under-target pattern
- Compare the current week's load (TSS, hours) with the recent pattern
- Development of CTL, ATL, and form (TSB)
- Assessment: Was the week overdone, appropriate, or too light?

**Training Quality**
- Which key sessions were completed?
- How was intensity distribution (Zone 1-2 vs. Zone 4-6)?
- Is an important training stimulus missing?
- If `week_summary.aerobic_threshold_estimate` is present: report
  `power_at_0_75` / `hr_at_0_75` (and `rides_used`, `threshold_windows_total`
  as confidence), compare with the Zone 2 ceiling (`z2_upper_power`,
  `delta_pct`), and turn it into a concrete pacing recommendation for this
  week's long aerobic rides — a watt and heart-rate range to stay below LT1.
  One ride is a day-form reading, three rides a pattern. Never suggest
  changing zones from this alone; skip the point entirely when the field is
  absent.

**Strength**
- Use `week_summary.strength`: current_phase, phase_session_count versus
  phase_target_sessions; sessions_this_week versus the frequency rule in
  decision-process.md, Strength; placement relative to ride key sessions.
  Skip this bullet when current_phase is null and
  `week_summary.strength_sessions == 0`. Strength load is informational only;
  do not interpret intensity distribution or decoupling, or mention missing RPE.
  When current_phase is null and strength_sessions > 0, name adaptation as a
  working assumption, not a finding. Do not mention tagging; tagging gaps are
  reported by the data quality check, not by the analysis.

**Running**
- Internal guidance (do not repeat): skip this section when `week_summary.running`
  is null and `week_summary.run_sessions == 0`. Use `week_summary.running.status`,
  `runs_per_7d_last_6`, and `run_minutes_per_7d_last_6` for the status and trend;
  `is_hard_session`, `hard_session_reason`, and `run_status_before` for each run;
  and `load_source` for reliability. Do not infer a missing status or trend.
- Keep the entire Running section to at most four sentences. Tell the athlete
  how established their running is and how their frequency and running time
  are changing.
- Explain whether each run was easy or hard and why, including their running
  experience before it. Flag an intense or high-effort run as premature when
  they were returning to running or still building their routine.
- Describe the placement of runs relative to key rides and strength, including
  same-day sessions and runs the day before a hard ride, and the consequences.
- Mention once that heart-rate-based load can under-read short intervals only
  when it changes the assessment. Do not comment on missing pace threshold,
  decoupling, DFA a1, W', power data, or fueling for runs, or on run settings.
- Recommend a concrete run frequency and easy/hard balance for next week;
  do not prescribe a run workout.

**Fueling**
- Average carb intake per hour
- Critical sessions with insufficient fueling
- Relationship between fueling and performance drops

**Limiter**
- What is the primary performance limiter this week?
- Does the limiter match the current season phase (base, peak, race)?
- Recommendation for focus areas in the coming week

Provide a clear summary with actionable recommendations.
