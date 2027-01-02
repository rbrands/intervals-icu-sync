# TSS Calculation

How to determine TSS for planned workouts and compare a plan with the weekly
targets. Weekly target rules and exceptions: decision-process.md, Load
Management.

---

## Per Workout

- **Selected library workout** (has `library_workout_id`): copy the TSS
  returned by `list_library_workouts` unchanged. Do not recompute it.
- **Generated ride** (has `steps`): compute from the final steps, never guess:

  TSS = sum over all steps of
        (duration_seconds / 3600) x (power_pct_ftp / 100)^2 x 100

  Round the sum to the nearest integer. A step with `power_pct_ftp` = 0
  contributes 0. Recompute once if steps change.
- **WeightTraining**: `tss` is 0. No power steps, no fueling prescription.

Example: 600 s at 50 %, 2400 s at 70 %, 600 s at 50 %
= 4.17 + 32.67 + 4.17 = 41 TSS.

The TSS stated in `description` must equal the `tss` field. For generated
rides, the uploader recomputes TSS and `duration_minutes` from the steps and
overwrites both, so correct steps matter most.

---

## Weekly Comparison

- Count rides only: Ride, VirtualRide, MountainBikeRide, GravelRide; absent or
  null `activity_type` counts as Ride. Never use combined Ride+Run totals, and
  never add strength or runs to fill a Ride target.
- Current week: completed `week_summary.ride_load` / `ride_time_hours` plus
  planned rides. Next week: planned rides only.
- Ride TSS: within ±10 % of `weekly_load_target`, unless form, ramp, week type,
  or an applicable same-day safety veto requires less.
- Ride hours: `weekly_time_target_hours` is an upper limit.
- `RECOVERY` week: the reduced target is a reference; never add volume to
  reach it.
- Never use today's readiness to reduce a next-week plan.
- No target in the data: do not invent one and skip the comparison.

If the `check_plan_tss` tool is available, use it instead of adding up by hand.
Pass the full weekly target as `load_target` and, for the current week, the
completed Ride TSS as `completed_tss`.
