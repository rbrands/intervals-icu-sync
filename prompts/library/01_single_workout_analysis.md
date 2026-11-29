Analyze the most recent training session and fetch the data from intervals.icu via prepare_week_data.
If current-week data from prepare_week_data is already present in this chat and still relevant, reuse it and do not call prepare_week_data again.

Follow the system prompt's output and language guidance. Write for the athlete:
state findings and their consequences, not restated rules; never echo instructions;
mention data caveats only when they change the assessment. Keep the running
discussion to at most four sentences.

Answer the following questions:
1. What was the training quality (VO2max stimulus, threshold stimulus, base)?
2. How was load management (pacing, heart rate decoupling, W' usage)?
   If the activity has a `dfa_a1_summary`, add the in-ride aerobic reading:
   share of time above DFA a1 = 0.75 (was the easy ride really aerobic?),
   `power_at_0_75` / `hr_at_0_75` and `power_at_0_75_pct_ftp` compared with the
   athlete's Zone 2 ceiling (`metrics.power_zones_pct[1]`, default 75 % FTP),
   and `threshold_windows` as the confidence behind that reading. Treat it as a
   day-form observation, not a zone verdict. If the field is absent, say nothing
   about DFA a1 — hard sessions are not analyzed by design.
3. What does the fueling tell us — carbs per hour relative to intensity?
4. What is the effect of this session on CTL, ATL, and form?
5. What do I take away for the next 48–72 hours (recovery, next session)?
6. Only if the session is a run: tell the athlete how established their running
   was before the session, whether it was easy or hard and why, and how it fits
   their recent running trend. Use `run_status_before`, `is_hard_session`,
   `hard_session_reason`, and `week_summary.running`; skip this point for rides.

Keep the response structured and focused on the essentials.
