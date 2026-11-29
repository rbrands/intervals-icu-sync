import importlib.util
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(module_name: str, relative_path: str):
    module_path = REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


get_training_plan = _load_module(
    "get_training_plan_history_script",
    "scripts/get_training_plan.py",
)
get_metrics = _load_module(
    "get_metrics_history_script",
    "scripts/get_metrics.py",
)
prepare_week_for_coach = _load_module(
    "prepare_week_for_coach_history_script",
    "scripts/prepare_week_for_coach.py",
)

from intervals_icu import running  # src is on sys.path once the scripts are loaded


class TrainingLoadHistoryTests(unittest.TestCase):
    def test_merges_weekly_readiness_into_load_history(self):
        history = prepare_week_for_coach.merge_training_load_history(
            [{"week_starting": "2026-08-03", "total_training_load": 500}],
            [{
                "week_starting": "2026-08-03",
                "ctl": 58.4,
                "atl": 63.1,
                "form_absolute": -4.7,
                "form_pct": -0.0805,
                "form_percent_display": -8.1,
            }],
        )

        self.assertEqual(history, [{
            "week_starting": "2026-08-03",
            "total_training_load": 500,
            "ctl": 58.4,
            "atl": 63.1,
            "form_absolute": -4.7,
            "form_pct": -0.0805,
            "form_percent_display": -8.1,
        }])

    def test_builds_compact_weekly_ctl_atl_form_snapshots(self):
        entries = [
            {"id": "2026-07-19", "ctl": 50.04, "atl": 45.06},
            {"id": "2026-07-26", "ctl": 52.04, "atl": 56.06},
            {"id": "2026-08-01", "ctl": 55.04, "atl": 47.06},
        ]

        history = get_metrics.build_training_load_history(
            entries,
            current_monday=date(2026, 8, 10),
        )

        self.assertEqual(history, [
            {
                "week_starting": "2026-07-13",
                "ctl": 50.0,
                "atl": 45.1,
                "form_absolute": 5.0,
                "form_pct": 0.0995,
                "form_percent_display": 10.0,
            },
            {
                "week_starting": "2026-07-20",
                "ctl": 52.0,
                "atl": 56.1,
                "form_absolute": -4.0,
                "form_pct": -0.0772,
                "form_percent_display": -7.7,
            },
            {
                "week_starting": "2026-07-27",
                "ctl": 55.0,
                "atl": 47.1,
                "form_absolute": 8.0,
                "form_pct": 0.145,
                "form_percent_display": 14.5,
            },
            {
                "week_starting": "2026-08-03",
                "ctl": None,
                "atl": None,
                "form_absolute": None,
                "form_pct": None,
                "form_percent_display": None,
            },
        ])

    def test_builds_four_completed_ride_weeks(self):
        events = [
            {
                "category": "TARGET",
                "start_date_local": "2026-08-03",
                "type": "Ride",
                "load_target": 418,
            },
            {
                "category": "NOTE",
                "start_date_local": "2026-08-03",
                "name": "Recovery Week",
            },
        ]
        summaries = {
            "2026-08-03": {
                "byCategory": [
                    {"category": "Ride", "training_load": 510},
                    {"category": "Swim", "training_load": 30},
                ]
            }
        }

        history = get_training_plan.build_training_load_history(
            events,
            summaries,
            date(2026, 8, 10),
        )

        self.assertEqual(len(history), 4)
        self.assertEqual(history[-1], {
            "week_starting": "2026-08-03",
            "week_type": "RECOVERY",
            "weekly_load_target": 418,
            "total_training_load": 510,
            "achievement_pct": 122.0,
        })
        self.assertEqual(history[0]["week_starting"], "2026-07-13")
        self.assertEqual(history[0]["week_type"], "NORMAL")
        self.assertEqual(history[0]["total_training_load"], 0)
        self.assertIsNone(history[0]["weekly_load_target"])
        self.assertIsNone(history[0]["achievement_pct"])

    def test_main_fetches_and_saves_four_completed_weeks(self):
        today = date.today()
        current_monday = today - timedelta(days=today.weekday())
        latest_completed_monday = current_monday - timedelta(weeks=1)
        target_event = {
            "category": "TARGET",
            "start_date_local": latest_completed_monday.isoformat(),
            "type": "Ride",
            "load_target": 400,
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_dir = Path(temporary_directory)
            with (
                patch.object(get_training_plan, "OUTPUT_DIR", output_dir),
                patch.object(
                    get_training_plan,
                    "fetch_all_events",
                    return_value=[target_event],
                ),
                patch.object(
                    get_training_plan,
                    "get_athlete_summary",
                    return_value={
                        "byCategory": [
                            {"category": "Ride", "training_load": 500}
                        ]
                    },
                ) as get_summary,
            ):
                get_training_plan.main()

            output_path = output_dir / f"training_plan_{today.isoformat()}.json"
            output = json.loads(output_path.read_text(encoding="utf-8"))

        expected_ranges = []
        for weeks_ago in range(4, 0, -1):
            week_start = current_monday - timedelta(weeks=weeks_ago)
            expected_ranges.append(
                (
                    get_training_plan.API_KEY,
                    get_training_plan.ATHLETE_ID,
                    week_start.isoformat(),
                    (week_start + timedelta(days=6)).isoformat(),
                )
            )

        self.assertEqual(
            [call.args for call in get_summary.call_args_list],
            expected_ranges,
        )
        self.assertIsInstance(output["training_load_history"], list)
        self.assertEqual(len(output["training_load_history"]), 4)
        self.assertEqual(
            output["training_load_history"][-1],
            {
                "week_starting": latest_completed_monday.isoformat(),
                "week_type": "NORMAL",
                "weekly_load_target": 400,
                "total_training_load": 500,
                "achievement_pct": 125.0,
            },
        )

    def test_run_totals_are_added_per_iso_week_without_changing_ride_achievement(self):
        merged = prepare_week_for_coach.merge_training_load_history(
            [
                {
                    "week_starting": "2026-11-09",
                    "week_type": "NORMAL",
                    "weekly_load_target": 400,
                    "total_training_load": 380,
                    "achievement_pct": 95.0,
                },
                {
                    "week_starting": "2026-11-16",
                    "week_type": "NORMAL",
                    "weekly_load_target": 327,
                    "total_training_load": 329,
                    "achievement_pct": 100.6,
                },
            ],
            [{
                "week_starting": "2026-11-16",
                "ctl": 48.0,
                "atl": 50.0,
                "form_absolute": -2.0,
                "form_pct": -0.0417,
                "form_percent_display": -4.2,
            }],
        )
        run_history = [
            {"type": "Run", "start_date_local": "2026-11-22T10:00:00",
             "moving_time": 3720, "icu_training_load": 57, "source": "UPLOAD"},
            {"type": "Run", "start_date_local": "2026-11-23T10:00:00",
             "moving_time": 1800, "icu_training_load": 30},
            {"type": "Ride", "start_date_local": "2026-11-18T10:00:00",
             "moving_time": 3600, "icu_training_load": 90},
            {"type": "Run", "source": "STRAVA", "start_date_local": "2026-11-20T10:00:00",
             "moving_time": 1800, "icu_training_load": 40},
        ]

        history = prepare_week_for_coach.add_run_load_history(merged, run_history)

        self.assertEqual(
            history[1],
            {**merged[1], "ride_load": 329, "total_training_load": 386,
             "run_load": 57, "run_sessions": 1, "run_time_hours": 1.03},
        )
        self.assertEqual(
            (history[1]["total_training_load"], history[1]["achievement_pct"]), (386, 100.6)
        )
        self.assertEqual(
            history[0],
            {**merged[0], "ride_load": 380, "run_load": 0,
             "run_sessions": 0, "run_time_hours": 0.0},
        )
        self.assertIsInstance(history[0]["run_time_hours"], float)
        self.assertNotIn("run_load", merged[1])

    def test_ride_achievement_is_calculated_before_run_load_is_added(self):
        events = [{
            "category": "TARGET", "start_date_local": "2026-11-16",
            "type": "Ride", "load_target": 327,
        }]
        summaries = {
            "2026-11-16": {"byCategory": [{"category": "Ride", "training_load": 329}]},
        }
        ride_history = get_training_plan.build_training_load_history(
            events, summaries, date(2026, 11, 23),
        )
        history = prepare_week_for_coach.add_run_load_history(ride_history, [{
            "type": "Run", "start_date_local": "2026-11-22T10:00:00",
            "moving_time": 3600, "icu_training_load": 57,
        }])
        self.assertEqual(
            {key: history[-1][key] for key in
             ("ride_load", "run_load", "total_training_load", "achievement_pct")},
            {"ride_load": 329, "run_load": 57, "total_training_load": 386,
             "achievement_pct": 100.6},
        )

    def test_run_totals_count_week_boundaries_and_runs_without_load(self):
        runs = [
            {"type": "Run", "start_date_local": "2026-11-15T18:00:00",
             "moving_time": 3600, "icu_training_load": 99},
            {"type": "Run", "start_date_local": "2026-11-16T07:00:00",
             "moving_time": 1800, "icu_training_load": 20},
            {"type": "TrailRun", "start_date_local": "2026-11-22T07:00:00",
             "moving_time": 1800, "icu_training_load": None},
            {"type": "VirtualRun", "start_date_local": "2026-11-23T07:00:00",
             "moving_time": 3600, "icu_training_load": 99},
        ]

        history = prepare_week_for_coach.add_run_load_history(
            [{"week_starting": "2026-11-16", "total_training_load": 0}], runs,
        )

        self.assertEqual(
            history,
            [{
                "week_starting": "2026-11-16",
                "ride_load": 0,
                "total_training_load": 20,
                "run_load": 20,
                "run_sessions": 2,
                "run_time_hours": 1.0,
            }],
        )

    def test_run_totals_are_zero_without_runs_and_unknown_without_history(self):
        merged = [
            {"week_starting": "2026-11-09", "total_training_load": 380.125},
            {"week_starting": "2026-11-16", "total_training_load": 500},
        ]

        self.assertEqual(
            prepare_week_for_coach.add_run_load_history(merged, None),
            [{**entry, "ride_load": entry["total_training_load"],
              "total_training_load": None} for entry in merged],
        )
        self.assertEqual(
            prepare_week_for_coach.add_run_load_history(merged, []),
            [
                {**entry, "ride_load": entry["total_training_load"],
                 "run_load": 0, "run_sessions": 0, "run_time_hours": 0.0}
                for entry in merged
            ],
        )

    def test_readiness_only_week_has_unknown_ride_and_total_load(self):
        history = prepare_week_for_coach.add_run_load_history(
            [{"week_starting": "2026-11-16", "ctl": 50}], [],
        )
        self.assertEqual(history[0]["ride_load"], None)
        self.assertEqual(history[0]["total_training_load"], None)
        self.assertEqual(history[0]["run_load"], 0)

    def test_run_history_covers_every_training_load_history_week(self):
        oldest_week_start_age_days = get_training_plan.TRAINING_LOAD_HISTORY_WEEKS * 7 + 6

        self.assertLessEqual(oldest_week_start_age_days, running.run_history_days())

    def test_consolidation_adds_run_totals_to_training_load_history(self):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        last_monday = monday - timedelta(weeks=1)
        ride_entry = {
            "week_starting": last_monday.isoformat(),
            "week_type": "NORMAL",
            "weekly_load_target": 400,
            "total_training_load": 500,
            "achievement_pct": 125.0,
        }
        run = {
            "id": "run",
            "type": "Run",
            "start_date_local": f"{(last_monday + timedelta(days=6)).isoformat()}T11:00:00",
            "moving_time": 3720,
            "distance": 10000,
            "icu_training_load": 57,
            "source": "UPLOAD",
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            processed = Path(temporary_directory)
            files = {
                f"training_plan_{today.isoformat()}.json": {"training_load_history": [ride_entry]},
                f"metrics_{today.isoformat()}.json": {},
                f"run_history_{today.isoformat()}.json": [run],
                f"coach_input_{monday.isoformat()}.json": [],
            }
            for name, content in files.items():
                (processed / name).write_text(json.dumps(content), encoding="utf-8")
            with (
                patch.object(prepare_week_for_coach, "PROCESSED_DIR", processed),
                patch.object(prepare_week_for_coach, "fetch_strength_history", return_value=[]),
                patch("builtins.print"),
            ):
                prepare_week_for_coach.consolidate()
            payload = json.loads(
                (processed / f"coach_input_{monday.isoformat()}.json").read_text(encoding="utf-8")
            )

        self.assertEqual(
            payload["training_load_history"],
            [{**ride_entry, "ride_load": 500, "total_training_load": 557,
              "run_load": 57, "run_sessions": 1, "run_time_hours": 1.03}],
        )


if __name__ == "__main__":
    unittest.main()