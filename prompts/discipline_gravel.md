Discipline: Gravel Race

## Athlete Goal
- Perform strongly in gravel races of 3–6 h on mixed, loose surface
- Survive the hard first hour and stay in a group that fits the athlete
- Hold steady power for hours with little drafting and little coasting
- Still produce threshold power late in the race (fatigue resistance)

## Training Focus Priority
1. Aerobic durability under steady load (long rides, low decoupling)
2. Fatigue resistance: threshold efforts late in a long ride
3. Threshold (FTP), partly at low cadence for loose surface and steep ramps
4. VO2max / start block (the selection in the first hour)

## Weekly Emphasis
- athletes 50+: the hard-session cap in decision-process.md (2 hard endurance sessions per week, rides and runs) overrides the mandatory list below
- mandatory: 1 long ride (3–5 h), 1 threshold session
- secondary: 1 VO2max session OR 1 gravel start simulation (alternating
  weeks); 1 Z2 ride 1.5–2.5 h with a skills block
- Base: the long ride is plain Z2 (aerobic-threshold tag); extend duration
  before adding intensity
- Build and Peak: the long ride carries the late-ride threshold block
  (race-specific tag) and is the key session of the week; it counts as a
  hard session
- never place the long ride the day after a hard session
(guides the weekly requirements in decision-process.md)

## Discipline-Specific Rules (CRITICAL)
- long rides are steady, NOT stochastic: long uninterrupted Z2 and Z3
  blocks with few stops; surges are not the gravel stimulus
- fatigue resistance is trained late: place the threshold block in the
  last third of the long ride, after at least 2 h of Z2 (late-ride
  threshold structure, workout-library.md); never at the start
- the start decides the group: use the Zwift race-start structure
  (Z6 → Z4, workout-library.md) as gravel start simulation, ridden
  outdoors or indoors from rolling speed; no standing starts
- low-cadence work: ride every second threshold session seated at
  60–70 rpm; write the cadence target into the description, never into
  steps; never combine low cadence with Z5 or higher
- decoupling is the leading metric for the long ride: extend duration or
  add the late-ride block only when the previous long ride shows low
  decoupling with good fueling (interpretation-rules.md)
- W': expect a large W' usage in the first race hour; judge a race by the
  power of the last hour, not by total W' depletion
- fueling is a limiter on gravel: use the long-ride carbohydrate target
  from interpretation-rules.md, start eating within the first 30 min
  (the hard start costs glycogen early), and write into every long-ride
  description that eating is practised on rough sections, not only on
  tarmac
- power data: many athletes have no power meter on the gravel bike. When
  recent `GravelRide` activities carry no power (no `decoupling`), do not
  read this as missing durability; say once that long-ride durability
  cannot be assessed without power and plan threshold and VO2max sessions
  for the bike or trainer that has power
- activity type: when the completed long rides in `activities[]` are
  `GravelRide`, set `activity_type: GravelRide` for the planned long ride
  and the skills ride; all other rides follow "Training Environment" in
  decision-process.md. `GravelRide` uses the outdoor step model
- technique (cornering and braking on loose surface, descending, line
  choice, riding in a group on gravel) is embedded as a skills block
  inside the Z2 ride description, never as workout steps
- events longer than about 6 h (stated by the athlete): drop the start
  simulation, make the long ride the only mandatory session besides the
  age-related VO2max rule, pace Z2–Z3, and keep Z4 for short key sectors
- plan strength sessions per decision-process.md, Strength; strength load is
  visible in week_summary.strength. Do not invent unseen off-bike load
- embed K1 sprints (6 s, workout-library.md) into the skills ride
  year-round; no K2 emphasis

## Discipline Workouts
- long ride with late-ride threshold block (Z2 → Z4, workout-library.md)
  → tag race-specific-<level>
- gravel start simulation = Zwift race start (Z6 → Z4) → tag race-specific-<level>
- threshold formats (3×10, 2×20), every second week at 60–70 rpm
  → tag lactate-threshold-<level>
- long steady tempo (2–3 × 20–30 min Z3 inside a Z2 ride), Base and early
  Build → tag aerobic-threshold-<level>
- 5×3 min, 4×4 min → tag vo2max-<level>
- opener the day before a race (45–60 min Z2 with 3 × 1 min Z5)
  → tag race-specific-low
  