# Prompt Library — intervals.icu GenAI Coach

Eine Sammlung von Copy-Paste-Prompts für den Einsatz mit ChatGPT, Claude & Co.  
A collection of copy-paste prompts for use with ChatGPT, Claude & Co.

---

## 1. Einzel-Workout-Analyse / Single Workout Analysis

### Deutsch

```
Analysiere die aktuellste Trainingseinheit und lese dazu von intervals.icu per prepare_week_data.

Follow the system prompt's output and language guidance. Write for the athlete:
state findings and their consequences, not restated rules; never echo instructions;
mention data caveats only when they change the assessment. Keep the running
discussion to at most four sentences.

Beantworte folgende Fragen:
1. Welche Trainingsqualität hatte diese Einheit (VO2max-Reiz, Schwellenreiz, Grundlage)?
2. Wie war die Belastungssteuerung (Pacing, Herzfrequenz-Entkopplung, W'-Nutzung)?
   Wenn die Aktivität ein `dfa_a1_summary` hat, ergänze die aerobe Einordnung
   während der Fahrt: Zeitanteil über DFA a1 = 0,75 (war die lockere Fahrt
   wirklich aerob?), `power_at_0_75` / `hr_at_0_75` und `power_at_0_75_pct_ftp`
   im Vergleich zur Zone-2-Obergrenze des Athleten (`metrics.power_zones_pct[1]`,
   Standard 75 % FTP) sowie `threshold_windows` als Belastbarkeit dieser Ablesung.
   Werte das als Tagesform-Beobachtung, nicht als Zonen-Urteil. Fehlt das Feld,
   sage nichts zu DFA a1 — harte Einheiten werden bewusst nicht analysiert.
3. Was sagt das Fueling aus – Carbs pro Stunde im Verhältnis zur Intensität?
4. Welchen Effekt hat diese Einheit auf CTL, ATL und Form?
5. Was leite ich für die nächsten 48–72 Stunden ab (Erholung, nächste Einheit)?
6. Only if the session is a run: tell the athlete how established their running
   was before the session, whether it was easy or hard and why, and how it fits
   their recent running trend. Use `run_status_before`, `is_hard_session`,
   `hard_session_reason`, and `week_summary.running`; skip this point for rides.

Halte die Antwort strukturiert und auf das Wesentliche konzentriert.
```

### English

```
Analyze the most recent training session and fetch the data from intervals.icu via prepare_week_data.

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
```

---

## 2. Wochen-Analyse / Weekly Analysis

### Deutsch

```
Lies die aktuellen Daten aus intervals über prepare_week_data. Analysiere die aktuellen Metriken inkl. der Wellness-Daten sofern vorhanden und die Trainingswoche.

Follow the system prompt's output and language guidance. Write for the athlete:
state findings and their consequences, not restated rules; never echo instructions;
mention data caveats only when they change the assessment.

Bitte decke folgende Punkte ab:

**Metriken**
Bitte fasse zusammen und bewerte:
- aktuelle Leistungsdaten
- Wellnessdaten Schlaf, HRV, Ruhepuls, Gewicht
- Fahrertyp aus `metrics.power_profile` auf Basis der Felder `type`, `type_key`, `heuristic_score`, `type_scores`, `type_method` (heuristische Einordnung; bei knappen Scores Unsicherheit benennen)

Nutze fuer den Fahrertyp diese feste Ausgabevorlage:
`Powerprofil: <type> (<Sicherheitsgrad>, Aehnlichkeit <heuristic_score>). <Kurzinterpretation in 1-2 Saetzen auf Basis von p15s/p30s/p1min/p3min/p5min/p20min und curve_slope>.`

Regel fuer Sicherheitsgrad:
- `hoch` bei `heuristic_score >= 0.45`
- `moderat` bei `heuristic_score >= 0.30` und `< 0.45`
- `niedrig` bei `< 0.30`

**Belastungsbilanz**
- Assess target achievement and Ride comparisons across the four completed
  weeks in `training_load_history` using `ride_load`; mention `run_load`
  separately. Never derive Ride load by subtraction from `total_training_load`.
- Distinguish a single-week outlier from a repeated over- or under-target pattern.
- Compare the current week's load (TSS, hours) with the recent pattern.
- Entwicklung von CTL, ATL und Form (TSB)
- Bewertung: War die Woche zu hoch, angemessen oder zu leicht dosiert?

**Trainingsqualität**
- Welche Schlüsseleinheiten wurden absolviert?
- Wie war die Intensitätsverteilung (Zone 1-2 vs. Zone 4-6)?
- Fehlt ein wichtiger Trainingsreiz?
- Wenn `week_summary.aerobic_threshold_estimate` vorhanden ist: nenne
  `power_at_0_75` / `hr_at_0_75` (sowie `rides_used`, `threshold_windows_total`
  als Belastbarkeit), vergleiche mit der Zone-2-Obergrenze (`z2_upper_power`,
  `delta_pct`) und leite daraus eine konkrete Pacing-Empfehlung für die langen
  aeroben Fahrten dieser Woche ab — einen Watt- und Herzfrequenzbereich, um
  unter LT1 zu bleiben. Eine Fahrt ist eine Tagesform-Ablesung, drei Fahrten
  ein Muster. Schlage daraus allein nie eine Zonenänderung vor; lasse den
  Punkt ganz weg, wenn das Feld fehlt.

**Strength**
- Aus `week_summary.strength`: aktuelle Phase und `phase_session_count` gegen
  `phase_target_sessions`, `sessions_this_week` gegen die Frequenzregel aus
  decision-process.md, Strength, sowie Platzierung relativ zu Schluesseleinheiten.
  Diesen Punkt weglassen, wenn `current_phase` null und
  `week_summary.strength_sessions == 0` ist. Strength-Load ist nur informativ;
  keine Intensitaetsverteilungs-, Decoupling- oder Missing-RPE-Bewertung.
  Bei `current_phase` null und `strength_sessions > 0` adaptation als
  Arbeitsannahme nennen, nicht als Befund. Innerhalb dieses Punkts einen
  neutralen Satz hinzufuegen: Einheiten taggen oder Kraft vom Coach planen
  lassen, damit die Phase verfolgt werden kann. Keine Warnung daraus machen.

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
- Durchschnittliche Carb-Aufnahme pro Stunde
- Kritische Einheiten mit unzureichender Versorgung
- Zusammenhang zwischen Fueling und Leistungseinbrüchen

**Limiter**
- Was ist der primäre Leistungslimiter dieser Woche?
- Passt der Limiter zur aktuellen Saison-Phase (Aufbau, Peak, Wettkampf)?
- Empfehlung für die Schwerpunkte der kommenden Woche

Gib eine klare Zusammenfassung mit Handlungsempfehlungen.
```

### English

```
Fetch the current data from intervals via prepare_week_data. Analyze the current metrics including wellness data if available and the training week.

Follow the system prompt's output and language guidance. Write for the athlete:
state findings and their consequences, not restated rules; never echo instructions;
mention data caveats only when they change the assessment.

Please cover the following points:

**Metrics**
Summarize and assess:
- Current performance data
- Wellness data: sleep, HRV, resting heart rate, weight
- Rider type from `metrics.power_profile` based on `type`, `type_key`, `heuristic_score`, `type_scores`, and `type_method` (heuristic classification; explicitly mention uncertainty when scores are close)

Use this fixed rider-type output template:
`Power profile: <type> (<confidence_level>, similarity <heuristic_score>). <Short interpretation in 1-2 sentences based on p15s/p30s/p1min/p3min/p5min/p20min and curve_slope>.`

Confidence level rule:
- `high` when `heuristic_score >= 0.45`
- `moderate` when `heuristic_score >= 0.30` and `< 0.45`
- `low` when `< 0.30`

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
```

---

## 3. Trainingsplan-Generierung / Training Plan Generation

### 3a. Manuell (Verfügbarkeit selbst eingeben) / Manual (enter availability yourself)

#### Deutsch

```
Hole die aktuellen Daten von intervals.icu per prepare_week_data. Erstelle mir basierend auf der Wochen-Analyse einen Trainingsplan für die kommende Woche.

Rahmenbedingungen:
- Berücksichtige aktuelle Form (TSB) und Ermüdung (ATL)
- Passe die Belastung an den primären Limiter an
- Maximal [X] Stunden Radumfang (Kraft und Laufen ausgeschlossen)
- Verfügbare Tage: [Tage eintragen, z. B. Mo, Mi, Do, Sa, So]
- Geplante Events oder Rennen: [ggf. eintragen]

Planungslogik:
1. Schlüsseleinheiten zuerst platzieren (VO2max, Schwelle, Lange Ausfahrt)
2. TSS strikt nach den Regeln zur TSS-Berechnung aus dem System-Prompt bestimmen:
       bei neu erzeugten Workouts aus den Steps berechnen, bei ausgewählten
       Library-Workouts den Library-TSS und bei verankerten geplanten Workouts den
       dort angegebenen TSS verwenden. Den TSS je Einheit ausweisen.
3. Fueling-Strategie für intensive Einheiten berücksichtigen
4. Regenerationstage explizit einplanen
5. Keine Dopplung bereits absolvierter Schlüsselreize

Strength-Regeln:
- Kraft nach decision-process.md, Strength und workout-library.md, Strength
  (off-bike) planen; week_summary.strength verwenden.
- At most one ride and at most one WeightTraining entry per calendar day.
- Wochen-TSS und Stunden: nur Rad (Ride, VirtualRide, MountainBikeRide,
  GravelRide; fehlender/null activity_type = Ride). LIMITED-Tageslimits:
  Summe ALLER Einheiten; keine Einheit an nicht verfuegbaren Tagen.
- WeightTraining: genau ein kanonischer strength-Phasentag, Dauer und feste
  Beschreibung aus der Phasentabelle, keine Steps oder Library-ID, TSS nur
  informativ (vorgegebener Wert, sonst 0). RPE ist optional.
- Der folgende Library-Lookup und die Step-TSS-Pruefung gelten nur fuer Rad.

Workout-Library (falls `list_library_workouts` verfügbar ist):
1. Zuerst alle Einheiten und ihre vollständigen kanonischen Tags festlegen.
2. `list_library_workouts` genau einmal mit allen unterschiedlichen Tags,
       `match_mode="any"`, `include_untagged=false` und `limit=100` aufrufen.
3. Nur Workouts mit exakt passendem Tag und passender Dosis verwenden. Dauer
       und TSS sind weiche Vergleichswerte; den jeweils ähnlichsten Kandidaten
       bevorzugen. Bei Auswahl die `library_workout_id` unverändert übernehmen und
       keine eigenen Steps erzeugen.
4. Gibt es kein passend getaggtes Workout, die Einheit normal mit Steps und ohne
       `library_workout_id` erzeugen. Die Suche nicht erweitern oder wiederholen.

Format: Tageweise mit Einheit, Dauer, Intensität (Zone), Ziel der Einheit, geschätztem TSS und Fueling-Empfehlung.

Abschließender Selbstcheck vor der Ausgabe:
1. Fuer jede neu erzeugte Radeinheit den TSS aus den finalen `steps` neu berechnen
       und prüfen, dass er mit dem Wert in `description` übereinstimmt.
2. Nur Raddauer gegen die manuell vorgegebenen Stunden pruefen;
       LIMITED-Tageslimits gelten fuer die Summe ALLER Einheiten.
Falls eine Prüfung fehlschlägt, zuerst Steps oder Planzusammenstellung korrigieren und anschließend erneut prüfen.
```

#### English

```
Fetch the current data from intervals.icu via prepare_week_data. Based on the weekly analysis, create a training plan for the coming week.

Constraints:
- Consider current form (TSB) and fatigue (ATL)
- Adjust load to the primary limiter
- Maximum [X] hours Ride volume (strength and running excluded)
- Available days: [enter days, e.g. Mon, Wed, Thu, Sat, Sun]
- Planned events or races: [enter if applicable]

Planning logic:
1. Place key sessions first (VO2max, threshold, long ride)
2. Calculate TSS strictly per the TSS Calculation rules from the system prompt:
       computed from steps for generated workouts, library TSS for selected library
       workouts, and the stated TSS for anchored planned workouts. Show estimated
       TSS per session.
3. Account for fueling strategy for intense sessions
4. Explicitly schedule recovery days
5. Do not duplicate already-completed key stimuli

Strength and guardrails:
- Plan strength per decision-process.md, Strength and the Strength (off-bike)
  library; use week_summary.strength.
- At most one ride and at most one WeightTraining entry per calendar day.
- Weekly TSS and hours compare rides only (Ride, VirtualRide, MountainBikeRide,
  GravelRide; absent or null activity_type = Ride). LIMITED-day caps sum ALL
  entries; no entry on unavailable days.
- WeightTraining: exactly one canonical strength phase tag, phase-table
  duration and fixed description, no steps or library ID, informational tss
  (supplied value, otherwise 0). RPE is optional.
- The following library lookup and step-TSS self-check apply only to rides.

Workout library lookup (when `list_library_workouts` is available):
1. Determine all planned sessions and their full canonical tags first.
2. Call `list_library_workouts` exactly once with all distinct tags,
       `match_mode="any"`, `include_untagged=false`, and `limit=100`.
3. Use a result only when its exact workout tag and dose fit the planned session.
       Treat duration and TSS as soft ranking criteria and prefer the closest
       candidate. Preserve its `library_workout_id` and do not recreate its steps.
4. If there is no matching tagged workout, generate the session normally with
       steps and without `library_workout_id`. Do not broaden or repeat the search.

Format: Day-by-day with session type, duration, intensity (zone), session goal, estimated TSS, and fueling recommendation.

Final self-check before returning output:
1. For every generated ride, recompute TSS from the final `steps` and
       verify it matches the value in `description`.
2. Verify Ride duration against the manually specified Ride hours;
       LIMITED-day caps sum ALL entries, including strength.
If a check fails, correct steps or plan composition first, then re-verify.
```

---

### 3b. Automatisch (Verfügbarkeit und Ziele aus intervals.icu) / Automatic (availability and targets from intervals.icu)

#### Deutsch

```
Hole die aktuellen Daten von intervals.icu per prepare_week_data. Erstelle mir basierend auf der Wochen-Analyse einen Trainingsplan für die kommende Woche.

Entnimm die Planungsgrundlage direkt aus den intervals.icu-Daten. Die Wocheneinträge stehen in `week_summary.training_plan`; verwende den Eintrag, dessen `week` dem Start der Zielwoche entspricht:
- Trainingsphase und Wochentyp: aus `phase` und `week_type` (NORMAL / RECOVERY / RACE) dieses Eintrags. `week_note` berücksichtigen, falls vorhanden.
- Wochenziel: aus `weekly_load_target` (TSS) dieses Eintrags. Niemals ein Ziel erfinden oder auf das Ziel einer anderen Woche zurückfallen.
- Verfügbare Tage: aus `day_constraints` dieses Eintrags – Tage mit `training_allowed: false` entfallen, Tage mit `training_allowed: true` und Typ LIMITED nur für kurze, lockere Einheiten. Falls `max_training_time_hours` gesetzt ist, darf die geplante Dauer an diesem Tag diesen Wert nicht überschreiten.
- Bereits geplante Einheiten: aus den `planned_workouts` der Zielwoche – diese als Ankerpunkte übernehmen, nicht ersetzen
- Berücksichtige aktuelle Form (TSB) und Ermüdung (ATL)
- Verlauf der Trainingsbelastung: `training_load_history` verwenden, um einzelne
       von wiederholten Zielabweichungen zu unterscheiden. Nur als sekundären Kontext
       hinter der aktuellen Trainingsbereitschaft nutzen und versäumte historische
       Belastung niemals zur kommenden Woche addieren.

Planungslogik:
1. Schlüsseleinheiten passend zur Trainingsphase zuerst platzieren (VO2max, Schwelle, Lange Ausfahrt)
2. Radumfang am Wochenziel ausrichten: nur Rad-TSS nach den Regeln zur TSS-Berechnung aus dem System-Prompt summieren (neue Radeinheiten aus Steps, Library-Radeinheiten unveraendert, geplante Radeinheiten wie angegeben). Absolvierte plus geplante Rad-TSS innerhalb ±10 % von `weekly_load_target`, ausser Sicherheit verlangt eine Reduzierung; Radstunden hoechstens `weekly_time_target_hours`, falls vorhanden.
3. Fueling-Strategie für intensive Einheiten berücksichtigen
4. Regenerationstage explizit einplanen
5. Keine Dopplung bereits absolvierter Schlüsselreize

Strength-Regeln:
- Kraft nach decision-process.md, Strength und workout-library.md, Strength
  (off-bike) planen; week_summary.strength verwenden.
- At most one ride and at most one WeightTraining entry per calendar day.
- Wochen-TSS und Stunden: nur Rad (Ride, VirtualRide, MountainBikeRide,
  GravelRide; fehlender/null activity_type = Ride). LIMITED-Tageslimits:
  Summe ALLER Einheiten; keine Einheit an nicht verfuegbaren Tagen.
- WeightTraining: genau ein kanonischer strength-Phasentag, Dauer und feste
  Beschreibung aus der Phasentabelle, keine Steps oder Library-ID, TSS nur
  informativ (vorgegebener Wert, sonst 0). RPE ist optional.
- Der folgende Library-Lookup und die Step-TSS-Pruefung gelten nur fuer Rad.

Workout-Library (falls `list_library_workouts` verfügbar ist):
1. Zuerst alle Einheiten und ihre vollständigen kanonischen Tags festlegen.
2. `list_library_workouts` genau einmal mit allen unterschiedlichen Tags,
       `match_mode="any"`, `include_untagged=false` und `limit=100` aufrufen.
3. Nur Workouts mit exakt passendem Tag und passender Dosis verwenden. Dauer
       und TSS sind weiche Vergleichswerte; den jeweils ähnlichsten Kandidaten
       bevorzugen. Bei Auswahl die `library_workout_id` unverändert übernehmen und
       keine eigenen Steps erzeugen.
4. Gibt es kein passend getaggtes Workout, die Einheit normal mit Steps und ohne
       `library_workout_id` erzeugen. Die Suche nicht erweitern oder wiederholen.

Format: Tageweise mit Einheit, Dauer, Intensität (Zone), Ziel der Einheit, geschätztem TSS und Fueling-Empfehlung.

Abschließender Selbstcheck vor der Ausgabe:
1. Fuer jede neu erzeugte Radeinheit den TSS aus den finalen `steps` neu berechnen
       und prüfen, dass er mit dem Wert in `description` übereinstimmt.
2. Nur Rad-TSS gegen `weekly_load_target` pruefen (±10 %), Radstunden gegen
       `weekly_time_target_hours`; LIMITED-Tageslimits summieren ALLE Einheiten.
Falls eine Prüfung fehlschlägt, zuerst Steps oder Planzusammenstellung korrigieren und anschließend erneut prüfen.
```

#### English

```
Fetch the current data from intervals.icu via prepare_week_data. Based on the weekly analysis, create a training plan for the coming week.

Derive the planning parameters directly from the intervals.icu data. The week entries live in `week_summary.training_plan`; use the entry whose `week` equals the target week start:
- Training phase and week type: from `phase` and `week_type` (NORMAL / RECOVERY / RACE) of that entry. Respect `week_note` when present.
- Weekly target: from `weekly_load_target` (TSS) of that entry. Never invent a target and never fall back to another week's target.
- Available days: from `day_constraints` of that entry — days with `training_allowed: false` are unavailable, days with `training_allowed: true` and type LIMITED only get short, easy sessions. If `max_training_time_hours` is present, planned duration on that day must not exceed this value.
- Already planned sessions: from `planned_workouts` for the target week — treat as anchors, do not replace
- Consider current form (TSB) and fatigue (ATL)
- Recent load pattern: use `training_load_history` to distinguish isolated from
       repeated target deviations. Treat it as secondary context behind current
       readiness and never add missed historical load to the coming week.

Planning logic:
1. Place key sessions matched to the training phase first (VO2max, threshold, long ride)
2. Align Ride volume to the weekly target: use Ride TSS from `weekly_load_target`. For Ride totals, follow the TSS Calculation rules from the system prompt: generated rides from steps, library rides unchanged, anchored rides as stated. Completed plus planned Ride TSS should be within ±10% of the target unless constraints or fatigue justify a safer reduction; Ride hours must not exceed `weekly_time_target_hours` when supplied.
3. Account for fueling strategy for intense sessions
4. Explicitly schedule recovery days
5. Do not duplicate already-completed key stimuli

Strength and guardrails:
- Plan strength per decision-process.md, Strength and the Strength (off-bike)
  library; use week_summary.strength.
- At most one ride and at most one WeightTraining entry per calendar day.
- Weekly TSS and hours compare rides only (Ride, VirtualRide, MountainBikeRide,
  GravelRide; absent or null activity_type = Ride). LIMITED-day caps sum ALL
  entries; no entry on unavailable days.
- WeightTraining: exactly one canonical strength phase tag, phase-table
  duration and fixed description, no steps or library ID, informational tss
  (supplied value, otherwise 0). RPE is optional.
- The following library lookup and step-TSS self-check apply only to rides.

Workout library lookup (when `list_library_workouts` is available):
1. Determine all planned sessions and their full canonical tags first.
2. Call `list_library_workouts` exactly once with all distinct tags,
       `match_mode="any"`, `include_untagged=false`, and `limit=100`.
3. Use a result only when its exact workout tag and dose fit the planned session.
       Treat duration and TSS as soft ranking criteria and prefer the closest
       candidate. Preserve its `library_workout_id` and do not recreate its steps.
4. If there is no matching tagged workout, generate the session normally with
       steps and without `library_workout_id`. Do not broaden or repeat the search.

Format: Day-by-day with session type, duration, intensity (zone), session goal, estimated TSS, and fueling recommendation.

Final self-check before returning output:
1. For every generated ride, recompute TSS from the final `steps` and
       verify it matches the value in `description`.
2. Verify Ride-only TSS against `weekly_load_target` (±10%) and Ride hours
       against `weekly_time_target_hours`; LIMITED-day caps sum ALL entries.
If a check fails, correct steps or plan composition first, then re-verify.
```

---

### 3c. Optionaler Saisonfokus / Optional Seasonal Focus

Diesen Zusatz bei Bedarf an Prompt 3a oder 3b anhängen. Er ergänzt die gewählte Disziplin und ersetzt sie nicht. Wenn Zwift-Rennen das Hauptziel sind, stattdessen die Disziplin `discipline_zwift.md` wählen — sie enthält die Rennfrequenz-Regel, die Erkennung spontaner Rennen und die Start-Simulation.

#### Deutsch

```
Zusätzlicher Saisonfokus: Winter-Rennen, zum Beispiel ein Zwift-Rennen pro Woche.

- Behandle meine im System-Prompt gewählte Disziplin weiterhin als primäres
       Trainingsziel. Dieser Saisonfokus ergänzt ihre Prioritäten und überschreibt
       keine disziplinspezifischen Pflichtreize.
- Plane das Zwift-Rennen als intensive, rennspezifische Einheit ein. Falls es
       nicht in den geplanten Einheiten oder Events enthalten ist, berücksichtige
       es an folgendem Tag: [Tag eintragen].
- Bewerte anhand des tatsächlichen Rennverlaufs, welche Reize es liefert.
       Zähle es als intensive Belastung, aber nicht automatisch als vollständigen
       Ersatz für einen Schwellen- oder VO2max-Reiz.
- Plane standardmäßig keine zusätzliche VO2max- oder rennspezifische harte
       Einheit neben dem Rennen. Füge eine weitere intensive Einheit nur hinzu,
       wenn Disziplin, Trainingsphase, Wochenziel und Erholung sie sinnvoll erlauben.
- Erhalte die zentralen Anforderungen meiner Disziplin, sofern Belastbarkeit,
       Wochenziel und Erholung das zulassen. Beim Climber bleiben insbesondere die
       Schwellen-Einheit und die lange Ausfahrt relevant; quetsche sie nicht in eine
       überladene Woche, sondern begründe nötige Anpassungen.
- Verteile intensive Einheiten mit ausreichender Erholung und beachte die
       Planungsprioritäten aus dem System-Prompt.
```

#### English

```
Additional seasonal focus: winter racing, for example one Zwift race per week.

- Keep the discipline selected in the system prompt as the primary training
       goal. This seasonal focus supplements its priorities and does not override
       discipline-specific key requirements.
- Schedule the Zwift race as an intense, race-specific session. If it is not
       included in the planned workouts or events, schedule it on: [enter day].
- Assess the stimuli it provides from the actual race demands. Count it as an
       intense load, but do not automatically treat it as a complete replacement
       for a threshold or VO2max stimulus.
- By default, do not schedule another hard VO2max or race-specific session in
       addition to the race. Add another intense session only when the discipline,
       training phase, weekly target, and recovery make it appropriate.
- Preserve the key requirements of the selected discipline when training
       capacity, weekly target, and recovery allow. For a Climber, threshold work
       and the long ride remain relevant; do not cram them into an overloaded week,
       and explain any necessary adjustments.
- Space intense sessions to allow adequate recovery and follow the planning
       priorities from the system prompt.
```

## 4. Fueling-Analyse / Fueling Analysis

### Deutsch

```
Hole die aktuellen Daten von intervals.icu per prepare_week_data. Analysiere meine Fueling-Strategie anhand der vorliegenden Trainingsdaten.

Fokus der Analyse:

**Quantität**
- Carbs pro Stunde je Einheit
- Verhältnis Aufnahme zu Verbrauch (Fueling Ratio)
- Einheiten mit kritischer Unterversorgung (< 60g/h bei hoher Intensität)

**Muster**
- Gibt es Einheiten mit auffälligem Leistungsabfall nach 60–90 Minuten?
- Korreliert hohe Herzfrequenz-Entkopplung mit niedrigem Fueling?
- Welche Einheiten liefen trotz geringem Fueling gut – warum?

**Bewertung**
- Ist Fueling ein aktueller Leistungslimiter?
- Wo besteht das größte Verbesserungspotenzial?

**Empfehlung**
- Konkrete Zielvorgaben für Carbs/h nach Intensitätszone
- Praktische Umsetzungstipps für die häufigsten Einheitentypen

Halte die Analyse präzise und handlungsorientiert.
```

### English

```
Fetch the current data from intervals.icu via prepare_week_data. Analyze my fueling strategy based on the retrieved training data.

Analysis focus:

**Quantity**
- Carbs per hour per session
- Intake-to-expenditure ratio (fueling ratio)
- Sessions with critical under-fueling (< 60g/h at high intensity)

**Patterns**
- Are there sessions with a notable performance drop after 60–90 minutes?
- Does high heart rate decoupling correlate with low fueling?
- Which sessions went well despite low fueling — and why?

**Assessment**
- Is fueling a current performance limiter?
- Where is the greatest potential for improvement?

**Recommendation**
- Concrete carb/h targets by intensity zone
- Practical tips for the most common session types

Keep the analysis precise and action-oriented.
```

---

## 5. Metriken & Wellness / Metrics & Wellness Summary

### Deutsch

```
Lies die aktuellen Daten aus intervals über prepare_week_data und fasse die aktuellen Metriken und Wellnessdaten zusammen.

**Leistungsmetriken**
- FTP und eFTP (aktuell und Trend)
- VO2max (aktuell und Trend)
- W' (anaerobe Kapazität)
- CTL (Fitness), ATL (Ermüdung), Form (TSB) – absolut und in %
- Fahrertyp aus `metrics.power_profile` auf Basis der Felder `type`, `type_key`, `heuristic_score`, `type_scores`, `type_method` (heuristische Einordnung; bei knappen Scores Unsicherheit benennen)

Nutze fuer den Fahrertyp diese feste Ausgabevorlage:
`Powerprofil: <type> (<Sicherheitsgrad>, Aehnlichkeit <heuristic_score>). <Kurzinterpretation in 1-2 Saetzen auf Basis von p15s/p30s/p1min/p3min/p5min/p20min und curve_slope>.`

Regel fuer Sicherheitsgrad:
- `hoch` bei `heuristic_score >= 0.45`
- `moderat` bei `heuristic_score >= 0.30` und `< 0.45`
- `niedrig` bei `< 0.30`

Discipline fit:
Vergleiche das aktuelle Powerprofil (Rider Type und w_per_kg across
p15s/p30s/p1min/p3min/p5min/p20min) mit den Prioritäten der Disziplin des
Athleten, wie sie im System-Prompt definiert sind. In 1-2 Sätzen: nenne die
Disziplinanforderung, die das aktuelle Profil bereits gut abdeckt, und nenne
die größte Lücke zwischen dem aktuellen Profil und dem, was die Disziplin am
meisten braucht. Wiederhole nicht den Rider-Type-Absatz darüber; füge nur den
disziplin-spezifischen Vergleich hinzu.

**Wellness**
- HRV: aktueller Wert und Trend (letzte 7 Tage)
- Ruhepuls: aktueller Wert und Trend
- Schlaf: Qualität und Dauer (sofern vorhanden)
- Gewicht: aktuell und Trend

**Bewertung**
- Wie ist der aktuelle Formzustand (fresh / transition / optimal / high risk)?
- Gibt es Auffälligkeiten in den Wellness-Daten, die auf Überbelastung oder mangelnde Erholung hindeuten?
- Empfehlung: Kann die Belastung in der kommenden Woche gesteigert werden, oder ist Erholung prioritär?

Halte die Zusammenfassung kompakt und handlungsorientiert.
```

### English

```
Fetch the current data from intervals via prepare_week_data and summarize the current metrics and wellness data.

**Performance Metrics**
- FTP and eFTP (current value and trend)
- VO2max (current value and trend)
- W' (anaerobic capacity)
- CTL (fitness), ATL (fatigue), form (TSB) — absolute and as %
- Rider type from `metrics.power_profile` based on `type`, `type_key`, `heuristic_score`, `type_scores`, and `type_method` (heuristic classification; explicitly mention uncertainty when scores are close)

Use this fixed rider-type output template:
`Power profile: <type> (<confidence_level>, similarity <heuristic_score>). <Short interpretation in 1-2 sentences based on p15s/p30s/p1min/p3min/p5min/p20min and curve_slope>.`

Confidence level rule:
- `high` when `heuristic_score >= 0.45`
- `moderate` when `heuristic_score >= 0.30` and `< 0.45`
- `low` when `< 0.30`

Discipline fit:
Compare the current power profile (rider type and w_per_kg across
p15s/p30s/p1min/p3min/p5min/p20min) against the priorities of the athlete's
discipline, as defined in the system prompt above). In 1-2
sentences: name the discipline demand the current profile already covers
well, and name the single biggest gap between the current profile and what
the discipline needs most. Do not repeat the rider-type paragraph above; add
only the discipline-specific comparison.


**Wellness**
- HRV: current value and trend (last 7 days)
- Resting heart rate: current value and trend
- Sleep: quality and duration (if available)
- Weight: current value and trend

**Assessment**
- What is the current form state (fresh / transition / optimal / high risk)?
- Are there any anomalies in the wellness data indicating overload or insufficient recovery?
- Recommendation: Can training load be increased next week, or is recovery the priority?

Keep the summary compact and action-oriented.
```

---

## 6. Datenkonsistenz / Data Consistency Check

The deterministic `check_athlete_data` MCP tool is preferred when available.
It accepts an existing JSON string and returns eight checks (nine for athletes
with a run in the last 28 days, who also get the Run settings area) plus a compact
summary without fetching again. The [data-quality rules](../README.md#deterministic-data-quality-check)
define the authoritative thresholds and edge cases for both prompts below.

### Deutsch

```
Lies die aktuellen Daten aus intervals über prepare_week_data. Prüfe die Athletendaten auf Vollständigkeit und interne Konsistenz.
Dies ist ein Datenqualitäts-Check, kein Coaching-Interpretation; gib hier keine Trainingsempfehlungen, sondern nur an, was vorhanden, fehlt oder inkonsistent ist und warum das für spätere Bewertungen und Pläne relevant ist.
Wenn die aktuellen Daten aus prepare_week_data bereits im Chat vorhanden sind und noch relevant sind, verwende sie erneut und rufe prepare_week_data nicht noch einmal auf.

If check_athlete_data is available, pass the existing complete JSON as
athlete_data and present its checks and summary in German without
changing statuses. Otherwise apply the rules below with these clarifications:
missing/non-positive FTP or W' comparisons are Missing; 10-20% includes both
boundaries; >20% is Missing/inconsistent. For the season plan, require a
non-empty `phase` for both the current and next week: `OK` when both are
present, `Warning` when only one is present, and `Missing` when neither is
present; week entries and day constraints alone do not count. Use the inclusive
current_date - lookback_days through current_date window, excluding future activities. Also check activity feedback:
rpe for rides and runs, carbs_ingested_g for rides only (runs are excluded from carbohydrate
tracking; both are optional for strength). OK when every ride and run has non-null rpe and every
ride non-null carbs_ingested_g (zero counts), including windows with only runs that have RPE or
only strength activities; Missing when there are no activities at all, when rides or runs exist
and none has rpe, or when rides exist and none has carbs_ingested_g; Warning for other gaps.
Report both ratios with their own denominators. Missing feedback limits exertion/fueling comparisons.
Strength tagging: Warning (never Missing) when `week_summary.strength.tagging_reminder_needed`
is true; list eligible exported WeightTraining activities of the current and previous ISO week
(date, name, id), excluding activity-/plan-resolved sessions and those with
`strength_tagging_reminder_needed: false`. For source `none` or legacy payloads,
suggest `strength-<current_phase>` (or `strength-adaptation` when the phase is null).
For source `inferred`, say "counted as <strength_phase> - tag the session if it was a
different phase", using the session's phase; OK otherwise. Listings stay within the
exported activity window. Run settings: report this area only when the athlete has a
run (Run, TrailRun, VirtualRun) in the last 28 days (an activity in the lookback window, or
any of the last four values of `week_summary.running.runs_per_7d_last_6` above 0);
Warning (never Missing) when `metrics.run` is null or `metrics.run.lthr` is null or not
positive, OK otherwise; a missing threshold pace is never a warning. Count all reported
areas for the overall result; p20min context does not lower it.
Prioritize Missing before Warning, then season plan, wellness, FTP, W', run settings,
feedback, density, historical targets, strength tagging; no fix is required if everything is OK.

Bewerte jede unten genannte Stelle. Für jede Stelle gib einen Status (`OK`, `Warning` oder `Missing`) und eine ein Satz lange Erklärung an, welche praktische Auswirkung das hat, wenn er nicht `OK` ist. Nutze die genauen Schwellenwerte; erfinde keine eigenen.

**Season plan / macrocycle**
- Prüfe die Einträge für aktuelle und nächste Woche in `week_summary.training_plan`.
- `OK`, wenn für beide Wochen ein nicht-leeres Feld `phase` vorhanden ist; `Warning`, wenn nur eine der beiden Wochen eine Phase hat; `Missing`, wenn keine der beiden Wochen eine Phase hat.
- Einträge, Wochenziele oder Tages-Constraints ohne `phase` belegen keinen Macrocycle.
- Nenne bei `Warning` oder `Missing` ausdrücklich, für welche Woche(n) die Phase fehlt und dass saisonale Phasensteuerung für diese Woche(n) nicht verfügbar ist.

**FTP consistency**
- Vergleiche `ftp` mit `rolling_ftp` und `eftp`.
- `OK`, wenn beide sich von `ftp` um weniger als 10 % unterscheiden.
- `Warning`, wenn sich einer um 10-20 % unterscheidet.
- `Missing`/als inkonsistent markieren, wenn einer sich um mehr als 20 % unterscheidet.
- Prüfe zusätzlich `metrics.power_profile.p20min.watts`: Wenn diese beste 20-Minuten-Leistung über `period_days` auf ein Threshold hindeutet, das deutlich unter `ftp` liegt (mehr als 20 % niedriger nach einem 0,95-Faktor), nenne dies ausdrücklich, aber als Kontext (z. B. plausibel für Sprint-/Puncheur-Typen, die in diesem Fenster keinen ausdauernden Einsatz absolviert haben), nicht als Fehler.

**W' consistency**
- Vergleiche `w_prime` mit `rolling_w_prime`.
- `OK`, wenn sie sich um weniger als 10 % unterscheiden.
- `Warning`, wenn sie sich um 10-20 % unterscheiden.
- Als inkonsistent markieren, wenn sie sich um mehr als 20 % unterscheiden.

**Wellness tracking**
- Prüfe `resting_hr`, `hrv` und `sleep_secs`.
- `OK`, wenn mindestens einer dieser drei Werte nicht null ist.
- `Missing`, wenn alle drei null sind.
- Wirkung bei `Missing`: Form-/Readiness-Bewertungen können keine Erholungssignale nutzen und stützen sich nur auf Trainingslast-Metriken (CTL/ATL/TSB).

**Recent activity density**
- Zähle Einträge in `activities` innerhalb des `lookback_days`-Fensters.
- `OK`, wenn 3 oder mehr Aktivitäten vorhanden sind.
- `Warning`, wenn 1-2 Aktivitäten vorhanden sind.
- `Missing`, wenn 0 Aktivitäten vorhanden sind.
- Wirkung bei `Warning` oder `Missing`: Recent-Load- und Intensitätsverteilungs-Interpretationen basieren auf sehr wenig Daten und haben geringe Sicherheit.

**Load target history**
- Prüfe `weekly_load_target` über alle Einträge in `training_load_history`.
- `OK`, wenn mindestens ein Eintrag einen nicht-null `weekly_load_target` hat.
- `Missing`, wenn alle Einträge null sind.
- Wirkung bei `Missing`: Es gibt keinen historischen Trend von Ziel-vs.-Erreichung; das ist konsistent mit (und erwartet neben) einem fehlenden Saisonplan oben.

**Strength tagging**
- `Warning` (never `Missing`) when `week_summary.strength.tagging_reminder_needed` is true: list eligible exported WeightTraining activities of the current/previous ISO week (date, name, id). Exclude activity-/plan-resolved sessions and those with `strength_tagging_reminder_needed: false`. For source `none` or legacy payloads suggest `strength-<current_phase>` (or `strength-adaptation` when null). For `inferred`, say "counted as <strength_phase> - tag the session if it was a different phase", using the session's phase. Listings stay within the exported activity window.
- `OK`, wenn das Flag false ist oder die Strength-Zusammenfassung fehlt.
- If strength tagging is the suggested fix, use "Untagged strength sessions are counted as the current phase. Tag a session only if it was a different phase." For unresolved (`none`) sessions use "Tag the session with a strength-<phase> tag so it counts toward the phase." Mixed findings include both instructions. Only the data quality check mentions tagging.

**Run settings**
- Diesen Bereich NUR ausgeben, wenn der Athlet in den letzten 28 Tagen gelaufen ist (`Run`, `TrailRun`, `VirtualRun`): eine Aktivität im Lookback-Fenster oder einer der letzten vier Werte von `week_summary.running.runs_per_7d_last_6` größer 0. Sonst den Bereich ganz weglassen und Laufen nicht erwähnen.
- `Warning` (nie `Missing`), wenn `metrics.run` null ist oder `metrics.run.lthr` null oder nicht positiv ist. Wirkung: Lauf-Herzfrequenzzonen und Lauf-Load fallen auf ungeeignete Werte zurück. Maßnahme: "Set a run threshold heart rate in the intervals.icu Run sport settings. Starting point: cycling threshold heart rate plus about 5-10 bpm, or the lactate threshold estimate from your watch; refine it after a few weeks of regular running."
- `OK` sonst. Ist `metrics.run.lthr` gleich dem Rad-Wert `metrics.lthr`, bleibt es `OK` mit dem Hinweis, dass identische Werte meist bedeuten, dass der Rad-Wert kopiert wurde, und dass die Lauf-Schwellenherzfrequenz typischerweise einige Schläge höher liegt.
- Eine fehlende `threshold_pace_per_km` ist nie eine Warnung und wird nicht erwähnt.

**Summary**
Beende mit einer Zeile: Gesamt-Datenvollständigkeit als `Good` (alle Bereiche `OK`), `Partial` (nur `Warning`/`Missing`-Bereiche, höchstens zwei) oder `Limited` (drei oder mehr `Warning`/`Missing`-Bereiche). Danach ein Satz, welche einzelne Maßnahme die Datenqualität am meisten verbessern würde (z. B. „ein Wellness-Tracker anschließen" oder „einen Saisonplan in intervals.icu einrichten").

Halte die Antwort kompakt: eine kurze Zeile pro Bereich, kein ganzer Absatz.
```

### English

```
Fetch the current data from intervals via prepare_week_data. Check the athlete data for completeness and internal consistency.
This is a data-quality check, not a coaching interpretation — do not give training recommendations here, only report what is present, missing, or inconsistent and why it matters for future assessments and plans.
If current-week data from prepare_week_data is already present in this chat and still relevant, reuse it and do not call prepare_week_data again.

If check_athlete_data is available, pass the existing complete JSON as
athlete_data and use its checks and summary without changing statuses (eight
areas, plus Run settings for athletes with a run in the last 28 days).
Otherwise apply the manual rules below.

Evaluate each area below. For each one, report a status (`OK`, `Warning`, or `Missing`) and a one-sentence explanation of the practical impact if it is not `OK`. Use the exact thresholds given; do not invent your own.

**Season plan / macrocycle**
- Check the current- and next-week entries in `week_summary.training_plan`.
- `OK` if both weeks have a non-empty `phase`; `Warning` if only one of the two weeks has a phase; `Missing` if neither week has a phase.
- Entries, weekly targets, or day constraints without a `phase` do not establish a macrocycle.
- For `Warning` or `Missing`, name the week(s) whose phase is absent and state that phase-based seasonal guidance is unavailable for those weeks.

**FTP consistency**
- Compare `ftp` against `rolling_ftp` and `eftp`.
- Use absolute percentage differences relative to `ftp`; missing or
  non-positive comparison values are `Missing`, and 10-20% includes both boundaries.
- `OK` if both differ from `ftp` by less than 10%.
- `Warning` if either differs by 10-20%.
- `Missing`/flag as inconsistent if either differs by more than 20%.
- Additionally check `metrics.power_profile.p20min.watts`: if this best 20-minute power over `period_days` implies a threshold far below `ftp` (more than 20% lower after applying a 0.95 factor), note this explicitly, but frame it as context (e.g. plausible for sprint/puncheur-type riders who did not perform a sustained effort in this window), not as an error.

**W' consistency**
- Compare `w_prime` against `rolling_w_prime`.
- Use absolute percentage differences relative to `w_prime`; missing or
  non-positive values are `Missing`, 10-20% includes both boundaries, and
  more than 20% is `Missing` with an inconsistent flag.
- `OK` if they differ by less than 10%.
- `Warning` if they differ by 10-20%.
- Flag as inconsistent if they differ by more than 20%.

**Wellness tracking**
- Check `resting_hr`, `hrv`, and `sleep_secs`.
- `OK` if at least one of these three is non-null.
- `Missing` if all three are null.
- Impact when `Missing`: form/readiness assessments cannot use recovery signals and rely on training load metrics (CTL/ATL/TSB) alone.

**Recent activity density**
- Count entries in `activities` within the `lookback_days` window.
- Include `current_date - lookback_days` through `current_date`, both
  boundaries inclusive, excluding future activities.
- `OK` if 3 or more activities are present.
- `Warning` if 1-2 activities are present.
- `Missing` if 0 activities are present.
- Impact when `Warning` or `Missing`: recent-load and intensity-distribution interpretations are based on very little data and have low confidence.

**Activity feedback tracking**
- In the same window, check `rpe` for rides and runs and `carbs_ingested_g` for rides only. Runs (`Run`, `TrailRun`, `VirtualRun`) are excluded from carbohydrate tracking; both fields are optional for `WeightTraining`. Report both ratios with their own denominators.
- `OK` if every ride and run has a non-null `rpe` and every ride a non-null `carbs_ingested_g`; zero counts as recorded. A window with only runs that all have RPE, or with only strength activities, is `OK`.
- `Missing` if there are no activities at all, if rides or runs are present and none has `rpe`, or if rides are present and none has `carbs_ingested_g`.
- `Warning` for other gaps.
- Impact: subjective exertion and actual fueling cannot be reliably compared with load.
- Fix: "Record RPE for recent rides and runs and carbohydrate intake for rides."

**Load target history**
- Check `weekly_load_target` across all entries in `training_load_history`.
- `OK` if at least one entry has a non-null `weekly_load_target`.
- `Missing` if every entry is null.
- Impact when `Missing`: no historical target-vs-achievement trend is available; this is consistent with (and expected alongside) a missing season plan above.

**Strength tagging**
- `Warning` (never `Missing`) if `week_summary.strength.tagging_reminder_needed` is true: list eligible exported `WeightTraining` activities of the current/previous ISO week (date, name, id). Exclude activity-/plan-resolved sessions and those with `strength_tagging_reminder_needed: false`. For source `none` or legacy payloads suggest `strength-<current_phase>`, or `strength-adaptation` when `current_phase` is null. For `inferred`, say "counted as <strength_phase> - tag the session if it was a different phase", using the session's phase. Listings stay within the exported activity window.
- `OK` if the flag is false or the strength summary is absent.
- If strength tagging is the suggested fix, use "Untagged strength sessions are counted as the current phase. Tag a session only if it was a different phase." For unresolved (`none`) sessions use "Tag the session with a strength-<phase> tag so it counts toward the phase." Mixed findings include both instructions. This is the only place tagging is mentioned.

**Run settings**
- Report this area ONLY when the athlete has a run (`Run`, `TrailRun`, `VirtualRun`) in the last 28 days: an activity in the lookback window, or any of the last four values of `week_summary.running.runs_per_7d_last_6` above 0. Otherwise omit the area entirely and do not mention running.
- `Warning` (never `Missing`) if `metrics.run` is null or `metrics.run.lthr` is null or not positive. Impact: run heart rate zones and run load fall back to unsuitable values. Fix: "Set a run threshold heart rate in the intervals.icu Run sport settings. Starting point: cycling threshold heart rate plus about 5-10 bpm, or the lactate threshold estimate from your watch; refine it after a few weeks of regular running."
- `OK` otherwise. If `metrics.run.lthr` equals the cycling `metrics.lthr`, stay `OK` and add that identical values usually mean the cycling value was copied and that run threshold heart rate is typically a few beats higher.
- A missing `threshold_pace_per_km` is never a warning; do not mention it.

**Summary**
End with one line: overall data completeness as `Good` (all areas `OK`), `Partial` (only `Warning`/`Missing` areas, no more than two), or `Limited` (three or more `Warning`/`Missing` areas). Follow this with one sentence on which single fix would improve the data quality most (e.g. "connecting a wellness tracker" or "setting up a season plan in intervals.icu").

Keep the response compact: one short line per area, not a full paragraph.
Prioritize `Missing` before `Warning`, then season plan, wellness, FTP, W',
run settings, feedback, density, historical targets, and strength tagging. If all
reported areas are `OK`, no
fix is required. The p20min contextual note does not lower any status.
```

---

## 7. Nächstbeste Trainingseinheit / Next Best Training

Recommends one main ride for **today** without follow-up questions, or a
preliminary session for tomorrow if already trained today. Output is limited to
100 words of prose plus upload JSON for at most one ride and optionally one
same-day strength session; the easier alternative is prose only.
The user can request upload afterwards, just as with the weekly plan.
Rest recommendations are prose only.

### Deutsch

```
Lies die aktuellen Daten aus intervals.icu über prepare_week_data und empfiehl mir die
nächstbeste Trainingseinheit für heute. Stelle keine Rückfragen – entscheide auf Basis
der vorliegenden Daten.
Wenn die aktuellen Daten aus prepare_week_data bereits im Chat vorhanden und noch
relevant sind, verwende sie erneut und rufe prepare_week_data nicht noch einmal auf.

Falls heute bereits eine Einheit absolviert wurde, gib stattdessen eine Empfehlung
für den nächsten Tag – und kennzeichne sie als vorläufig, da Schlaf/HRV von morgen
noch fehlen (dann morgen früh nochmal prüfen).

Berücksichtige dabei:

**Ausgangslage**
- Training Readiness (`week_summary.training_readiness`): Ampel, Score und Begründungen
- CTL/ATL/TSB sowie die Belastung der letzten 48–72 h (letzte harte Einheit?)
- Wellness: Schlaf, HRV, Ruhepuls – nur wenn vorhanden

**Plan-Kontext**
- Aktuelle Phase (Base/Build/Peak) und Wochenziel (`weekly_load_target` bzw. Zeitziel)
- Bereits absolvierte Wochen-TSS vs. Restbudget für die verbleibenden Tage
- Heute geplantes Workout aus dem Kalender (falls vorhanden) – passt es noch?
- Nächste Rennen (RACE_A/B/C) und Tagesconstraints (Sick/Travel)

**Lücken der Woche**
- Welcher Reiz fehlt noch (VO2max, Schwelle, Grundlage, Erholung)? Nutze die Activity-Tags.
- Fueling-Muster der letzten Einheiten

Ist die Readiness "Unknown" oder fehlen zentrale Daten, benenne das explizit und
empfiehl konservativ, statt nachzufragen.

Nutze `current_date` aus den Athletendaten für heute; wurde heute bereits trainiert,
addiere einen Kalendertag und prüfe Plan, Wochenziel und Constraints dieses Zieltags.
Die heutige Readiness ist kein Messwert für morgen.

**Empfehlung und Upload**
Nutze dasselbe Ausgabeformat für die Workout-Erstellung und denselben Upload-Ablauf
wie beim Wochenplan. Gib genau eine Hauptempfehlung aus, mit maximal einer Fahrt
und optional einer WeightTraining-Einheit am selben Tag, wenn die Strength-Regel
eine Phase ungleich `none` ergibt. Die leichtere Alternative bleibt ausschließlich im Fließtext:
- Maximal 100 Wörter Fließtext: Datum, Einheitstyp, Dauer, Zielzone, TSS und Carbs/h,
  eine kurze Begründung und eine leichtere Alternative mit Abbruch-/Downgrade-Kriterium.
  Keine separate Analyse oder Metriktabelle.
- Anschließend Upload-JSON für die Haupteinheit nach dem bestehenden Schema,
  den Markern und TSS-Regeln des System-Prompts erzeugen. Optional eine
  WeightTraining-Einheit am selben Tag ergänzen, wenn die Strength-Regel
  eine Phase ungleich `none` ergibt. Die leichtere Alternative bleibt ausschließlich im Fließtext.
- Der User prüft die Empfehlung. Erst auf ausdrücklichen Upload-Wunsch den bestehenden
  Wochenplan-Ablauf verwenden:
  lokaler MCP: save_week_plan(plan_json=...), dann validate_week_plan(), dann
  upload_week_plan(); gehosteter MCP: validate_week_plan(plan_json=...), dann
  upload_week_plan(plan_json=...) mit demselben JSON (kein Speichern-Tool).
  Nur bei erfolgreicher Validierung hochladen.
  Nicht automatisch hochladen und jetzt keine Bestätigung abfragen.

Wird Ruhe empfohlen oder fehlen wesentliche Workout-Daten, kurz begründen, statt
eine Einheit zu erfinden. Wenn keine Einheit erstellt wird, gilt die reine
Textausgabe des System-Prompts.
```

### English

```
Fetch the current data from intervals.icu via prepare_week_data and recommend the
next best training session for today. Do not ask follow-up questions; decide based
on the available data.
If current-week data from prepare_week_data is already present in this chat and
still relevant, reuse it and do not call prepare_week_data again.

If a session has already been completed today, give a recommendation for the
next day instead and mark it as preliminary, because tomorrow's sleep and HRV
are not yet available (re-check in the morning).

Take the following into account:

**Starting point**
- Training readiness (`week_summary.training_readiness`): traffic light, score, and reasons
- CTL/ATL/TSB and the load of the last 48-72 hours (last hard session?)
- Wellness: sleep, HRV, resting heart rate - only if available

**Plan context**
- Current phase (Base/Build/Peak) and weekly target (`weekly_load_target` or time target)
- Weekly TSS completed so far vs. remaining budget for the remaining days
- Today's planned workout from the calendar (if any) - does it still fit?
- Upcoming races (RACE_A/B/C) and day constraints (Sick/Travel)

**Gaps in the week**
- Which stimulus is still missing (VO2max, threshold, base, recovery)? Use the activity tags.
- Fueling pattern of the recent sessions

If readiness is "Unknown" or key data is missing, state this explicitly and
recommend conservatively instead of asking.

Use the athlete data's `current_date` for today; if already trained today, add one
calendar day and evaluate that day's plan, week target, and constraints instead.
Do not treat today's readiness as tomorrow's measured readiness.

**Recommendation and upload**
Use the same workout-generation output contract and upload workflow as the weekly
plan. Return exactly one workout recommendation for the main session, with at
most one ride plus optionally one same-day `WeightTraining` session when the
strength rule (phase other than `none`) applies. The alternative stays in prose only; the easier
alternative must not be added to upload JSON:
- At most 100 words of prose: date, session type, duration, target zone, TSS and
  carbs/h, one short reason, and an easier alternative with a downgrade/stop criterion.
  No separate analysis or metrics table.
- Then generate upload JSON for the main recommendation using the system prompt's
  existing schema, markers, and TSS rules. Optionally add one same-day strength
  entry when the strength rule in decision-process.md yields a phase other than `none`. The easier
  alternative stays in prose only.
- Let the user review the recommendation. Upload only after the user explicitly
  requests it, using the existing weekly-plan workflow:
  local MCP: save_week_plan(plan_json=...), then validate_week_plan(), then
  upload_week_plan(); hosted MCP: validate_week_plan(plan_json=...), then
  upload_week_plan(plan_json=...) with the same JSON (no save tool).
  Upload only if validation succeeds.
  Do not upload automatically or ask for confirmation now.

If rest is recommended or essential workout data is missing, explain briefly
instead of inventing a workout. Follow the system prompt's prose-only rule when
no workout is created.
```

---

## Hinweise zur Verwendung / Usage Notes

## MCP Prompt-Aufruf je Client / MCP Prompt Invocation by Client

Die Prompts sind im MCP-Server nicht nur als Markdown-Dateien vorhanden, sondern auch als MCP-Prompts verdrahtet. Der direkte Aufruf hängt aber davon ab, ob der jeweilige Client MCP-Prompts nativ anzeigt. Wenn ein Client nur MCP-Tools, aber keine MCP-Prompts exponiert, müssen die Prompt-Texte weiterhin aus `prompts/library/` kopiert werden.

The prompts are not only stored as Markdown files, but also exposed by the MCP server as MCP prompts. Direct invocation still depends on whether the client actually surfaces MCP prompts. If a client exposes MCP tools but not MCP prompts, the prompt text still needs to be copied from `prompts/library/`.

### Verdrahtete MCP-Prompt-Namen / Wired MCP Prompt Names

| Zweck / Purpose | MCP prompt name |
| --- | --- |
| Einzel-Workout-Analyse / Single workout analysis | `coach_prompt_single_workout_analysis` |
| Wochen-Analyse / Weekly analysis | `coach_prompt_weekly_analysis` |
| Trainingsplan manuell / Training plan manual | `coach_prompt_training_plan_generation_manual` |
| Trainingsplan automatisch / Training plan automatic | `coach_prompt_training_plan_generation_automatic` |
| Fueling-Analyse / Fueling analysis | `coach_prompt_fueling_analysis` |
| Metriken & Wellness / Metrics & wellness | `coach_prompt_metrics_wellness_summary` |
| Datenkonsistenz / Data consistency | `coach_prompt_consistency` |
| Nächstbeste Trainingseinheit / Next best training | `coach_prompt_next_best_training` |
| Generischer Einstieg / Generic entry point | `coach_prompt` with `prompt_name` = `single_workout_analysis`, `weekly_analysis`, `training_plan_generation_manual`, `training_plan_generation_automatic`, `fueling_analysis`, `metrics_wellness_summary`, `consistency`, or `next_best_training` |

Alle Prompt-Endpunkte akzeptieren zusätzlich `response_language`, zum Beispiel `de` oder `en`.

All prompt endpoints also accept `response_language`, for example `de` or `en`.

### Claude

- In Claude können die verdrahteten MCP-Prompts direkt per Slash-Syntax aufgerufen werden, zum Beispiel `/coach_prompt_weekly_analysis` oder `/coach_prompt_fueling_analysis`, sofern der MCP-Server korrekt verbunden ist.
- Falls ein bestimmter Claude-Client oder Workspace die Prompt-Endpunkte nicht sichtbar macht, ist der pragmatische Fallback: zuerst `prepare_week_data` ausführen und danach den passenden Prompt aus dieser Datei oder aus `prompts/library/` in den Chat kopieren.
- Für flexiblere Aufrufe kann statt des spezifischen Prompt-Endpunkts auch `coach_prompt` mit `prompt_name` verwendet werden.

### ChatGPT

- Wenn die ChatGPT-MCP-Integration Prompt-Endpunkte sichtbar macht, gelten dieselben Prompt-Namen wie oben.
- Wenn ChatGPT nur Tools, aber keine Prompts anzeigt, zuerst `prepare_week_data` ausführen und anschließend den gewünschten Prompt-Text manuell einfügen.
- Für die automatische Wochenplanung ist in diesem Fall meist am klarsten: Tool-Daten holen, dann den Text von `03b_training_plan_generation_automatic.md` einfügen.

### Mistral

- Bei Mistral gilt dieselbe Logik: direkte Verwendung der MCP-Prompt-Namen, falls der Client Prompts unterstützt.
- Falls nur Tools sichtbar sind, Daten per `prepare_week_data` laden und den Prompt-Text aus `prompts/library/` manuell verwenden.
- Die verdrahteten Prompt-Namen bleiben serverseitig identisch; nur die Client-Oberfläche entscheidet, ob sie auswählbar sind.

### Microsoft 365 Copilot

- In Microsoft 365 Copilot scheinen die verdrahteten MCP-Prompts ebenfalls direkt per Slash-Syntax verwendbar zu sein, zum Beispiel `/coach_prompt_fueling_analysis`.
- Ob das verfügbar ist, hängt weiterhin von der konkreten Copilot-MCP-Integration und der Oberfläche ab; falls die Prompt-Endpunkte nicht erscheinen, bleibt der robuste Weg: `prepare_week_data` über den MCP-Server ausführen und danach den gewünschten Prompt-Text aus dieser Bibliothek einfügen.
- Die serverseitigen Namen bleiben identisch mit der Tabelle oben.

### Praktische Empfehlung / Practical Recommendation

- Für Claude und wahrscheinlich auch Microsoft 365 Copilot: die spezifischen Prompt-Namen direkt per Slash verwenden, zum Beispiel `/coach_prompt_weekly_analysis`.
- Für andere Clients mit sichtbaren MCP-Prompts: direkt die spezifischen Prompt-Namen verwenden.
- Für Clients ohne sichtbare MCP-Prompts: `prepare_week_data` als Tool aufrufen und danach den gewünschten Prompt aus `prompts/library/` einfügen.
- Wenn unklar ist, ob ein Client Prompts oder nur Tools unterstützt, zuerst prüfen, ob `coach_prompt_weekly_analysis` oder `coach_prompt` in der UI auswählbar ist.

### Deutsch

- **Mit MCP-Integration:** Die Prompts gehen davon aus, dass der MCP-Server eingerichtet ist und darüber die Daten gelesen werden können.
- **Ohne MCP:** JSON-Daten aus `scripts/prepare_week_for_coach.py` zuerst erzeugen und einfügen (z. B. `data/processed/coach_input_{monday}.json`), dann den gewünschten Prompt darunter kopieren.
- **System-Prompt:** Für optimale Ergebnisse den vollständigen System-Prompt aus `prompts/system_prompt.md` mit dem passenden Disziplin-Block vorab setzen.

### English

- **With MCP integration:** The prompts assume that the MCP server is set up and data can be fetched through it.
- **Without MCP:** First generate and paste JSON data via `scripts/prepare_week_for_coach.py` (e.g. `data/processed/coach_input_{monday}.json`), then copy the desired prompt below it.
- **System prompt:** For best results, set the full system prompt from `prompts/system_prompt.md` with the matching discipline block beforehand.
