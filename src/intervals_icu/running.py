"""Deterministic running status from a compact run history (pure functions, no I/O).

The rules and thresholds are documented in docs/running.md.
"""

from collections.abc import Iterable
from datetime import date, timedelta

from intervals_icu.activity_types import RUN_ACTIVITY_TYPES

RUN_HISTORY_WEEKS = 8
RUN_ESTABLISHED_WINDOWS = 6
RUN_ESTABLISHED_MIN_WEEKS = 5
RUN_BUILDING_WINDOWS = 4
RUN_BUILDING_MIN_WEEKS = 2
RUN_SUMMARY_WINDOWS = 6
RUN_LONGEST_RUN_DAYS = 28

RUN_STATUS_ESTABLISHED = "established"
RUN_STATUS_BUILDING = "building"
RUN_STATUS_RETURNING = "returning"

_WINDOW_DAYS = 7


def _window(day: date, as_of: date) -> int | None:
    """Rolling 7-day window of a day counted back from as_of; None for later days.

    Window 0 is the 7 days ending on as_of, window 1 the 7 days before that.
    """
    age = (as_of - day).days
    return age // _WINDOW_DAYS if age >= 0 else None


def _windows_with_runs(run_dates: Iterable[date], as_of: date) -> set[int]:
    windows = {_window(day, as_of) for day in run_dates}
    return {window for window in windows if window is not None and window < RUN_HISTORY_WEEKS}


def _count_below(windows: set[int], limit: int) -> int:
    return sum(1 for window in windows if window < limit)


def run_status(run_dates: Iterable[date], as_of: date) -> str | None:
    """Classify the athlete's running routine on as_of; None without a recent run."""
    windows = _windows_with_runs(run_dates, as_of)
    if _count_below(windows, RUN_ESTABLISHED_WINDOWS) >= RUN_ESTABLISHED_MIN_WEEKS:
        return RUN_STATUS_ESTABLISHED
    if _count_below(windows, RUN_BUILDING_WINDOWS) >= RUN_BUILDING_MIN_WEEKS:
        return RUN_STATUS_BUILDING
    if windows:
        return RUN_STATUS_RETURNING
    return None


def run_status_before(run_dates: Iterable[date], run_date: date) -> str:
    """Running status the athlete had going into the run on run_date.

    Only runs strictly before run_date count, evaluated on the day before it.
    A run without an earlier run in the history window is a first run and
    therefore "returning".
    """
    earlier = [day for day in run_dates if day < run_date]
    return run_status(earlier, run_date - timedelta(days=1)) or RUN_STATUS_RETURNING


def run_history_days(lookback_days: int = 0) -> int:
    """Days of run history needed for the summary and for annotating exported runs.

    A run that is lookback_days old still needs the established windows
    before it, so longer lookbacks extend the history beyond RUN_HISTORY_WEEKS.
    """
    return max(
        RUN_HISTORY_WEEKS * _WINDOW_DAYS,
        lookback_days + RUN_ESTABLISHED_WINDOWS * _WINDOW_DAYS,
    )


def _activity_date(activity: dict) -> date | None:
    value = activity.get("start_date_local") or activity.get("date")
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _minutes(activity: dict) -> float:
    moving_time = activity.get("moving_time")
    if (
        isinstance(moving_time, bool)
        or not isinstance(moving_time, (int, float))
        or not 0 <= moving_time < float("inf")
    ):
        return 0.0
    try:
        return float(moving_time) / 60
    except OverflowError:
        return 0.0


def _load(activity: dict) -> float:
    load = activity.get("icu_training_load")
    if (
        isinstance(load, bool)
        or not isinstance(load, (int, float))
        or not -float("inf") < load < float("inf")
    ):
        return 0.0
    try:
        return float(load)
    except OverflowError:
        return 0.0


def run_sessions(activities: Iterable[object]) -> list[tuple[date, float, float]]:
    """Return (date, minutes, training load) of the runs in activity rows.

    Accepts raw and exported rows. Other activity types, Strava duplicates
    and rows without a date are skipped.
    """
    sessions = []
    for activity in activities:
        if not isinstance(activity, dict):
            continue
        if activity.get("type") not in RUN_ACTIVITY_TYPES or activity.get("source") == "STRAVA":
            continue
        run_date = _activity_date(activity)
        if run_date is not None:
            sessions.append((run_date, _minutes(activity), _load(activity)))
    return sessions


def _status_reason(status: str, windows: set[int], days_since_last_run: int) -> str:
    if status == RUN_STATUS_ESTABLISHED:
        count = _count_below(windows, RUN_ESTABLISHED_WINDOWS)
        return f"Runs in {count} of the last {RUN_ESTABLISHED_WINDOWS} weeks."
    count = _count_below(windows, RUN_BUILDING_WINDOWS)
    if count:
        return f"Runs in {count} of the last {RUN_BUILDING_WINDOWS} weeks."
    return (
        f"No run in the last {RUN_BUILDING_WINDOWS} weeks; "
        f"last run {days_since_last_run} days ago."
    )


def build_running_summary(run_history: Iterable[object], as_of: date) -> dict | None:
    """Build the compact week_summary.running block; None without a recent run."""
    history_days = RUN_HISTORY_WEEKS * _WINDOW_DAYS
    sessions = [
        (run_date, minutes)
        for run_date, minutes, _ in run_sessions(run_history)
        if 0 <= (as_of - run_date).days < history_days
    ]
    if not sessions:
        return None

    run_dates = [run_date for run_date, _ in sessions]
    status = run_status(run_dates, as_of)
    days_since_last_run = min((as_of - run_date).days for run_date in run_dates)
    runs = [0] * RUN_SUMMARY_WINDOWS
    minutes_per_window = [0.0] * RUN_SUMMARY_WINDOWS
    for run_date, minutes in sessions:
        window = _window(run_date, as_of)
        if window is not None and window < RUN_SUMMARY_WINDOWS:
            runs[window] += 1
            minutes_per_window[window] += minutes
    recent_minutes = [
        minutes for run_date, minutes in sessions
        if (as_of - run_date).days < RUN_LONGEST_RUN_DAYS
    ]
    return {
        "status": status,
        "status_reason": _status_reason(
            status, _windows_with_runs(run_dates, as_of), days_since_last_run
        ),
        "days_since_last_run": days_since_last_run,
        "runs_per_7d_last_6": runs[::-1],
        "run_minutes_per_7d_last_6": [round(minutes) for minutes in minutes_per_window[::-1]],
        "longest_run_minutes_last_28d": round(max(recent_minutes)) if recent_minutes else None,
    }


def annotate_run_status_before(
    activities: Iterable[object],
    run_history: Iterable[object],
) -> list:
    """Return copies of the activities with run_status_before set on every run.

    Accepts raw intervals.icu activities and exported activities alike, so the
    hard-session rules see the same status on both. The annotated runs
    themselves complete the history.
    """
    activities = list(activities)
    run_dates = {run_date for run_date, _, _ in run_sessions(run_history)}
    run_dates |= {run_date for run_date, _, _ in run_sessions(activities)}
    annotated = []
    for activity in activities:
        if not isinstance(activity, dict):
            annotated.append(activity)
            continue
        entry = dict(activity)
        run_date = _activity_date(entry)
        if entry.get("type") in RUN_ACTIVITY_TYPES and run_date is not None:
            entry["run_status_before"] = run_status_before(run_dates, run_date)
        annotated.append(entry)
    return annotated


def add_weekly_run_totals(
    weekly_history: Iterable[object],
    run_history: Iterable[object],
) -> list:
    """Return copies of weekly history entries with run load, sessions and time.

    Each entry covers the ISO week starting on its week_starting date. Weeks
    without runs get zeros. The run history must cover every listed week.
    """
    sessions = run_sessions(run_history)
    result = []
    for entry in weekly_history:
        week_start = _week_start(entry)
        if week_start is None:
            result.append(entry)
            continue
        week_end = week_start + timedelta(days=_WINDOW_DAYS - 1)
        week_runs = [
            (minutes, load)
            for run_date, minutes, load in sessions
            if week_start <= run_date <= week_end
        ]
        run_load = sum((load for _, load in week_runs), 0.0)
        result.append({
            **entry,
            "run_load": int(run_load) if run_load.is_integer() else round(run_load, 1),
            "run_sessions": len(week_runs),
            "run_time_hours": round(sum(minutes for minutes, _ in week_runs) / 60, 2),
        })
    return result


def _week_start(entry: object) -> date | None:
    if not isinstance(entry, dict) or not isinstance(entry.get("week_starting"), str):
        return None
    try:
        return date.fromisoformat(entry["week_starting"][:10])
    except ValueError:
        return None
