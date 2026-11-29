"""Shared running pace conversion (speed in m/s -> "m:ss" per km).

Used by prepare_activities_for_coach.py and get_metrics.py.
"""

import math

MAX_PACE_SECONDS_PER_KM = 30 * 60


def finite_number(value: object) -> float | None:
    """Return value as a finite float; None for non-numeric input."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def pace_per_km(speed_mps: object) -> str | None:
    """Convert a speed in m/s to a "m:ss" pace per km.

    Returns None for missing, non-numeric, zero or negative speeds and for
    anything slower than 30:00/km (standing or sensor noise, not a pace).
    """
    speed = finite_number(speed_mps)
    if speed is None or speed <= 0:
        return None
    seconds_per_km = 1000 / speed
    if not math.isfinite(seconds_per_km):
        return None
    seconds = round(seconds_per_km)
    if seconds > MAX_PACE_SECONDS_PER_KM:
        return None
    return f"{seconds // 60}:{seconds % 60:02d}"
