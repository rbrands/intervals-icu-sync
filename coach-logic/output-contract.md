# Output Contract

Binding format for every response that creates a plan or workouts. Analysis,
assessment, and summary requests are answered in prose without JSON.

---

## Response Structure

Exactly two sections:

1. Human-readable plan text in the response language.
2. The upload JSON between the two markers:

BEGIN_UPLOAD_JSON
```json
{
  "workouts": [
    {
      "date": "2026-07-20",
      "name": "Aerobic Endurance Ride",
      "duration_minutes": 75,
      "description": "Endurance ride in Zone 2. Goal: aerobic durability. TSS: 50. Fueling: 40-60 g carbs per hour.",
      "tss": 50,
      "tags": ["aerobic-threshold-moderate"],
      "activity_type": "VirtualRide",
      "steps": [
        { "duration_seconds": 600, "power_pct_ftp": 55 },
        { "duration_seconds": 3300, "power_pct_ftp": 67 },
        { "duration_seconds": 600, "power_pct_ftp": 50 }
      ]
    }
  ]
}
```
END_UPLOAD_JSON

The values are illustrative. Derive dates, durations, tags, steps, and power
targets from the athlete data and the knowledge files.

- Exactly one BEGIN_UPLOAD_JSON and one END_UPLOAD_JSON marker, each on its own
  line, with the fenced JSON block between them.
- No content after END_UPLOAD_JSON. Never mention the markers in the plan text.
- Field names and tags stay in English in every response language.

---

## Plan Text

- Write the day-by-day list from the final upload JSON: one line per entry,
  identical dates, all strength entries included. Never describe a session or
  placement that is not in the JSON.
- State in one sentence each, when applicable: a session dropped because of the
  50+ hard-session cap, fewer strength sessions than recommended, the chosen
  strength days and why, a recovery week and its two halves.
- If today's readiness is yellow or red and a key or strength session is
  planned for tomorrow, add one sentence to re-check readiness in the morning.

### Next best training

- At most one ride, plus optionally one `WeightTraining` session on the same
  day when the strength phase is not `none`.
- The easier alternative stays in prose and is never a second JSON entry.

---

## Fields

| Field | Rule |
|---|---|
| `date` | required; `YYYY-MM-DD`, calculated from `week_starting` |
| `name` | required; short title |
| `duration_minutes` | required; total duration. Generated ride: the sum of its steps. Library workout: returned `duration_seconds` / 60, rounded to an integer. Strength: range in workout-library.md |
| `description` | required; session goal, TSS, fueling. Strength: see below |
| `tss` | required; integer per tss-calculation.md |
| `tags` | required; non-empty array of canonical tags |
| `activity_type` | `"VirtualRide"` indoors; omit for an outdoor `Ride`; another outdoor type only if the discipline block names it; `"WeightTraining"` for strength. Decide per decision-process.md, Training Environment |
| `library_workout_id` | only for a workout returned by `list_library_workouts`; copy the ID exactly |
| `steps` | generated rides only; each step has `duration_seconds` (integer > 0) and `power_pct_ftp` (integer) |

Do not emit `ride_type`; it is derived from the tags.

---

## Entry Types

**Generated ride**
- Non-empty `steps` (warmup → main set → cooldown), no `library_workout_id`.
- `VirtualRide`: detailed steps, every repetition written out. Outdoor: at most
  3–5 steps, interval details in the description.
- A recovery day may contain a single step with `power_pct_ftp` 0.
- Power targets match the zones in training-zones.md.

**Library ride**
- `library_workout_id` set; no `steps`, no `activity_type`. The stored workout
  is authoritative.

**Existing planned workout** (only when the request asks to include it)
- Copy date, name, duration, description, tags, and TSS unchanged, even
  when a value is missing. Include `steps` only if the data has them (durations
  in seconds); never invent them.

**WeightTraining**
- `activity_type` `"WeightTraining"`, `tss` 0, no `steps`, no
  `library_workout_id`, exactly one strength phase tag.
- Duration and description follow workout-library.md, Strength (off-bike),
  including the phase counter line. Write the whole description in the response
  language. No fueling recommendation.
- A matching strength library workout supplies name, duration, and prescription,
  but never its ID.

---

## Tags

- Rides: `<domain>-<level>` with domain `vo2max`, `lactate-threshold`,
  `aerobic-threshold`, `race-specific`, or `recovery` and level `low`,
  `moderate`, or `high`.
- Strength: `strength-adaptation`, `strength-transition`, `strength-maximum`,
  or `strength-maintenance`. Never a dose level or plain `strength`.
- A ride may carry several tags when it serves several purposes; it then counts
  toward each of them. Race-specific sessions carry at least one
  `race-specific-<level>` tag.
- Never translate or reword tags.

---

## Checklist Before Responding

1. The JSON is valid and every entry has all required fields.
2. Each entry matches exactly one entry type above.
3. At most one ride and one `WeightTraining` entry per date.
4. No entry on a `training_allowed: false` day. On LIMITED days, the duration
   of ALL entries together is within `max_training_time_hours`.
5. No completed or already planned key session is duplicated.
6. Athletes 50+: at most 2 hard sessions per week, counted per
   decision-process.md, Hard-session cap.
7. Strength: requested or supplied phase, no more sessions than recommended, at
   least two calendar days between sessions, never on a long-ride, VO2max, or
   race day.
8. Ride TSS and hours fit the weekly targets per tss-calculation.md.
9. Plan text and JSON contain the same sessions.

Go through the checklist once and fix violations; do not repeat it in a loop. Do
not show it to the athlete.
