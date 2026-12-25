"""Read latest activities JSON from data/raw and output a simplified JSON for coach analysis."""

import json
import os
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intervals_icu.activity_types import RUN_ACTIVITY_TYPES as _RUN_ACTIVITY_TYPES
from intervals_icu.activity_types import SWIM_ACTIVITY_TYPES as _SWIM_ACTIVITY_TYPES
from intervals_icu.client import get_activity_streams, get_activity_power_curve, get_activity_intervals
from intervals_icu.config import API_KEY
from intervals_icu.dfa_a1 import summarize_dfa_a1
from intervals_icu.pace import finite_number as _finite_number, pace_per_km as _pace_per_km
from intervals_icu.wbal import compute_wbal, summarize_wbal

_DEFAULT_RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
_DEFAULT_PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
DATA_DIR = Path(os.environ.get("INTERVALS_RAW_DIR", str(_DEFAULT_RAW_DIR)))
OUTPUT_DIR = Path(os.environ.get("INTERVALS_PROCESSED_DIR", str(_DEFAULT_PROCESSED_DIR)))

MIN_WORK_INTERVAL_SECONDS = 120
MIN_WORK_INTERVAL_INTENSITY_PCT = 95.0
MIN_DECOUPLING_DURATION_HOURS = 1.5

# Canonical tag prefixes (see coach-logic/interpretation-rules.md) that mark a
# ride as intentionally hard: they trigger W'bal and exclude DFA a1.
WBAL_TAG_PREFIXES = ("vo2", "race")

# DFA a1 is only informative for longer rides that were *meant* to be aerobic;
# cap the number of stream analyses per run to keep the pipeline latency
# predictable.
MIN_DFA_A1_DURATION_SECONDS = 3600
DFA_A1_DISTRIBUTIONS = {"Base", "Pyramidal"}
# A canonical aerobic tag states the athlete's intent and overrides the power
# distribution: outdoor terrain often pushes an easy ride's power time-in-zone
# into Z3/Z4 although the ride was ridden – and felt – as Zone 2.
DFA_A1_AEROBIC_TAG_PREFIXES = ("aerobic-threshold", "recovery")
DFA_A1_EXCLUDED_TAG_PREFIXES = ("lactate-threshold",) + WBAL_TAG_PREFIXES
MAX_DFA_A1_ANALYSES_PER_RUN = 3


# ---------------------------------------------------------------------------
# W'bal condition check and computation
# ---------------------------------------------------------------------------

def _parse_interval(s: str) -> tuple[float | None, float | None]:
    """Parse an interval summary string such as '3x 5m25s 207w'.

    Returns (power_watts, duration_seconds) or (None, None) on parse failure.
    """
    power_m = re.search(r'(\d+(?:\.\d+)?)w\b', s, re.IGNORECASE)
    power = float(power_m.group(1)) if power_m else None

    min_m = re.search(r'(\d+)m\b', s)
    sec_m = re.search(r'(\d+)s\b', s)
    dur_s: float = 0.0
    if min_m:
        dur_s += int(min_m.group(1)) * 60
    if sec_m:
        dur_s += int(sec_m.group(1))
    duration = dur_s if (min_m or sec_m) else None

    return power, duration


def _needs_wbal(activity: dict, z5_plus_pct: float | None) -> bool:
    """Return True if W'bal analysis should be computed for this activity.

    Conditions (any one sufficient):
    - z5_plus_pct >= 8
    - any interval at >= 105 % FTP with duration >= 2 min
    - ride tagged vo2max-* or race-specific-*
    - activity type Race
    """
    if not _has_power_data(activity):
        return False

    if z5_plus_pct is not None and z5_plus_pct >= 8:
        return True

    ftp = activity.get("icu_ftp")
    if ftp:
        threshold = float(ftp) * 1.05
        for interval_str in (activity.get("interval_summary") or []):
            power, duration = _parse_interval(interval_str)
            if power is not None and duration is not None and power >= threshold and duration >= 120:
                return True

    tags = [t.lower() for t in (activity.get("tags") or [])]
    if any(t.startswith(WBAL_TAG_PREFIXES) for t in tags):
        return True

    return activity.get("type") == "Race"


def _has_hrv_stream(activity: dict) -> bool:
    """True when intervals.icu reports a recorded R-R (``hrv``) stream."""
    stream_types = activity.get("stream_types")
    return isinstance(stream_types, list) and "hrv" in stream_types


def _needs_dfa_a1(activity: dict, training_distribution: str | None) -> bool:
    """Return True if DFA a1 analysis should be computed for this activity.

    Mirror image of ``_needs_wbal``: only longer rides that were ridden as
    aerobic sessions qualify, with heart-rate data and a recorded ``hrv``
    stream. Aerobic intent is established either by a canonical
    ``aerobic-threshold-*`` / ``recovery-*`` tag (highest priority, as tags
    override automatic classification) or by a ``Base`` / ``Pyramidal`` zone
    distribution. Threshold workouts, HIIT, races and fast group rides are
    skipped on purpose: alpha 1 saturates near 0.5 at high intensity, and a
    low share of time above 0.75 on an intentionally hard ride must never
    read as a warning.
    """
    if activity.get("type") not in {"Ride", "VirtualRide", "MountainBikeRide", "GravelRide"}:
        return False
    if not _has_hrv_stream(activity):
        return False
    if _as_float(activity.get("moving_time")) < MIN_DFA_A1_DURATION_SECONDS:
        return False
    avg_hr, _ = _extract_heart_rate(activity)
    if avg_hr is None:
        return False
    if activity.get("type") not in {"Ride", "VirtualRide", "MountainBikeRide", "GravelRide"}:
        return False

    tags = [t.lower() for t in (activity.get("tags") or [])]
    if any(t.startswith(DFA_A1_EXCLUDED_TAG_PREFIXES) for t in tags):
        return False
    if any(t.startswith(DFA_A1_AEROBIC_TAG_PREFIXES) for t in tags):
        return True
    return training_distribution in DFA_A1_DISTRIBUTIONS


def _fetch_streams(activity: dict, stream_types: list[str]) -> dict[str, list] | None:
    """Fetch the requested streams once and return them keyed by type."""
    act_id = activity.get("id")
    try:
        streams = get_activity_streams(API_KEY, act_id, stream_types)
    except Exception as exc:
        print(f"  Stream fetch failed for {act_id}: {exc}")
        return None
    return {
        s["type"]: s.get("data") or []
        for s in streams
        if isinstance(s, dict) and s.get("type")
    }


def _fetch_power_curve(activity: dict) -> dict | None:
    """Fetch the activity power curve from the API.

    Only fetches for activities that have power data. Returns None on failure
    or when no power data is available.
    """
    if not activity.get("icu_average_watts"):
        return None
    act_id = activity.get("id")
    try:
        return get_activity_power_curve(API_KEY, act_id)
    except Exception as exc:
        print(f"  Power curve fetch failed for {act_id}: {exc}")
        return None


def _wbal_inputs(activity: dict) -> tuple[float, float] | None:
    """Return (W', FTP) when both are available for W'bal computation."""
    w_prime = _activity_w_prime(activity)
    ftp = activity.get("icu_ftp")
    if not w_prime or not ftp:
        return None
    return float(w_prime), float(ftp)


def _compute_wbal_summary(activity: dict, streams: dict[str, list] | None) -> dict | None:
    """Compute the W'bal summary from an already fetched power stream.

    Returns None if W' / FTP is missing or no power data is available.
    """
    inputs = _wbal_inputs(activity)
    if inputs is None or not streams:
        return None
    watts = streams.get("watts") or []
    if not watts:
        return None
    w_prime, ftp = inputs
    wbal = compute_wbal(watts, w_prime, ftp)
    return summarize_wbal(wbal, w_prime)


def _compute_dfa_a1_summary(activity: dict, streams: dict[str, list] | None) -> dict | None:
    """Compute the DFA a1 summary from already fetched hrv/time/watts/heartrate streams.

    Adds ``power_at_0_75_pct_ftp`` relative to the FTP stored with the
    activity so the threshold reading stays comparable across FTP changes.
    """
    if not streams:
        return None
    try:
        summary = summarize_dfa_a1(streams)
    except Exception as exc:
        print(f"  DFA a1 analysis failed for {activity.get('id')}: {exc}")
        return None
    if not summary or not summary.get("valid"):
        return summary
    ftp = _optional_float(activity.get("icu_ftp"))
    power = summary.get("power_at_0_75")
    pct_ftp = round(power / ftp * 100.0, 1) if ftp and power is not None else None
    ordered: dict = {}
    for key, value in summary.items():
        ordered[key] = value
        if key == "hr_at_0_75":
            ordered["power_at_0_75_pct_ftp"] = pct_ftp
    return ordered


def _activity_w_prime(activity: dict) -> int | float | None:
    """Return ride-level W' with fallback to rolling value.

    If the athlete has not set W' (missing or 0), use icu_rolling_w_prime.
    """
    w_prime = activity.get("icu_w_prime")
    rolling_w_prime = activity.get("icu_rolling_w_prime")
    if not w_prime and rolling_w_prime is not None:
        return rolling_w_prime
    return w_prime


def _fetch_interval_hr_analysis(activity: dict) -> dict | None:
    """Fetch interval data and compute a compact HR drift summary.

    Uses WORK intervals that pass minimum duration/intensity filters and returns:
    - hr_start_avg: avg HR of first half of WORK reps
    - hr_end_avg: avg HR of second half of WORK reps
    - hr_drift_pct: HR drift from first to second half
    - hr_power_decoupling: HR drift minus power drop (both in %)
    """
    act_id = activity.get("id")
    if not act_id:
        return None
    try:
        payload = get_activity_intervals(API_KEY, act_id)
    except Exception as exc:
        print(f"  Interval fetch failed for {act_id}: {exc}")
        return None

    intervals = payload.get("icu_intervals") or []
    if not intervals:
        return None

    ftp = activity.get("icu_ftp")

    def _intensity_pct(itv: dict) -> float | None:
        intensity = itv.get("intensity")
        if intensity is not None:
            raw = float(intensity)
            # intervals.icu may provide either ratio (1.05) or percent (105).
            return raw * 100.0 if raw <= 3 else raw
        avg_power = itv.get("average_watts")
        if avg_power is not None and ftp:
            ftp_f = float(ftp)
            if ftp_f > 0:
                return float(avg_power) / ftp_f * 100.0
        return None

    def _is_eligible_work_interval(itv: dict) -> bool:
        if (itv.get("type") or "").upper() != "WORK":
            return False
        elapsed = itv.get("elapsed_time")
        if elapsed is None or float(elapsed) < MIN_WORK_INTERVAL_SECONDS:
            return False
        intensity_pct = _intensity_pct(itv)
        if intensity_pct is None or intensity_pct < MIN_WORK_INTERVAL_INTENSITY_PCT:
            return False
        return True

    work_intervals = [itv for itv in intervals if _is_eligible_work_interval(itv)]
    if len(work_intervals) < 2:
        return None

    hr_values = [
        float(itv["average_heartrate"])
        for itv in work_intervals
        if itv.get("average_heartrate") is not None
    ]
    if len(hr_values) < 2:
        return None

    split_idx = len(hr_values) // 2
    first_half_hr = hr_values[:split_idx]
    second_half_hr = hr_values[split_idx:]
    if not first_half_hr or not second_half_hr:
        return None

    hr_start_avg = sum(first_half_hr) / len(first_half_hr)
    hr_end_avg = sum(second_half_hr) / len(second_half_hr)
    hr_drift_pct = None
    if hr_start_avg > 0:
        hr_drift_pct = ((hr_end_avg - hr_start_avg) / hr_start_avg) * 100

    power_values = [
        float(itv["average_watts"])
        for itv in work_intervals
        if itv.get("average_watts") is not None
    ]
    hr_power_decoupling = None
    if len(power_values) >= 2:
        power_split_idx = len(power_values) // 2
        first_half_power = power_values[:power_split_idx]
        second_half_power = power_values[power_split_idx:]
        if first_half_power and second_half_power:
            power_start_avg = sum(first_half_power) / len(first_half_power)
            power_end_avg = sum(second_half_power) / len(second_half_power)
            if power_start_avg > 0 and hr_drift_pct is not None:
                power_drop_pct = ((power_start_avg - power_end_avg) / power_start_avg) * 100
                hr_power_decoupling = hr_drift_pct - power_drop_pct

    return {
        "hr_start_avg": round(hr_start_avg),
        "hr_end_avg": round(hr_end_avg),
        "hr_drift_pct": round(hr_drift_pct, 1) if hr_drift_pct is not None else None,
        "hr_power_decoupling": round(hr_power_decoupling, 1) if hr_power_decoupling is not None else None,
    }


def load_data() -> list:
    json_files = sorted(DATA_DIR.glob("*.json"))
    if not json_files:
        print("Error: No JSON files found in data/raw/.")
        sys.exit(1)
    latest = json_files[-1]
    print(f"Loading {latest.name}")
    return json.loads(latest.read_text())


def _lookback_days() -> int:
    """Return sliding-window lookback days from env, defaulting to 7."""
    raw = os.environ.get("LOOKBACK_DAYS", "7")
    try:
        value = int(raw)
    except ValueError:
        return 7
    return value if value >= 1 else 7


def _activity_date(activity: dict) -> date | None:
    date_str = (activity.get("start_date_local") or "")[:10]
    if not date_str:
        return None
    try:
        return date.fromisoformat(date_str)
    except ValueError:
        return None


def _as_float(value: object, default: float = 0.0) -> float:
    """Convert API values to float safely (None/invalid -> default)."""
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


_METRIC_FIELDS = (
    "icu_training_load",
    "icu_average_watts",
    "icu_weighted_avg_watts",
    "average_watts",
    "average_heartrate",
    "avg_hr",
)

_SUPPORTED_ACTIVITY_TYPES = {
    "Ride",
    "VirtualRide",
    "MountainBikeRide",
    "GravelRide",
    "Run",
    "TrailRun",
    "VirtualRun",
    "WeightTraining",
} | _SWIM_ACTIVITY_TYPES

_STRENGTH_ACTIVITY_TYPES = {"WeightTraining"}

# intervals.icu source keys for the run-specific export fields, in lookup
# order. Distances and elevation are meters, speeds are meters per second.
_RUN_SOURCE_KEYS: dict[str, tuple[str, ...]] = {
    "distance": ("distance", "icu_distance"),
    "elevation_gain": ("total_elevation_gain",),
    "pace": ("pace", "average_speed"),
    "gap": ("gap",),
    "threshold_pace": ("threshold_pace",),
    "moving_time": ("moving_time",),
    "training_load": ("icu_training_load",),
}
# Exported load_source label -> intervals.icu per-model load key.
_RUN_LOAD_SOURCE_KEYS: dict[str, tuple[str, ...]] = {
    "pace": ("pace_load",),
    "hr": ("hr_load",),
    "power": ("power_load",),
}
_RUN_LOAD_MATCH_TOLERANCE = 1.0

_POWER_METRIC_FIELDS = (
    "icu_average_watts",
    "icu_weighted_avg_watts",
    "average_watts",
)


def _has_power_data(activity: dict) -> bool:
    """True when an activity has real power data from a meter or estimator."""
    return any(activity.get(field) is not None for field in _POWER_METRIC_FIELDS)


def _should_include_decoupling(activity: dict) -> bool:
    """Decoupling is only meaningful for cycling or power-enabled runs."""
    if activity.get("type") in _RUN_ACTIVITY_TYPES:
        return _has_power_data(activity)
    return True


def _has_training_load(activity: dict) -> bool:
    """True when intervals.icu supplied a training load value."""
    return activity.get("icu_training_load") is not None


def _passes_load_filter(activity: dict) -> bool:
    """Return True when an activity should be kept by load/metric rules."""
    if (
        activity.get("type") in _STRENGTH_ACTIVITY_TYPES
        or activity.get("type") in _SWIM_ACTIVITY_TYPES
    ):
        return True
    if (
        activity.get("type") in _RUN_ACTIVITY_TYPES
        and _has_training_load(activity)
    ):
        return True
    return (
        _as_float(activity.get("icu_training_load")) > 20
        or (bool(activity.get("tags")) and _has_usable_metrics(activity))
    )


def _has_usable_metrics(activity: dict) -> bool:
    """True when an activity carries at least one analyzable metric."""
    if any(activity.get(field) is not None for field in _METRIC_FIELDS):
        return True
    return bool(activity.get("icu_zone_times") or activity.get("icu_hr_zone_times"))


def _activity_zone_times(activity: dict) -> list:
    """Return power/primary zone times, falling back to HR zone times."""
    zone_times = activity.get("icu_zone_times")
    if zone_times:
        return zone_times
    hr_zone_times = activity.get("icu_hr_zone_times") or []
    if not isinstance(hr_zone_times, list):
        return []
    return [
        {"id": f"Z{idx}", "secs": secs}
        for idx, secs in enumerate(hr_zone_times, start=1)
    ]


def filter_activities(activities: list) -> list:
    today = date.today()
    lower_bound = today - timedelta(days=_lookback_days())

    return [
        a for a in activities
        if ((act_date := _activity_date(a)) is not None and act_date >= lower_bound)
        if a.get("type") in _SUPPORTED_ACTIVITY_TYPES
        and a.get("source") != "STRAVA"
        and _passes_load_filter(a)
    ]


def _classify_decoupling(
    value: float,
    duration_hours: float | None = None,
    training_distribution: str | None = None,
) -> str | None:
    """Classify decoupling for long, endurance-oriented rides."""
    if (
        duration_hours is None
        or duration_hours < MIN_DECOUPLING_DURATION_HOURS
        or training_distribution not in {"Base", "Pyramidal", "Threshold"}
    ):
        return None

    if value < 3:
        return "excellent durability"
    if value < 5:
        return "very good"
    if value < 8:
        return "moderate drift"
    if value <= 10:
        return "high drift"
    return "significant limitation"


def _zone_distribution(zone_times: list) -> dict:
    """Compute Z1+2 / Z3+4 / Z5+ percentage breakdown from icu_zone_times."""
    if not zone_times:
        return {"z1_z2_pct": None, "z3_z4_pct": None, "z5_plus_pct": None}
    secs_by_id = {
        z["id"]: _as_float(z.get("secs"))
        for z in zone_times
        if isinstance(z, dict) and "id" in z
    }
    total = sum(secs_by_id.values())
    if total == 0:
        return {"z1_z2_pct": None, "z3_z4_pct": None, "z5_plus_pct": None}
    z1_z2 = secs_by_id.get("Z1", 0) + secs_by_id.get("Z2", 0)
    z3_z4 = secs_by_id.get("Z3", 0) + secs_by_id.get("Z4", 0)
    z5_plus = sum(v for k, v in secs_by_id.items() if k in ("Z5", "Z6", "Z7"))
    return {
        "z1_z2_pct": round(z1_z2 / total * 100, 1),
        "z3_z4_pct": round(z3_z4 / total * 100, 1),
        "z5_plus_pct": round(z5_plus / total * 100, 1),
    }


def classify_ride(
    z1_z2_pct: float | None,
    z3_z4_pct: float | None,
    z5_plus_pct: float | None,
) -> dict | None:
    """Classify a ride by time-in-zone distribution (Seiler/Laursen model).

    Rules are evaluated in strict priority order; the first match wins.
    Returns a dict with 'label' and 'reason', or None if any input is None.

    Priority order: HIIT → Polarized → Threshold → Pyramidal → Base → Unique

    Examples:
        classify_ride(92, 5, 1)   -> {"label": "Base",      "reason": ...}
        classify_ride(75, 10, 12) -> {"label": "Polarized", "reason": ...}
        classify_ride(65, 30, 3)  -> {"label": "Threshold", "reason": ...}
        classify_ride(66, 21, 0)  -> {"label": "Threshold", "reason": ...}
        classify_ride(50, 20, 25) -> {"label": "HIIT",      "reason": ...}
        classify_ride(72, 20, 5)  -> {"label": "Pyramidal", "reason": ...}
        classify_ride(60, 20, 8)  -> {"label": "Unique",    "reason": ...}
    """
    if z1_z2_pct is None or z3_z4_pct is None or z5_plus_pct is None:
        return None

    # 1. HIIT: dominant high-intensity work regardless of low-zone share
    if z5_plus_pct >= 20:
        return {"label": "HIIT", "reason": f"Z5+ {z5_plus_pct}% >= 20%"}

    # 2. Polarized: mostly easy + significant high-intensity, little middle
    if z1_z2_pct >= 70 and z5_plus_pct >= 10:
        return {"label": "Polarized", "reason": f"Z1+2 {z1_z2_pct}% >= 70% and Z5+ {z5_plus_pct}% >= 10%"}

    # 3. Threshold: heavy middle-zone load
    if z3_z4_pct >= 20:
        return {"label": "Threshold", "reason": f"Z3+4 {z3_z4_pct}% >= 20%"}

    # 4. Pyramidal: mostly easy with moderate middle zone, low Z5+
    if z1_z2_pct >= 70 and z3_z4_pct >= 10 and z5_plus_pct < 10:
        return {"label": "Pyramidal", "reason": f"Z1+2 {z1_z2_pct}% >= 70%, Z3+4 {z3_z4_pct}% >= 10%, Z5+ {z5_plus_pct}% < 10%"}

    # 5. Base: almost entirely low-intensity recovery/aerobic
    if z1_z2_pct >= 85 and z3_z4_pct < 10 and z5_plus_pct < 5:
        return {"label": "Base", "reason": f"Z1+2 {z1_z2_pct}% >= 85%, Z3+4 {z3_z4_pct}% < 10%, Z5+ {z5_plus_pct}% < 5%"}

    # 6. Unique: distribution doesn't fit any known pattern
    return {"label": "Unique", "reason": f"No pattern matched (Z1+2={z1_z2_pct}%, Z3+4={z3_z4_pct}%, Z5+={z5_plus_pct}%)"}


def _extract_weather(activity: dict) -> dict | None:
    """Extract weather-service fields from an activity.

    Returns a dict with average_weather_temp, average_feels_like and max_rain,
    or None if no weather data is available.
    """
    temp = activity.get("average_weather_temp")
    feels_like = activity.get("average_feels_like")
    max_rain = activity.get("max_rain")
    if temp is None and feels_like is None and max_rain is None:
        return None
    return {
        "average_weather_temp": temp,
        "average_feels_like": feels_like,
        "max_rain": max_rain,
    }


def _first_present(activity: dict, keys: tuple[str, ...]) -> int | float | None:
    """Return the first non-null value from activity for the given keys."""
    for key in keys:
        value = activity.get(key)
        if value is not None:
            return value
    return None


def _extract_heart_rate(activity: dict) -> tuple[int | float | None, int | float | None]:
    """Extract avg/max heart rate from possible API field variants."""
    avg_hr = _first_present(
        activity,
        ("average_heartrate", "avg_heartrate", "avg_hr", "heartrate_avg", "average_hr"),
    )
    max_hr = _first_present(
        activity,
        ("max_heartrate", "max_hr", "heartrate_max", "maximum_heartrate", "maximum_hr"),
    )
    return avg_hr, max_hr


def _extract_training_load_state(activity: dict) -> dict:
    """Post-activity CTL/ATL/form as reported by intervals.icu for this activity."""
    ctl = _optional_float(activity.get("icu_ctl"))
    atl = _optional_float(activity.get("icu_atl"))
    form_absolute = ctl - atl if ctl is not None and atl is not None else None
    return {
        "ctl": round(ctl, 1) if ctl is not None else None,
        "ctl_delta": None,
        "atl": round(atl, 1) if atl is not None else None,
        "atl_delta": None,
        "form_absolute": round(form_absolute, 1) if form_absolute is not None else None,
        "form_absolute_delta": None,
    }


def _optional_float(value: object) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _run_speed(activity: dict, field: str) -> float | None:
    """Speed in m/s for a run source field, or None when it is not a usable pace."""
    for key in _RUN_SOURCE_KEYS[field]:
        speed = activity.get(key)
        if _pace_per_km(speed) is not None:
            return _finite_number(speed)
    return None


def _run_load_source(activity: dict) -> str | None:
    """Name the load model whose value intervals.icu used as training load."""
    training_load = _finite_number(
        _first_present(activity, _RUN_SOURCE_KEYS["training_load"])
    )
    if training_load is None:
        return None
    best_source = None
    best_diff = None
    for source, keys in _RUN_LOAD_SOURCE_KEYS.items():
        load = _finite_number(_first_present(activity, keys))
        if load is None:
            continue
        diff = abs(load - training_load)
        if diff <= _RUN_LOAD_MATCH_TOLERANCE and (best_diff is None or diff < best_diff):
            best_source, best_diff = source, diff
    return best_source


def _extract_run_fields(activity: dict) -> dict:
    """Ready-to-read distance, pace and load-source fields for run activities."""
    distance = _finite_number(_first_present(activity, _RUN_SOURCE_KEYS["distance"]))
    if distance is not None and distance < 0:
        distance = None
    elevation_gain = _finite_number(
        _first_present(activity, _RUN_SOURCE_KEYS["elevation_gain"])
    )
    if elevation_gain is not None and elevation_gain < 0:
        elevation_gain = None

    pace_speed = _run_speed(activity, "pace")
    if pace_speed is None and distance is not None:
        moving_time = _finite_number(
            _first_present(activity, _RUN_SOURCE_KEYS["moving_time"])
        )
        if moving_time is not None and moving_time > 0:
            computed_speed = distance / moving_time
            if _pace_per_km(computed_speed) is not None:
                pace_speed = computed_speed
    gap_speed = _run_speed(activity, "gap")
    threshold_speed = _run_speed(activity, "threshold_pace")
    effort_speed = gap_speed if gap_speed is not None else pace_speed

    return {
        "distance_km": round(distance / 1000, 2) if distance is not None else None,
        "elevation_gain_m": round(elevation_gain) if elevation_gain is not None else None,
        "avg_pace_per_km": _pace_per_km(pace_speed),
        "gap_per_km": _pace_per_km(gap_speed),
        "threshold_pace_per_km": _pace_per_km(threshold_speed),
        "gap_intensity_pct": (
            round(effort_speed / threshold_speed * 100, 1)
            if effort_speed is not None and threshold_speed is not None
            else None
        ),
        "load_source": _run_load_source(activity),
    }


def extract_fields(
    activity: dict,
    wbal_summary: dict | None = None,
    power_curve: dict | None = None,
    interval_hr_analysis: dict | None = None,
    dfa_a1_summary: dict | None = None,
) -> dict:
    if activity.get("type") in _SWIM_ACTIVITY_TYPES:
        avg_hr, max_hr = _extract_heart_rate(activity)
        training_load_state = _extract_training_load_state(activity)
        return {
            "id": activity.get("id"),
            "type": activity.get("type"),
            "date": (activity.get("start_date_local") or "")[:10],
            "name": activity.get("name"),
            "duration_hours": round((activity.get("moving_time") or 0) / 3600, 2),
            "training_load": activity.get("icu_training_load"),
            **training_load_state,
            "avg_hr": avg_hr,
            "max_hr": max_hr,
            "rpe": activity.get("icu_rpe"),
            "tags": activity.get("tags") or [],
            "notes": activity.get("description") or None,
        }
    if activity.get("type") in _STRENGTH_ACTIVITY_TYPES:
        training_load_state = _extract_training_load_state(activity)
        return {
            "id": activity.get("id"),
            "type": activity.get("type"),
            "date": (activity.get("start_date_local") or "")[:10],
            "name": activity.get("name"),
            "duration_hours": round((activity.get("moving_time") or 0) / 3600, 2),
            "training_load": activity.get("icu_training_load"),
            "ctl": training_load_state["ctl"],
            "atl": training_load_state["atl"],
            "form_absolute": training_load_state["form_absolute"],
            "rpe": activity.get("icu_rpe"),
            "tags": activity.get("tags") or [],
            "notes": activity.get("description") or None,
        }

    avg_hr, max_hr = _extract_heart_rate(activity)
    w_prime = _activity_w_prime(activity)
    max_wbal_depletion = activity.get("icu_max_wbal_depletion")
    interval_summary = activity.get("interval_summary")
    zone_dist = _zone_distribution(_activity_zone_times(activity))
    duration_hours = (activity.get("moving_time") or 0) / 3600
    ride_class = classify_ride(
        zone_dist["z1_z2_pct"], zone_dist["z3_z4_pct"], zone_dist["z5_plus_pct"]
    )
    has_power_data = _has_power_data(activity)
    result = {
        "id": activity.get("id"),
        "type": activity.get("type"),
        "date": (activity.get("start_date_local") or "")[:10],
        "name": activity.get("name"),
        "duration_hours": round(duration_hours, 2),
        "training_load": activity.get("icu_training_load"),
        **_extract_training_load_state(activity),
        "avg_hr": avg_hr,
        "max_hr": max_hr,
        "training_distribution": ride_class["label"] if ride_class else None,
        "training_distribution_reason": ride_class["reason"] if ride_class else None,
        "z1_z2_pct": zone_dist["z1_z2_pct"],
        "z3_z4_pct": zone_dist["z3_z4_pct"],
        "z5_plus_pct": zone_dist["z5_plus_pct"],
        "interval_summary": interval_summary,
        "rpe": activity.get("icu_rpe"),
        "carbs_used_g": activity.get("carbs_used"),
        "carbs_ingested_g": activity.get("carbs_ingested"),
        "tags": activity.get("tags") or [],
        "notes": activity.get("description") or None,
        "weather": _extract_weather(activity),
    }
    if activity.get("type") in _RUN_ACTIVITY_TYPES:
        result.update(_extract_run_fields(activity))
    if _should_include_decoupling(activity):
        decoupling_value = activity.get("decoupling")
        result["decoupling"] = decoupling_value
        result["decoupling_label"] = (
            _classify_decoupling(
                float(decoupling_value),
                duration_hours=duration_hours,
                training_distribution=ride_class["label"] if ride_class else None,
            )
            if decoupling_value is not None
            else None
        )
    if has_power_data and interval_hr_analysis is not None:
        result["interval_hr_analysis"] = interval_hr_analysis
    # Omitted entirely when no hrv stream exists or the ride failed the gate,
    # consistent with how decoupling is left out for activities without power.
    if dfa_a1_summary is not None:
        result["dfa_a1_summary"] = dfa_a1_summary
    if has_power_data:
        result.update({
            "activity_ftp": activity.get("icu_ftp"),
            "activity_eftp": activity.get("icu_pm_ftp"),
            "avg_power": activity.get("icu_average_watts"),
            "norm_power": activity.get("icu_weighted_avg_watts"),
            "polarization_index": activity.get("polarization_index"),
            "w_prime_j": w_prime,
            "w_prime_bal_drop_j": max_wbal_depletion,
            "w_prime_bal_min_j": (
                w_prime - max_wbal_depletion
                if w_prime is not None and max_wbal_depletion is not None
                else None
            ),
            "w_prime_usage_pct": (
                round(max_wbal_depletion / w_prime * 100, 1)
                if w_prime and max_wbal_depletion is not None
                else None
            ),
            "power_curve": power_curve,
            "wbal_summary": wbal_summary,
        })
    return result


def _add_training_load_deltas(activities: list[dict]) -> None:
    for index, activity in enumerate(activities):
        previous = activities[index + 1] if index + 1 < len(activities) else None
        for field in ("ctl", "atl", "form_absolute"):
            current_value = activity.get(field)
            previous_value = previous.get(field) if previous is not None else None
            activity[f"{field}_delta"] = (
                round(current_value - previous_value, 1)
                if current_value is not None and previous_value is not None
                else None
            )


def main() -> None:
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    output_file = OUTPUT_DIR / f"coach_input_{monday.isoformat()}.json"
    activities = load_data()
    rides = filter_activities(activities)
    # Newest activities first so consumers with truncated outputs still see the latest rides.
    rides.sort(key=lambda a: (a.get("start_date_local") or ""), reverse=True)
    output = []
    dfa_a1_budget = MAX_DFA_A1_ANALYSES_PER_RUN
    for a in rides:
        if a.get("type") in _STRENGTH_ACTIVITY_TYPES:
            output.append(extract_fields(a))
            continue

        zone_dist = _zone_distribution(_activity_zone_times(a))
        ride_class = classify_ride(
            zone_dist["z1_z2_pct"], zone_dist["z3_z4_pct"], zone_dist["z5_plus_pct"]
        )
        needs_wbal = _needs_wbal(a, zone_dist["z5_plus_pct"]) and _wbal_inputs(a) is not None
        needs_dfa_a1 = dfa_a1_budget > 0 and _needs_dfa_a1(
            a, ride_class["label"] if ride_class else None
        )

        # One stream request serves both analyses; request only the needed types.
        streams = None
        if needs_wbal or needs_dfa_a1:
            stream_types = ["time", "watts"]
            if needs_dfa_a1:
                stream_types += ["hrv", "heartrate"]
            streams = _fetch_streams(a, stream_types)

        wbal_summary = None
        if needs_wbal:
            print(f"  Computing W'bal for {a.get('name', a.get('id'))} …")
            wbal_summary = _compute_wbal_summary(a, streams)
        dfa_a1_summary = None
        if needs_dfa_a1:
            dfa_a1_budget -= 1
            print(f"  Computing DFA a1 for {a.get('name', a.get('id'))} …")
            dfa_a1_summary = _compute_dfa_a1_summary(a, streams)

        power_curve = _fetch_power_curve(a)
        interval_hr_analysis = _fetch_interval_hr_analysis(a) if _has_power_data(a) else None
        output.append(
            extract_fields(
                a,
                wbal_summary=wbal_summary,
                power_curve=power_curve,
                interval_hr_analysis=interval_hr_analysis,
                dfa_a1_summary=dfa_a1_summary,
            )
        )

    _add_training_load_deltas(output)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(output, indent=2))

    total_load = sum(a["training_load"] or 0 for a in output)
    print(f"Rides:       {len(output)}")
    print(f"Total load:  {total_load}")
    print(f"Saved to:    {output_file}")

    analyze_script = Path(__file__).resolve().parent / "analyze_week.py"
    result = subprocess.run([sys.executable, str(analyze_script)], check=False)
    if result.returncode != 0:
        print(f"Warning: analyze_week.py exited with code {result.returncode}.")
        sys.exit(result.returncode)


if __name__ == "__main__":
    main()
