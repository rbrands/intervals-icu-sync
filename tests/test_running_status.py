"""Tests for the deterministic running status and its use on both hard-session paths."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from intervals_icu import client, running
from intervals_icu.week_data_schema import Activity, RunningSummary


def _load_module(module_name: str, relative_path: str):
    module_path = REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


analyze_week = _load_module("analyze_week_running_script", "scripts/analyze_week.py")
prepare_activities = _load_module(
    "prepare_activities_running_script", "scripts/prepare_activities_for_coach.py"
)
prepare_week = _load_module("prepare_week_running_script", "scripts/prepare_week_for_coach.py")
get_run_history = _load_module("get_run_history_script", "scripts/get_run_history.py")
fueling_analysis = _load_module("fueling_analysis_running_script", "scripts/fueling_analysis.py")

AS_OF = date(2026, 11, 29)  # a Sunday


def _days_ago(*ages: int, as_of: date = AS_OF) -> list[date]:
    return [as_of - timedelta(days=age) for age in ages]


def _history(*ages: int, as_of: date = AS_OF, minutes: int = 40) -> list[dict]:
    return [
        {
            "id": f"run-{age}",
            "type": "Run",
            "start_date_local": f"{(as_of - timedelta(days=age)).isoformat()}T07:00:00",
            "moving_time": minutes * 60,
            "distance": 6000,
            "icu_training_load": 30,
            "source": "GARMIN_CONNECT",
        }
        for age in ages
    ]


def _easy_raw_run(run_date: date, **overrides) -> dict:
    """A raw Base-distribution run that only the returning rule can make hard."""
    activity = {
        "id": "easy-run",
        "type": "Run",
        "source": "GARMIN_CONNECT",
        "name": "Easy run",
        "start_date_local": f"{run_date.isoformat()}T07:00:00",
        "moving_time": 2400,
        "icu_training_load": 30,
        "icu_zone_times": None,
        "icu_hr_zone_times": [2300, 100, 0, 0, 0, 0, 0],
        "average_heartrate": 135,
    }
    activity.update(overrides)
    return activity


class RunStatusTests(unittest.TestCase):
    def test_single_run_yesterday_is_returning(self):
        summary = running.build_running_summary(_history(1), AS_OF)

        self.assertEqual(summary["status"], "returning")
        self.assertEqual(summary["status_reason"], "Runs in 1 of the last 4 weeks.")
        self.assertEqual(summary["days_since_last_run"], 1)
        self.assertEqual(summary["runs_per_7d_last_6"], [0, 0, 0, 0, 0, 1])
        self.assertEqual(summary["run_minutes_per_7d_last_6"], [0, 0, 0, 0, 0, 40])
        self.assertEqual(summary["longest_run_minutes_last_28d"], 40)
        RunningSummary.model_validate(summary)

    def test_status_follows_rolling_window_rules(self):
        cases = (
            ("one run per week for six weeks", (1, 8, 15, 22, 29, 36), "established"),
            ("five of six windows", (1, 8, 15, 22, 36), "established"),
            ("windows 0 and 1 only", (2, 9), "building"),
            ("two-week break after regular running", (15, 22, 29, 36), "building"),
            ("formerly regular, last run 22 days ago", (22, 29, 36, 43, 50), "returning"),
            ("only an old run inside the history window", (55,), "returning"),
            ("no run in eight weeks", (56, 70), None),
            ("no run at all", (), None),
        )
        for label, ages, expected in cases:
            with self.subTest(label):
                self.assertEqual(running.run_status(_days_ago(*ages), AS_OF), expected)
                summary = running.build_running_summary(_history(*ages), AS_OF)
                if expected is None:
                    self.assertIsNone(summary)
                else:
                    self.assertEqual(summary["status"], expected)

    def test_status_reason_and_window_series(self):
        established = running.build_running_summary(_history(1, 3, 8, 15, 22, 29), AS_OF)
        self.assertEqual(established["status_reason"], "Runs in 5 of the last 6 weeks.")
        self.assertEqual(established["runs_per_7d_last_6"], [0, 1, 1, 1, 1, 2])
        self.assertEqual(established["run_minutes_per_7d_last_6"], [0, 40, 40, 40, 40, 80])

        building = running.build_running_summary(_history(15, 22, 29, 36), AS_OF)
        self.assertEqual(building["status_reason"], "Runs in 2 of the last 4 weeks.")
        self.assertEqual(building["days_since_last_run"], 15)

        history = _history(30, minutes=90) + _history(45, minutes=30)
        lapsed = running.build_running_summary(history, AS_OF)
        self.assertEqual(lapsed["status"], "returning")
        self.assertEqual(
            lapsed["status_reason"], "No run in the last 4 weeks; last run 30 days ago."
        )
        self.assertIsNone(lapsed["longest_run_minutes_last_28d"])
        self.assertEqual(lapsed["runs_per_7d_last_6"], [0, 1, 0, 0, 0, 0])

    def test_status_does_not_flip_between_sunday_and_monday(self):
        saturdays = [date(2026, 11, 21), date(2026, 11, 28)]
        sunday, monday = date(2026, 11, 29), date(2026, 11, 30)
        self.assertEqual((sunday.weekday(), monday.weekday()), (6, 0))

        self.assertEqual(running.run_status(saturdays, sunday), "building")
        self.assertEqual(running.run_status(saturdays, monday), "building")

    def test_summary_ignores_other_types_strava_duplicates_and_future_runs(self):
        history = _history(1) + [
            {"type": "Ride", "start_date_local": "2026-11-27T07:00:00", "moving_time": 3600},
            {"type": "Run", "source": "STRAVA", "start_date_local": "2026-11-20T07:00:00"},
            {"type": "Run", "start_date_local": "2026-12-01T07:00:00", "moving_time": 3600},
            {"type": "TrailRun", "start_date_local": None},
            "not-a-row",
        ]

        summary = running.build_running_summary(history, AS_OF)

        self.assertEqual(summary["runs_per_7d_last_6"], [0, 0, 0, 0, 0, 1])
        self.assertEqual(summary["status"], "returning")

    def test_run_status_before_for_first_second_and_third_weekly_run(self):
        first, second, third = date(2026, 11, 14), date(2026, 11, 21), date(2026, 11, 28)
        runs = [first, second, third]

        self.assertEqual(running.run_status_before(runs, first), "returning")
        self.assertEqual(running.run_status_before(runs, second), "returning")
        self.assertEqual(running.run_status_before(runs, third), "building")
        self.assertEqual(running.run_status_before([], first), "returning")
        self.assertEqual(
            running.run_status_before(_days_ago(1, 8, 15, 22, 29, 36), AS_OF), "established"
        )

    def test_annotation_sets_status_on_raw_and_exported_runs_only(self):
        raw = [
            {"type": "Run", "start_date_local": "2026-11-28T07:00:00"},
            {"type": "Ride", "start_date_local": "2026-11-28T16:00:00"},
        ]
        exported = [
            {"type": "TrailRun", "date": "2026-11-28"},
            {"type": "WeightTraining", "date": "2026-11-27"},
        ]

        for activities in (raw, exported):
            with self.subTest(activities=activities):
                regular = running.annotate_run_status_before(
                    activities, _history(8, 15, 22, 29, 36, 43)
                )
                first = running.annotate_run_status_before(activities, [])

                self.assertEqual(regular[0]["run_status_before"], "established")
                self.assertEqual(first[0]["run_status_before"], "returning")
                self.assertNotIn("run_status_before", regular[1])
                self.assertNotIn("run_status_before", activities[0])

    def test_history_window_covers_the_oldest_annotated_run(self):
        self.assertEqual(running.run_history_days(), 56)
        self.assertEqual(running.run_history_days(14), 56)
        self.assertEqual(running.run_history_days(28), 70)


class RunHistoryFetchTests(unittest.TestCase):
    def test_client_fetch_uses_small_projection_then_filters_type_and_strava(self):
        with patch.object(
            client,
            "get_activities",
            return_value=[
                {"id": 1, "type": "Run", "source": "GARMIN_CONNECT", "moving_time": 1800, "name": "x"},
                {"id": 2, "type": "TrailRun", "source": "STRAVA"},
                {"id": 3, "type": "Ride", "source": "GARMIN_CONNECT"},
                {"id": 4, "type": "VirtualRun", "source": "UPLOAD"},
            ],
        ) as get_activities:
            result = client.get_run_history_activities("key", "athlete", "old", "new")

        fields = ("id", "type", "start_date_local", "moving_time", "distance",
                  "icu_training_load", "source")
        get_activities.assert_called_once_with("key", "athlete", "old", "new", fields=fields)
        self.assertEqual([row["id"] for row in result], [1, 4])
        self.assertEqual(tuple(result[0]), fields)
        self.assertEqual(result[0]["moving_time"], 1800)

    def test_script_saves_history_covering_the_run_history_window(self):
        today = date.today()
        rows = _history(1, as_of=today)
        with tempfile.TemporaryDirectory() as tmpdir:
            with (
                patch.object(get_run_history, "OUTPUT_DIR", Path(tmpdir)),
                patch.object(get_run_history, "API_KEY", "test-key"),
                patch.object(get_run_history, "ATHLETE_ID", "test-athlete"),
                patch.object(
                    get_run_history, "get_run_history_activities", return_value=rows
                ) as fetch,
                patch.dict(os.environ, {"LOOKBACK_DAYS": "7"}),
                patch("builtins.print"),
            ):
                get_run_history.main()
            saved = json.loads(
                (Path(tmpdir) / f"run_history_{today.isoformat()}.json").read_text()
            )

        fetch.assert_called_once_with(
            "test-key",
            "test-athlete",
            (today - timedelta(weeks=running.RUN_HISTORY_WEEKS)).isoformat(),
            today.isoformat(),
        )
        self.assertEqual(saved, rows)


def _run_analyze_week(processed: Path, raw_activities: list[dict]) -> dict:
    """Run analyze_week.py's own main() and return the week summary it saved."""
    monday = date.today() - timedelta(days=date.today().weekday())
    with (
        patch.object(analyze_week, "OUTPUT_DIR", processed),
        patch.object(analyze_week, "load_data", return_value=raw_activities),
        patch.object(analyze_week, "load_metrics", return_value={"ctl": 50, "atl": 50}),
        patch.object(analyze_week, "load_training_plan", return_value=[]),
        patch("builtins.print"),
    ):
        try:
            analyze_week.main()
        except SystemExit:
            pass
    return json.loads((processed / f"week_summary_{monday.isoformat()}.json").read_text())


class ReturningRunHardSessionTests(unittest.TestCase):
    def _run_raw_path(self, processed: Path, raw_activities: list[dict]) -> dict:
        return _run_analyze_week(processed, raw_activities)

    def _run_exported_path(self, processed: Path, raw_activities: list[dict]) -> dict:
        """Export the activities and consolidate them with the saved week summary."""
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        exported = [prepare_activities.extract_fields(activity) for activity in raw_activities]
        (processed / f"coach_input_{monday.isoformat()}.json").write_text(json.dumps(exported))
        (processed / f"metrics_{today.isoformat()}.json").write_text(
            json.dumps({"ctl": 50, "atl": 50})
        )
        with (
            patch.object(prepare_week, "PROCESSED_DIR", processed),
            patch.object(prepare_week, "fetch_strength_history", return_value=[]),
            patch("builtins.print"),
        ):
            prepare_week.consolidate()
        return json.loads((processed / f"coach_input_{monday.isoformat()}.json").read_text())

    def test_raw_and_exported_paths_agree_for_a_returning_run(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        raw_run = _easy_raw_run(yesterday)
        cases = (
            ("returning", _history(1, as_of=today), 1, True, "returning_run"),
            (
                "established",
                _history(1, 8, 15, 22, 29, 36, 43, as_of=today),
                None,
                False,
                None,
            ),
        )
        for status_before, history, days_since, hard, reason in cases:
            with self.subTest(status_before), tempfile.TemporaryDirectory() as tmpdir:
                processed = Path(tmpdir)
                (processed / f"run_history_{today.isoformat()}.json").write_text(
                    json.dumps(history)
                )

                raw_summary = self._run_raw_path(processed, [raw_run])
                payload = self._run_exported_path(processed, [raw_run])

                run = payload["activities"][0]
                self.assertEqual(run["run_status_before"], status_before)
                self.assertIs(run["is_hard_session"], hard)
                self.assertEqual(run["hard_session_reason"], reason)
                self.assertEqual(raw_summary["days_since_last_hard_session"], days_since)
                self.assertEqual(
                    payload["week_summary"]["days_since_last_hard_session"],
                    raw_summary["days_since_last_hard_session"],
                )
                self.assertEqual(payload["week_summary"]["running"], raw_summary["running"])
                self.assertEqual(
                    payload["week_summary"]["running"]["status"],
                    "returning" if status_before == "returning" else "established",
                )
                self.assertNotIn("run_history", payload)
                self.assertNotIn("run-1", json.dumps(payload))
                Activity.model_validate(run)
                if hard:
                    self.assertIn(
                        "capped at yellow",
                        " ".join(payload["week_summary"]["training_readiness"]["safety_vetoes"]),
                    )

    def test_missing_history_file_leaves_running_unknown_and_runs_unannotated(self):
        today = date.today()
        raw_run = _easy_raw_run(today - timedelta(days=1))
        with tempfile.TemporaryDirectory() as tmpdir:
            processed = Path(tmpdir)

            raw_summary = self._run_raw_path(processed, [raw_run])
            payload = self._run_exported_path(processed, [raw_run])

        self.assertNotIn("running", raw_summary)
        self.assertIsNone(raw_summary["days_since_last_hard_session"])
        self.assertNotIn("running", payload["week_summary"])
        self.assertNotIn("run_status_before", payload["activities"][0])
        self.assertIs(payload["activities"][0]["is_hard_session"], False)

    def test_history_without_runs_exports_null_running_block(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            processed = Path(tmpdir)
            (processed / f"run_history_{date.today().isoformat()}.json").write_text("[]")

            raw_summary = self._run_raw_path(processed, [])

        self.assertIn("running", raw_summary)
        self.assertIsNone(raw_summary["running"])


class RunFuelingScopeTests(unittest.TestCase):
    def _exported(self, activity_type: str, name: str, **overrides) -> dict:
        activity = {
            "type": activity_type,
            "date": date.today().isoformat(),
            "name": name,
            "duration_hours": 3,
            "carbs_ingested_g": 90,
            "carbs_used_g": 300,
            "decoupling": 11,
            "rpe": 8,
            "tags": [],
        }
        activity.update(overrides)
        return activity

    def test_runs_are_excluded_from_fueling_analysis_and_weekly_numbers(self):
        ride = self._exported("Ride", "Long ride")
        runs = [
            self._exported(run_type, f"Long {run_type}", carbs_ingested_g=0)
            for run_type in ("Run", "TrailRun", "VirtualRun")
        ]

        def weekly(activities):
            analyses = [
                fueling_analysis.analyze_activity(activity)
                for activity in fueling_analysis._filter_by_lookback(activities)
            ]
            summary = fueling_analysis.summarize_week(analyses)
            return analyses, summary, fueling_analysis._build_recommendations(analyses, summary)

        ride_only = weekly([ride])
        with_runs = weekly([runs[0], ride, *runs[1:]])

        self.assertEqual(with_runs, ride_only)
        self.assertEqual([analysis["name"] for analysis in with_runs[0]], ["Long ride"])
        self.assertEqual(with_runs[1]["number_of_long_rides"], 1)
        self.assertEqual(with_runs[1]["number_of_underfueled_sessions"], 1)
        self.assertEqual(fueling_analysis._filter_by_lookback(runs), [])
        for run in runs:
            self.assertIsNone(fueling_analysis.classify_ride(run))

    def test_consolidation_attaches_no_fueling_block_to_runs(self):
        activities = [
            {"type": "Run", "date": "2026-11-28", "name": "Run"},
            {"type": "Ride", "date": "2026-11-28", "name": "Ride"},
            {"type": "TrailRun", "date": "2026-11-27", "name": "Trail"},
        ]
        fueling = {
            "activities": [
                {"date": "2026-11-28", "name": "Ride", "fueling_status": "fueling required"}
            ],
            "weekly_summary": {"avg_carbs_per_hour": 60},
        }

        merged, cleaned = prepare_week._merge_fueling_into_activities(activities, fueling)

        self.assertNotIn("fueling", merged[0])
        self.assertEqual(merged[1]["fueling"], {"fueling_status": "fueling required"})
        self.assertNotIn("fueling", merged[2])
        self.assertEqual(cleaned, {"weekly_summary": {"avg_carbs_per_hour": 60}})

    def test_fueling_form_analysis_ignores_runs(self):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        fueling_file = {
            "weekly_summary": {
                "avg_carbs_per_hour": 30,
                "number_of_underfueled_sessions": 1,
                "number_of_long_rides": 1,
                "avg_fueling_ratio": 0.3,
            },
            "activities": [{"name": "Long ride", "carbs_per_hour": 30}],
        }
        ride = {
            "id": "ride",
            "type": "Ride",
            "source": "GARMIN_CONNECT",
            "name": "Long ride",
            "start_date_local": f"{today.isoformat()}T09:00:00",
            "moving_time": 3 * 3600,
            "icu_training_load": 120,
            "icu_zone_times": [{"id": "Z1", "secs": 9000}, {"id": "Z2", "secs": 1800}],
            "decoupling": 9.5,
        }
        run = _easy_raw_run(today, name="Long ride", moving_time=3 * 3600, decoupling=12)

        results = {}
        for label, raw_activities in (("ride", [ride]), ("both", [ride, run]), ("run", [run])):
            with tempfile.TemporaryDirectory() as tmpdir:
                processed = Path(tmpdir)
                (processed / f"fueling_analysis_{monday.isoformat()}.json").write_text(
                    json.dumps(fueling_file)
                )
                results[label] = _run_analyze_week(processed, raw_activities)

        self.assertTrue(results["ride"]["fueling_form_analysis"]["durability_limited_by_fueling"])
        self.assertEqual(
            results["both"]["fueling_form_analysis"], results["ride"]["fueling_form_analysis"]
        )
        self.assertNotIn("fueling_form_analysis", results["run"])
        self.assertEqual(results["run"]["run_sessions"], 1)


class RunStatusMcpPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"INTERVALS_API_KEY": "test-key", "ATHLETE_ID": "test-athlete"}):
            cls.local = _load_module("running_local_mcp", "scripts/mcp_server.py")
        from webservice import mcp_server

        cls.hosted = mcp_server

    def test_local_and_hosted_mcp_annotate_exported_runs_from_the_history_file(self):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        exported_run = prepare_activities.extract_fields(_easy_raw_run(today))
        last_monday = monday - timedelta(weeks=1)
        files = {
            f"coach_input_{monday.isoformat()}.json": [exported_run],
            f"run_history_{today.isoformat()}.json": _history(0, as_of=today) + [{
                "id": "previous-run",
                "type": "Run",
                "start_date_local": f"{last_monday.isoformat()}T07:00:00",
                "moving_time": 3600,
                "icu_training_load": 57,
            }],
            f"training_plan_{today.isoformat()}.json": {
                "training_load_history": [
                    {"week_starting": last_monday.isoformat(), "total_training_load": 300}
                ]
            },
        }
        for server in (self.local, self.hosted):
            with self.subTest(server=server.__name__), tempfile.TemporaryDirectory() as tmpdir:
                processed = Path(tmpdir)
                with (
                    patch.object(server, "PROCESSED_DIR", processed),
                    patch.object(
                        server, "_load_json_file",
                        side_effect=lambda path: files.get(path.name),
                    ),
                    patch.object(server, "fetch_strength_history", return_value=[]),
                    patch.object(
                        server,
                        "_run_script",
                        return_value=(True, "", 0) if server is self.hosted else (True, ""),
                    ) as run_script,
                ):
                    if server is self.local:
                        server.prepare_week_data()
                        payload = json.loads(
                            (processed / f"coach_input_{monday.isoformat()}.json").read_text()
                        )
                    else:
                        payload = json.loads(server._run_week_pipeline(
                            7, "request-athlete", "request-key", server._NoOpSpan(),
                        ))

                scripts = [call.args[0] for call in run_script.call_args_list]
                self.assertLess(
                    scripts.index("get_run_history.py"), scripts.index("analyze_week.py")
                )
                run = payload["activities"][0]
                self.assertEqual(run["run_status_before"], "returning")
                self.assertIs(run["is_hard_session"], True)
                self.assertEqual(run["hard_session_reason"], "returning_run")
                self.assertNotIn("fueling", run)
                self.assertNotIn("run_history", payload)
                self.assertEqual(
                    payload["training_load_history"],
                    [{
                        "week_starting": last_monday.isoformat(),
                        "ride_load": 300,
                        "total_training_load": 357,
                        "run_load": 57,
                        "run_sessions": 1,
                        "run_time_hours": 1.0,
                    }],
                )


if __name__ == "__main__":
    unittest.main()
