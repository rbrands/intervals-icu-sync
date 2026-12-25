"""Deterministic completeness and consistency checks, without coaching advice."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, ValidationError, ValidationInfo, field_validator

from .activity_types import FUELING_EXCLUDED_ACTIVITY_TYPES, RUN_ACTIVITY_TYPES
from .strength import CANONICAL_STRENGTH_TAGS, STRENGTH_ADAPTATION_TAG


Status = Literal["OK", "Warning", "Missing"]
STRENGTH_TYPE = "WeightTraining"
RUN_SETTINGS_WINDOW_DAYS = 28
Number = int | float


class _InputModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore", allow_inf_nan=False)


class _Point(_InputModel):
    watts: Number | None = None


class _Profile(_InputModel):
    p20min: _Point | None = None
    period_days: int | None = None


class _RunSettings(_InputModel):
    lthr: Number | None = None


class _Metrics(_InputModel):
    ftp: Number | None = None
    rolling_ftp: Number | None = None
    eftp: Number | None = None
    w_prime: Number | None = None
    rolling_w_prime: Number | None = None
    lthr: Number | None = None
    run: _RunSettings | None = None
    resting_hr: Number | None = None
    hrv: Number | None = None
    sleep_secs: Number | None = None
    power_profile: _Profile | None = None


def _iso_date(value: str) -> str:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Expected an ISO date in YYYY-MM-DD format") from None
    if parsed.isoformat() != value:
        raise ValueError("Expected an ISO date in YYYY-MM-DD format")
    return value


class _PlanEntry(_InputModel):
    week: str | None = None
    phase: str | None = None

    @field_validator("week")
    @classmethod
    def validate_week(cls, value: str | None) -> str | None:
        return _iso_date(value) if value is not None else None


class _Strength(_InputModel):
    current_phase: str | None = None
    tagging_reminder_needed: bool | None = None


class _Running(_InputModel):
    runs_per_7d_last_6: list[int] | None = None


class _Summary(_InputModel):
    training_plan: list[_PlanEntry] | None = None
    strength: _Strength | None = None
    running: _Running | None = None


class _Activity(_InputModel):
    date: str
    id: str | int | None = None
    name: str | None = None
    type: str | None = None
    tags: list[str] | None = None
    strength_phase: Literal["adaptation", "transition", "maximum", "maintenance"] | None = None
    strength_phase_source: Literal["activity", "planned", "planned_week", "inferred", "none"] | None = None
    strength_tagging_reminder_needed: bool | None = None
    rpe: Number | None = None
    carbs_ingested_g: Number | None = None

    @field_validator("date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        return _iso_date(value)

    @field_validator("strength_phase_source")
    @classmethod
    def validate_phase_source(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value == "inferred" and info.data.get("strength_phase") is None:
            raise ValueError("An inferred strength session must have a strength_phase")
        return value


class _HistoryEntry(_InputModel):
    weekly_load_target: Number | None = None


class _AthleteData(_InputModel):
    current_date: str
    week_starting: str
    lookback_days: int = Field(ge=1)
    metrics: _Metrics | None = None
    week_summary: _Summary | None = None
    activities: list[_Activity] | None = None
    training_load_history: list[_HistoryEntry] | None = None

    @field_validator("current_date", "week_starting")
    @classmethod
    def validate_date(cls, value: str) -> str:
        return _iso_date(value)


class QualityCheck(TypedDict):
    area: str
    status: Status
    explanation: str
    evidence: dict[str, Any]
    context: list[str]


class QualityReport(TypedDict):
    current_date: str
    week_starting: str
    lookback_days: int
    checks: list[QualityCheck]
    overall: Literal["Good", "Partial", "Limited"]
    non_ok_count: int
    suggested_fix: str
    report_text: str


def _check(
    area: str, status: Status, explanation: str, **evidence: Any
) -> QualityCheck:
    return {
        "area": area,
        "status": status,
        "explanation": explanation,
        "evidence": evidence,
        "context": [],
    }


def _comparison(
    area: str, baseline: Number | None, estimates: dict[str, Number | None]
) -> QualityCheck:
    unavailable = []
    differences: dict[str, float] = {}
    statuses: list[Status] = []
    for name, value in estimates.items():
        if baseline is None or baseline <= 0 or value is None or value <= 0:
            unavailable.append(name)
            statuses.append("Missing")
            continue
        delta = abs(Decimal(str(value)) - Decimal(str(baseline))) * 100 / Decimal(str(baseline))
        differences[name] = float(delta)
        statuses.append("Missing" if delta > 20 else "Warning" if delta >= 10 else "OK")
    status: Status = (
        "Missing" if "Missing" in statuses else "Warning" if "Warning" in statuses else "OK"
    )
    details = [f"{name} differs by {delta:.2f}%" for name, delta in differences.items()]
    if unavailable:
        details.append("missing or non-positive comparison values: " + ", ".join(unavailable))
    if any(delta > 20 for delta in differences.values()):
        details.append("inconsistent (>20%)")
    impact = (
        "FTP-based zones and load assessments lack a reliable reference."
        if area == "ftp_consistency"
        else "Anaerobic capacity and W' depletion assessments lack a reliable reference."
    )
    explanation = "; ".join(details) + "."
    if status != "OK":
        explanation += " " + impact
    return _check(
        area, status, explanation,
        baseline=baseline, estimates=estimates, difference_pct=differences,
        unavailable_comparisons=unavailable,
    )


_LABELS = {
    "season_plan": "Season plan / macrocycle",
    "ftp_consistency": "FTP consistency",
    "w_prime_consistency": "W' consistency",
    "wellness_tracking": "Wellness tracking",
    "recent_activity_density": "Recent activity density",
    "activity_feedback": "Activity feedback tracking",
    "load_target_history": "Load target history",
    "strength_untagged": "Strength tagging",
    "run_settings": "Run settings",
}

_STRENGTH_UNRESOLVED_FIX = (
    "Tag the session with a strength-<phase> tag so it counts toward the phase."
)

_FIXES = {
    "season_plan": "Set up or update the season plan phase in intervals.icu for the current and next week.",
    "wellness_tracking": "Connect a wellness tracker or record recovery signals.",
    "ftp_consistency": "Verify the configured FTP and the availability of its comparison estimates.",
    "w_prime_consistency": "Verify the configured W' and the availability of its rolling estimate.",
    "run_settings": (
        "Set a run threshold heart rate in the intervals.icu Run sport settings. "
        "Starting point: cycling threshold heart rate plus about 5-10 bpm, or the "
        "lactate threshold estimate from your watch; refine it after a few weeks of "
        "regular running."
    ),
    "activity_feedback": "Record RPE for recent rides, runs and swims and carbohydrate intake for rides.",
    "recent_activity_density": "Check that recent activities are synced and included in the export.",
    "load_target_history": "Add weekly load targets to the season plan for historical comparisons.",
    "strength_untagged": (
        "Untagged strength sessions are counted as the current phase. "
        "Tag a session only if it was a different phase."
    ),
}


def _is_untagged_strength(activity: _Activity) -> bool:
    tags = {tag.lower() for tag in activity.tags or []}
    return activity.type == STRENGTH_TYPE and not (tags & CANONICAL_STRENGTH_TAGS)


def _strength_untagged(
    strength: _Strength | None, activities: list[_Activity], window_start: date, today: date
) -> QualityCheck:
    needed = bool(strength and strength.tagging_reminder_needed)
    phase = strength.current_phase if strength and strength.current_phase else None
    suggested_tag = f"strength-{phase}" if phase else STRENGTH_ADAPTATION_TAG
    candidates = [
        activity
        for activity in sorted(activities, key=lambda activity: activity.date)
        if window_start <= date.fromisoformat(activity.date) <= today
        and _is_untagged_strength(activity)
        and activity.strength_phase_source not in ("activity", "planned", "planned_week")
        and activity.strength_tagging_reminder_needed is not False
    ]
    untagged = []
    unresolved = []
    inferred = []
    for activity in candidates:
        entry = {"date": activity.date, "name": activity.name, "id": activity.id}
        label = f"{activity.date} {activity.name or 'unnamed'} (id {activity.id})"
        if activity.strength_phase_source is not None:
            entry["phase_source"] = activity.strength_phase_source
            entry["phase"] = activity.strength_phase
        if activity.strength_phase_source == "inferred":
            inferred.append(
                f"{label}: counted as {activity.strength_phase} - "
                "tag the session if it was a different phase."
            )
        else:
            unresolved.append(label)
        untagged.append(entry)
    if not needed:
        explanation = (
            "No completed strength session in the current or previous ISO week needs a "
            "phase tag."
        )
    else:
        explanations = []
        if unresolved:
            listed = "; ".join(unresolved)
            explanations.append(
                "Completed WeightTraining activities in the current or previous ISO week have "
                "no canonical strength phase tag and no planned strength event in that week"
                + f": {listed}. Suggested tag: {suggested_tag}. {_STRENGTH_UNRESOLVED_FIX}"
            )
        if not candidates:
            explanations.append(
                "The affected strength activities are outside the exported activity list. "
                + (_STRENGTH_UNRESOLVED_FIX if phase is None else _FIXES["strength_untagged"])
            )
        explanations.extend(inferred)
        explanation = " ".join(explanations)
    return _check(
        "strength_untagged", "Warning" if needed else "OK", explanation,
        tagging_reminder_needed=needed, untagged_activities=untagged if needed else [],
        suggested_tag=suggested_tag, current_phase=phase,
        window_start=window_start.isoformat(), window_end=today.isoformat(),
    )


def _run_settings(
    metrics: _Metrics,
    running: _Running | None,
    lookback_activities: list[_Activity],
    today: date,
) -> QualityCheck | None:
    """Check the run threshold heart rate; None when the athlete has no recent run."""
    window_start = today - timedelta(days=RUN_SETTINGS_WINDOW_DAYS - 1)
    exported_runs = sum(
        activity.type in RUN_ACTIVITY_TYPES
        and date.fromisoformat(activity.date) >= window_start
        for activity in lookback_activities
    )
    recent_windows = (
        (running.runs_per_7d_last_6 or [])[-(RUN_SETTINGS_WINDOW_DAYS // 7):] if running else []
    )
    runs_last_28d = max(exported_runs, sum(count for count in recent_windows if count > 0))
    if not runs_last_28d:
        return None

    run_lthr = metrics.run.lthr if metrics.run else None
    cycling_lthr = metrics.lthr
    if run_lthr is None or run_lthr <= 0:
        status: Status = "Warning"
        explanation = (
            "No run threshold heart rate is set; run heart rate zones and run load "
            "fall back to unsuitable values. " + _FIXES["run_settings"]
        )
    else:
        status = "OK"
        explanation = "A run threshold heart rate is set."
        if cycling_lthr is not None and run_lthr == cycling_lthr:
            explanation += (
                " It equals the cycling threshold heart rate; identical values usually "
                "mean the cycling value was copied, and run threshold heart rate is "
                "typically a few beats higher."
            )
    return _check(
        "run_settings", status, explanation,
        run_lthr=run_lthr, cycling_lthr=cycling_lthr, runs_last_28d=runs_last_28d,
    )


def check_athlete_data(athlete_data: dict[str, Any]) -> QualityReport:
    """Check supplied data; malformed structure raises ValueError, not a quality status."""
    try:
        data = _AthleteData.model_validate(athlete_data)
    except ValidationError as exc:
        errors = "; ".join(
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
            for error in exc.errors(include_input=False, include_context=False, include_url=False)
        )
        raise ValueError(f"Invalid athlete_data: {errors}") from None

    today = date.fromisoformat(data.current_date)
    monday = today - timedelta(days=today.weekday())
    if data.week_starting != monday.isoformat():
        raise ValueError("Invalid athlete_data: week_starting must be the Monday of current_date")
    try:
        lower = today - timedelta(days=data.lookback_days)
    except OverflowError:
        raise ValueError("Invalid athlete_data: lookback_days exceeds the supported date range") from None
    activities = [
        activity for activity in data.activities or []
        if lower <= date.fromisoformat(activity.date) <= today
    ]
    metrics = data.metrics or _Metrics()
    plan = data.week_summary.training_plan if data.week_summary else None
    current_week = date.fromisoformat(data.week_starting)
    next_week = current_week + timedelta(days=7)
    current_entry = next((entry for entry in plan or [] if entry.week == data.week_starting), None)
    next_entry = next((entry for entry in plan or [] if entry.week == next_week.isoformat()), None)
    has_current_phase = bool(current_entry and current_entry.phase and current_entry.phase.strip())
    has_next_phase = bool(next_entry and next_entry.phase and next_entry.phase.strip())
    phase_count = sum((has_current_phase, has_next_phase))
    season_plan_status: Status = (
        "OK" if phase_count == 2 else "Warning" if phase_count == 1 else "Missing"
    )
    missing_phases = [
        week for week, has_phase in (
            (data.week_starting, has_current_phase),
            (next_week.isoformat(), has_next_phase),
        ) if not has_phase
    ]
    season_plan_explanation = (
        f"Macrocycle phase is available for the current week ({data.week_starting}) "
        f"and next week ({next_week.isoformat()})."
        if not missing_phases else
        "Macrocycle phase is missing for " + ", ".join(missing_phases) +
        "; week entries and day constraints without a phase do not establish a season plan "
        "for those weeks."
    )
    checks = [_check(
        "season_plan", season_plan_status, season_plan_explanation,
        entries=len(plan or []),
        current_week_present=current_entry is not None,
        next_week_present=next_entry is not None,
        current_week_phase_present=has_current_phase,
        next_week_phase_present=has_next_phase,
        current_week=data.week_starting,
        next_week=next_week.isoformat(),
    )]
    ftp = _comparison(
        "ftp_consistency", metrics.ftp,
        {"rolling_ftp": metrics.rolling_ftp, "eftp": metrics.eftp},
    )
    profile = metrics.power_profile
    watts = profile.p20min.watts if profile and profile.p20min else None
    if metrics.ftp is not None and metrics.ftp > 0 and watts is not None and watts > 0:
        implied = Decimal(str(watts)) * Decimal("0.95")
        lower_pct = (Decimal(str(metrics.ftp)) - implied) * 100 / Decimal(str(metrics.ftp))
        ftp["evidence"]["p20min_implied_ftp"] = float(implied)
        ftp["evidence"]["p20min_period_days"] = profile.period_days if profile else None
        if lower_pct > 20:
            window = f"{profile.period_days}-day" if profile and profile.period_days else "available"
            ftp["context"].append(
                f"95% of best 20-minute power in the {window} window is {float(lower_pct):.2f}% "
                "below FTP; this may reflect no sustained maximal effort in the window "
                "(especially for sprint/puncheur riders), not a data error."
            )
    checks.append(ftp)
    checks.append(_comparison(
        "w_prime_consistency", metrics.w_prime, {"rolling_w_prime": metrics.rolling_w_prime},
    ))
    wellness_fields = [
        name for name in ("resting_hr", "hrv", "sleep_secs")
        if getattr(metrics, name) is not None
    ]
    checks.append(_check(
        "wellness_tracking", "OK" if wellness_fields else "Missing",
        "At least one recovery signal is recorded." if wellness_fields else
        "No resting HR, HRV or sleep is recorded; recovery-signal input is unavailable "
        "and load-based CTL/ATL/TSB assessments must carry that limitation.",
        recorded_fields=wellness_fields,
    ))
    count = len(activities)
    checks.append(_check(
        "recent_activity_density", "OK" if count >= 3 else "Warning" if count else "Missing",
        f"{count} activities are present in the lookback window." + (
            " Recent-load and intensity-distribution assessments have low confidence."
            if count < 3 else ""
        ),
        activity_count=count, window_start=lower.isoformat(), window_end=today.isoformat(),
    ))
    # RPE and carbohydrate intake are optional for strength sessions (decision D6).
    # RPE is expected for rides, runs and swims, carbohydrate intake for rides only.
    rpe_activities = [
        activity for activity in activities if activity.type != STRENGTH_TYPE
    ]
    carbs_activities = [
        activity for activity in rpe_activities
        if activity.type not in FUELING_EXCLUDED_ACTIVITY_TYPES
    ]
    rpe_applicable = len(rpe_activities)
    carbs_applicable = len(carbs_activities)
    strength_count = count - rpe_applicable
    rpe_count = sum(activity.rpe is not None for activity in rpe_activities)
    carbs_count = sum(activity.carbs_ingested_g is not None for activity in carbs_activities)
    groups = ((rpe_count, rpe_applicable), (carbs_count, carbs_applicable))
    feedback_status: Status = (
        "Missing" if not count else
        "Missing" if any(size and not recorded for recorded, size in groups) else
        "OK" if all(recorded == size for recorded, size in groups) else "Warning"
    )
    checks.append(_check(
        "activity_feedback", feedback_status,
        f"RPE is recorded for {rpe_count}/{rpe_applicable} applicable activities (rides, "
        f"runs and swims) and carbohydrate intake for {carbs_count}/{carbs_applicable} rides. "
        "Runs and swims are excluded from carbohydrate tracking and strength activities from both "
        f"(strength activities excluded: {strength_count})." + (
            " Subjective exertion and actual fueling cannot be reliably compared with load."
            if feedback_status != "OK" else ""
        ),
        activity_count=count, applicable_activities=rpe_applicable,
        rpe_applicable_activities=rpe_applicable,
        carbs_applicable_activities=carbs_applicable,
        strength_activities_excluded=strength_count,
        rpe_recorded=rpe_count, carbs_recorded=carbs_count,
    ))
    target_count = sum(
        entry.weekly_load_target is not None for entry in data.training_load_history or []
    )
    checks.append(_check(
        "load_target_history", "OK" if target_count else "Missing",
        "At least one historical weekly load target is available." if target_count else
        "No historical weekly load target is available; target-versus-achievement trends "
        "cannot be assessed, as is expected when a season plan is missing.",
        recorded_targets=target_count,
    ))
    checks.append(_strength_untagged(
        data.week_summary.strength if data.week_summary else None,
        data.activities or [], current_week - timedelta(days=7), today,
    ))
    # Only athletes with a recent run get this area; cyclists see no extra row.
    run_settings = _run_settings(
        metrics, data.week_summary.running if data.week_summary else None, activities, today,
    )
    if run_settings is not None:
        checks.append(run_settings)
    non_ok = [check for check in checks if check["status"] != "OK"]
    overall: Literal["Good", "Partial", "Limited"] = (
        "Good" if not non_ok else "Partial" if len(non_ok) <= 2 else "Limited"
    )
    # Prefer missing/inconsistent data, then a fixed priority headed by the season
    # plan, which can also restore historical targets; strength tagging comes last.
    priority = list(_FIXES)
    first = min(
        non_ok, key=lambda check: (check["status"] != "Missing", priority.index(check["area"])),
        default=None,
    )
    fix = _FIXES[first["area"]] if first else "No data-quality fix is required."
    if first and first["area"] == "strength_untagged":
        entries = first["evidence"]["untagged_activities"]
        has_inferred = any(entry.get("phase_source") == "inferred" for entry in entries)
        has_unresolved = any(entry.get("phase_source") != "inferred" for entry in entries)
        if not entries:
            has_unresolved = first["evidence"]["current_phase"] is None
            has_inferred = not has_unresolved
        fix = " ".join(
            text for needed, text in (
                (has_inferred, _FIXES["strength_untagged"]),
                (has_unresolved, _STRENGTH_UNRESOLVED_FIX),
            ) if needed
        )
    lines = [
        f"{_LABELS[check['area']]}: {check['status']} - {check['explanation']}"
        + (" Context: " + " ".join(check["context"]) if check["context"] else "")
        for check in checks
    ]
    lines.append(f"Overall data completeness: {overall}. {fix}")
    return {
        "current_date": data.current_date, "week_starting": data.week_starting,
        "lookback_days": data.lookback_days, "checks": checks, "overall": overall,
        "non_ok_count": len(non_ok), "suggested_fix": fix, "report_text": "\n".join(lines),
    }


def check_athlete_data_payload(athlete_data: str) -> QualityReport:
    """Parse existing JSON and return a native structured report."""
    try:
        payload = json.loads(athlete_data)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid athlete_data JSON at line {exc.lineno}, column {exc.colno}") from None
    if not isinstance(payload, dict):
        raise ValueError("Invalid athlete_data: expected a JSON object")
    return check_athlete_data(payload)


def check_athlete_data_json(athlete_data: str) -> str:
    """Accept existing JSON and serialize the report for console/file output."""
    return json.dumps(check_athlete_data_payload(athlete_data), ensure_ascii=False, allow_nan=False)
