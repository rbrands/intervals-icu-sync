import importlib.util
import unittest
from datetime import date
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


analyze_week = _load_module(
    "analyze_week_script",
    "scripts/analyze_week.py",
)
get_metrics = _load_module(
    "get_metrics_script",
    "scripts/get_metrics.py",
)
prepare_week_for_coach = _load_module(
    "prepare_week_for_coach_readiness_script",
    "scripts/prepare_week_for_coach.py",
)
prepare_activities = _load_module(
    "prepare_activities_readiness_script",
    "scripts/prepare_activities_for_coach.py",
)
week_data_schema = _load_module(
    "week_data_schema_model",
    "src/intervals_icu/week_data_schema.py",
)


class WeekSummaryReadinessFieldTests(unittest.TestCase):
    def test_training_readiness_caps_positive_score_after_yesterdays_hard_session(self):
        metrics = {
            "sleep_secs": 28860,
            "sleep_quality": "GOOD",
            "wellness_trends": {
                "hrv": {"current": 70.0, "avg_7d": 61.57, "trend_7d": "up"},
                "resting_hr": {"current": 40.0, "avg_7d": 41.71, "trend_7d": "down"},
            },
        }
        summary = {
            "ctl": 60.9,
            "atl": 66.7,
            "form_zone": "grey_zone",
            "form_percent_display": -9.5,
            "days_since_last_hard_session": 1,
        }

        readiness = prepare_week_for_coach.compute_training_readiness(metrics, summary)

        self.assertEqual(readiness["status"], "yellow")
        self.assertEqual(readiness["score"], 5)
        self.assertEqual(readiness["confidence"], "high")
        self.assertIn("capped at yellow", readiness["safety_vetoes"][0])

    def test_training_readiness_uses_safety_veto_for_high_risk_form(self):
        readiness = prepare_week_for_coach.compute_training_readiness(
            {},
            {"ctl": 60, "atl": 90, "form_zone": "high_risk", "days_since_last_hard_session": 3},
        )

        self.assertEqual(readiness["status"], "red")
        self.assertIn("high-risk", readiness["safety_vetoes"][0])

    def test_training_readiness_is_green_when_form_and_recency_are_positive(self):
        readiness = prepare_week_for_coach.compute_training_readiness(
            {},
            {"ctl": 60, "atl": 55, "form_zone": "fresh", "days_since_last_hard_session": 3},
        )

        self.assertEqual(readiness["status"], "green")
        self.assertEqual(readiness["score"], 4)
        self.assertEqual(readiness["confidence"], "medium")

    def test_training_readiness_is_red_after_hard_session_today(self):
        readiness = prepare_week_for_coach.compute_training_readiness(
            {},
            {"ctl": 60, "atl": 55, "form_zone": "fresh", "days_since_last_hard_session": 0},
        )

        self.assertEqual(readiness["status"], "red")
        self.assertIn("today", readiness["safety_vetoes"][0])

    def test_resolved_maximum_strength_phase_updates_recency_before_readiness(self):
        today = date(2026, 11, 4)
        activities = [
            {
                "type": "WeightTraining",
                "start_date_local": "2026-11-04T10:00:00Z",
                "tags": [],
                "strength_phase": "maximum",
            }
        ]
        summary = {
            "ctl": 60,
            "atl": 55,
            "form_zone": "fresh",
            "days_since_last_hard_session": None,
        }

        self.assertTrue(
            prepare_week_for_coach.annotate_hard_sessions(activities)[0]["is_hard_session"]
        )
        prepare_week_for_coach._update_hard_session_recency(summary, activities, today)
        readiness = prepare_week_for_coach.compute_training_readiness({}, summary)

        self.assertEqual(summary["days_since_last_hard_session"], 0)
        self.assertEqual(readiness["status"], "red")
        self.assertIn("today", readiness["safety_vetoes"][0])

    def test_resolved_nonmaximum_strength_phase_overrides_maximum_tag(self):
        annotated = prepare_week_for_coach.annotate_hard_sessions(
            [
                {
                    "type": "WeightTraining",
                    "tags": ["strength-maximum"],
                    "strength_phase": "maintenance",
                }
            ]
        )

        self.assertFalse(annotated[0]["is_hard_session"])

    def test_training_readiness_uses_safety_veto_for_two_adverse_recovery_signals(self):
        metrics = {
            "sleep_secs": 5 * 3600,
            "sleep_quality": "POOR",
            "wellness_trends": {
                "hrv": {"current": 50, "avg_7d": 60, "trend_7d": "down"},
                "resting_hr": {"current": 40, "avg_7d": 40, "trend_7d": "stable"},
            },
        }
        summary = {
            "ctl": 60,
            "atl": 55,
            "form_zone": "fresh",
            "days_since_last_hard_session": 3,
        }

        readiness = prepare_week_for_coach.compute_training_readiness(metrics, summary)

        self.assertEqual(readiness["status"], "red")
        self.assertIn("two recovery signals", readiness["safety_vetoes"][0])

    def test_training_readiness_is_unknown_without_usable_signals(self):
        readiness = prepare_week_for_coach.compute_training_readiness({}, {})

        self.assertEqual(readiness["status"], "unknown")
        self.assertEqual(readiness["score"], 0)
        self.assertEqual(readiness["confidence"], "low")
        self.assertTrue(all(signal["status"] == "unavailable" for signal in readiness["signals"]))

    def test_compute_form_returns_ctl_and_atl(self):
        form = analyze_week.compute_form(60.0, 75.0)

        self.assertEqual(form["ctl"], 60.0)
        self.assertEqual(form["atl"], 75.0)
        self.assertIn("form_pct", form)
        self.assertIn("form_zone", form)

    def test_week_data_schema_places_ctl_atl_in_week_summary(self):
        metric_fields = week_data_schema.Metrics.model_fields
        summary_fields = week_data_schema.WeekSummary.model_fields
        activity_fields = week_data_schema.Activity.model_fields

        self.assertNotIn("ctl", metric_fields)
        self.assertNotIn("atl", metric_fields)
        self.assertIn("ctl", summary_fields)
        self.assertIn("atl", summary_fields)
        self.assertIn("training_readiness", summary_fields)
        self.assertNotIn("training_readiness", metric_fields)
        self.assertIn("is_hard_session", activity_fields)

    def test_main_saves_form_when_week_has_no_rides(self):
        with (
            patch.object(analyze_week, "load_data", return_value=[]),
            patch.object(analyze_week, "filter_activities", return_value=[]),
            patch.object(analyze_week, "load_training_plan", return_value=[]),
            patch.object(
                analyze_week,
                "load_metrics",
                return_value={"ctl": 60.0, "atl": 75.0, "ftp": 200, "power_zones_pct": [55, 75]},
            ),
            patch.object(
                analyze_week,
                "load_coach_activities",
                return_value=[
                    {"dfa_a1_summary": {"valid": True, "power_at_0_75": 160, "threshold_windows": 3}}
                ],
            ),
            patch.object(analyze_week, "save_json") as save_json,
            self.assertRaises(SystemExit),
        ):
            analyze_week.main()

        saved_form = save_json.call_args.args[0]
        self.assertEqual(saved_form["ctl"], 60.0)
        self.assertEqual(saved_form["atl"], 75.0)
        self.assertEqual(saved_form["form_absolute"], -15.0)
        self.assertEqual(saved_form["form_pct"], -0.25)
        self.assertEqual(saved_form["form_percent_display"], -25.0)
        self.assertEqual(saved_form["form_zone"], "optimal")
        self.assertEqual(saved_form["aerobic_threshold_estimate"]["power_at_0_75"], 160)

    def test_compute_ftp_eftp_delta_pct(self):
        self.assertEqual(get_metrics.compute_ftp_eftp_delta_pct(100, 110), 10.0)
        self.assertEqual(get_metrics.compute_ftp_eftp_delta_pct(260, 260.2), 0.08)

    def test_recency_fields_use_lookback_window_not_current_week(self):
        """Regression: a hard Saturday session must stay visible on Wednesday.

        current_date 2026-11-04 (Wednesday), hard HIIT ride on Saturday
        2026-10-31 — previous ISO week, but inside the lookback window.
        """
        wednesday = date.fromisoformat("2026-11-04")
        saturday_hiit = {
            "type": "Ride",
            "source": "GARMIN",
            "start_date_local": "2026-10-31T10:00:00Z",
            "icu_training_load": 95,
            "icu_zone_times": [{"id": "Z1", "secs": 2000}, {"id": "Z5", "secs": 1000}],
        }
        easy_tuesday = {
            "type": "Ride",
            "source": "GARMIN",
            "start_date_local": "2026-11-03T10:00:00Z",
            "icu_training_load": 40,
            "icu_zone_times": [{"id": "Z1", "secs": 7000}],
        }

        fields = analyze_week.compute_recency_fields(
            [saturday_hiit, easy_tuesday], wednesday
        )

        self.assertEqual(fields["days_since_last_hiit"], 4)
        self.assertEqual(fields["days_since_last_polarized"], 4)
        self.assertEqual(fields["days_since_last_hard_session"], 4)

        week_only = analyze_week.compute_recency_fields([easy_tuesday], wednesday)
        self.assertIsNone(week_only["days_since_last_hard_session"])

    def test_recency_counts_strength_maximum_session_from_previous_week(self):
        wednesday = date.fromisoformat("2026-11-04")
        saturday_maximum = {
            "type": "WeightTraining",
            "source": "GARMIN",
            "start_date_local": "2026-10-31T10:00:00Z",
            "tags": ["strength-maximum"],
        }

        fields = analyze_week.compute_recency_fields([saturday_maximum], wednesday)

        self.assertEqual(fields["days_since_last_hard_session"], 4)
        self.assertIsNone(fields["days_since_last_hiit"])

    def test_compute_metrics_recency_pool_is_wider_than_weekly_totals(self):
        class _FixedDate(date):
            @classmethod
            def today(cls):
                return cls(2026, 11, 4)

        saturday_hiit = {
            "type": "Ride",
            "source": "GARMIN",
            "start_date_local": "2026-10-31T10:00:00Z",
            "icu_training_load": 95,
            "moving_time": 3600,
            "icu_zone_times": [{"id": "Z1", "secs": 2000}, {"id": "Z5", "secs": 1000}],
        }
        easy_tuesday = {
            "type": "Ride",
            "source": "GARMIN",
            "start_date_local": "2026-11-03T10:00:00Z",
            "icu_training_load": 40,
            "moving_time": 3600,
            "icu_zone_times": [{"id": "Z1", "secs": 7000}],
        }

        with patch.object(analyze_week, "date", _FixedDate):
            metrics = analyze_week.compute_metrics(
                [easy_tuesday],
                current_ctl=60,
                recency_activities=[saturday_hiit, easy_tuesday],
            )

        self.assertEqual(metrics["days_since_last_hard_session"], 4)
        self.assertEqual(metrics["days_since_last_hiit"], 4)
        # Weekly totals stay ISO-week based.
        self.assertEqual(metrics["total_training_load"], 40)
        self.assertEqual(metrics["number_of_activities"], 1)

    def test_main_includes_recency_fields_when_week_has_no_activities(self):
        class _FixedDate(date):
            @classmethod
            def today(cls):
                return cls(2026, 11, 4)

        saturday_hiit = {
            "type": "Ride",
            "source": "GARMIN",
            "start_date_local": "2026-10-31T10:00:00Z",
            "icu_training_load": 95,
            "icu_zone_times": [{"id": "Z1", "secs": 2000}, {"id": "Z5", "secs": 1000}],
        }

        with (
            patch.object(analyze_week, "date", _FixedDate),
            patch.object(analyze_week, "load_data", return_value=[saturday_hiit]),
            patch.object(analyze_week, "load_training_plan", return_value=[]),
            patch.object(
                analyze_week,
                "load_metrics",
                return_value={"ctl": 60.0, "atl": 75.0},
            ),
            patch.object(analyze_week, "load_coach_activities", return_value=[]),
            patch.object(analyze_week, "save_json") as save_json,
            self.assertRaises(SystemExit),
        ):
            analyze_week.main()

        saved_form = save_json.call_args.args[0]
        self.assertEqual(saved_form["days_since_last_hard_session"], 4)
        self.assertEqual(saved_form["days_since_last_hiit"], 4)

    def test_compute_days_since_last_hard_session_uses_distribution_labels(self):
        activities = [
            {
                "start_date_local": "2026-08-25T10:00:00Z",
                "icu_zone_times": [{"id": "Z1", "secs": 2000}, {"id": "Z5", "secs": 1000}],
            },
            {
                "start_date_local": "2026-08-27T10:00:00Z",
                "icu_zone_times": [{"id": "Z1", "secs": 5000}, {"id": "Z5", "secs": 2000}],
            },
            {
                "start_date_local": "2026-08-30T10:00:00Z",
                "icu_zone_times": [{"id": "Z1", "secs": 7000}, {"id": "Z3", "secs": 800}],
            },
        ]
        today = date.fromisoformat("2026-08-31")

        self.assertEqual(
            analyze_week.compute_days_since_last_distribution(activities, ["HIIT"], today),
            4,
        )
        self.assertEqual(
            analyze_week.compute_days_since_last_distribution(activities, ["HIIT", "Polarized"], today),
            4,
        )
        self.assertEqual(
            analyze_week.compute_days_since_last_distribution(activities, ["HIIT", "Polarized", "Threshold"], today),
            4,
        )

    def test_low_load_threshold_ride_is_not_a_hard_session(self):
        activities = [
            {
                "start_date_local": "2026-09-06T10:00:00Z",
                "training_distribution": "Threshold",
                "icu_training_load": 38,
                "perceived_exertion": 3,
            },
            {
                "start_date_local": "2026-09-05T10:00:00Z",
                "training_distribution": "Threshold",
                "icu_training_load": 231,
                "perceived_exertion": 6,
            },
        ]

        self.assertEqual(
            analyze_week.compute_days_since_last_hard_session(
                activities,
                date.fromisoformat("2026-09-06"),
            ),
            1,
        )

    def test_high_rpe_threshold_ride_is_a_hard_session_despite_low_load(self):
        activities = [
            {
                "start_date_local": "2026-09-06T10:00:00Z",
                "training_distribution": "Threshold",
                "icu_training_load": 38,
                "perceived_exertion": 8,
            },
        ]

        self.assertEqual(
            analyze_week.compute_days_since_last_hard_session(
                activities,
                date.fromisoformat("2026-09-06"),
            ),
            0,
        )

    def test_hard_session_load_and_rpe_boundaries(self):
        cases = (
            (80, None, False),
            (124, None, False),
            (125, None, True),
            (80, 7, True),
            (130, 3, True),
        )
        for training_load, rpe, expected in cases:
            with self.subTest(training_load=training_load, rpe=rpe):
                activity = {
                    "type": "Ride",
                    "training_distribution": "Base",
                    "icu_training_load": training_load,
                }
                if rpe is not None:
                    activity["perceived_exertion"] = rpe

                self.assertEqual(
                    analyze_week.is_hard_session(activity, current_ctl=50),
                    expected,
                )

    def test_hard_session_classifier_supports_exported_activity_fields(self):
        activity = {
            "training_distribution": "Threshold",
            "training_load": 38,
            "rpe": 8,
        }

        self.assertTrue(analyze_week.is_hard_session(activity, current_ctl=60))

    def test_annotate_hard_sessions_adds_boolean_to_every_activity(self):
        activities = [
            {
                "training_distribution": "Base",
                "training_distribution_reason": "Mostly Z1/Z2",
                "training_load": 150,
            },
            {
                "training_distribution": "Base",
                "training_distribution_reason": "Mostly Z1/Z2",
                "training_load": 40,
            },
        ]

        annotated = prepare_week_for_coach.annotate_hard_sessions(
            activities,
            current_ctl=60,
        )

        self.assertEqual([activity["is_hard_session"] for activity in annotated], [True, False])
        keys = list(annotated[0])
        reason_index = keys.index("training_distribution_reason")
        self.assertEqual(keys[reason_index + 1], "is_hard_session")
        self.assertNotIn("is_hard_session", activities[0])

    def test_run_intensity_distribution_is_hard_without_load_gate(self):
        cases = (
            ("Run", "Threshold", 44, None, True),
            ("TrailRun", "Threshold", 12, None, True),
            ("VirtualRun", "HIIT", 20, None, True),
            ("Run", "Polarized", 20, None, True),
            ("Run", "Base", 30, None, False),
            ("Run", "Pyramidal", 30, None, False),
            ("Run", "Base", 30, 7, True),
            ("Run", "Base", 125, None, True),
            ("Ride", "Threshold", 44, None, False),
            ("VirtualRide", "Threshold", 44, None, False),
            ("Ride", "Threshold", 50, None, True),
            ("Ride", "Threshold", 44, 7, True),
        )
        for activity_type, distribution, training_load, rpe, expected in cases:
            with self.subTest(
                type=activity_type, distribution=distribution, load=training_load, rpe=rpe
            ):
                activity = {
                    "type": activity_type,
                    "training_distribution": distribution,
                    "training_load": training_load,
                    "rpe": rpe,
                }

                self.assertIs(analyze_week.is_hard_session(activity, current_ctl=50), expected)

    def test_easy_run_with_auto_lap_intervals_is_not_a_hard_session(self):
        easy_run = {
            "type": "Run",
            "training_distribution": "Base",
            "training_distribution_reason": "Z1+2 96.0% >= 85%",
            "training_load": 38,
            "rpe": None,
            "interval_summary": ["8x 6m02s 138bpm"],
        }

        annotated = prepare_week_for_coach.annotate_hard_sessions([easy_run], current_ctl=50)

        self.assertIs(annotated[0]["is_hard_session"], False)

    def test_threshold_run_yesterday_sets_hard_session_recency_on_both_paths(self):
        as_of = date(2026, 11, 29)
        hr_zone_times = [1300, 250, 250, 700, 100, 0, 0]
        raw_run = {
            "id": "run",
            "type": "Run",
            "start_date_local": "2026-11-28T16:30:00",
            "moving_time": 2600,
            "icu_training_load": 44,
            "icu_zone_times": None,
            "icu_hr_zone_times": hr_zone_times,
        }
        raw_hard_ride = {
            "id": "ride",
            "type": "Ride",
            "start_date_local": "2026-11-25T10:00:00",
            "moving_time": 3000,
            "icu_training_load": 90,
            "icu_zone_times": [{"id": "Z1", "secs": 2000}, {"id": "Z5", "secs": 1000}],
        }

        for raw_activities in ([raw_run], [raw_hard_ride, raw_run]):
            with self.subTest(activities=[activity["id"] for activity in raw_activities]):
                recency = analyze_week.compute_recency_fields(raw_activities, as_of, 50)
                exported = [
                    prepare_activities.extract_fields(activity) for activity in raw_activities
                ]
                summary = {"ctl": 50}
                prepare_week_for_coach._update_hard_session_recency(summary, exported, as_of)

                self.assertEqual(recency["days_since_last_hard_session"], 1)
                self.assertEqual(summary["days_since_last_hard_session"], 1)

        exported_run = prepare_activities.extract_fields(raw_run)
        self.assertEqual(exported_run["training_distribution"], "Threshold")
        self.assertEqual(analyze_week._infer_distribution_label(raw_run), "Threshold")
        self.assertIs(
            prepare_week_for_coach.annotate_hard_sessions([exported_run], current_ctl=50)[0][
                "is_hard_session"
            ],
            True,
        )
        self.assertEqual(
            analyze_week.compute_recency_fields([raw_hard_ride, raw_run], as_of, 50)[
                "days_since_last_hiit"
            ],
            4,
        )

        same_zones_as_ride = {**raw_run, "type": "Ride"}
        self.assertIsNone(
            analyze_week.compute_recency_fields([same_zones_as_ride], as_of, 50)[
                "days_since_last_hard_session"
            ]
        )
        self.assertIs(
            prepare_week_for_coach.annotate_hard_sessions(
                [prepare_activities.extract_fields(same_zones_as_ride)], current_ctl=50
            )[0]["is_hard_session"],
            False,
        )

    def test_hard_session_reason_names_the_deciding_rule(self):
        returning_run = {
            "type": "Run",
            "training_distribution": "Base",
            "training_load": 30,
            "run_status_before": "returning",
        }
        cases = (
            ({"type": "Ride", "training_distribution": "HIIT", "training_load": 40}, "intensity"),
            ({"type": "Ride", "training_distribution": "Polarized", "training_load": 40}, "intensity"),
            ({"type": "Ride", "training_distribution": "Threshold", "training_load": 60}, "intensity"),
            ({"type": "Run", "training_distribution": "Threshold", "training_load": 44}, "intensity"),
            ({"type": "Ride", "training_distribution": "Base", "training_load": 40, "rpe": 7}, "rpe"),
            ({"type": "Ride", "training_distribution": "Threshold", "training_load": 44, "rpe": 8}, "rpe"),
            ({"type": "Ride", "training_distribution": "Base", "training_load": 125}, "load"),
            ({"type": "WeightTraining", "strength_phase": "maximum"}, "strength_maximum"),
            ({"type": "WeightTraining", "tags": ["strength-maximum"]}, "strength_maximum"),
            (returning_run, "returning_run"),
            # Precedence: intensity > rpe > load > returning_run.
            ({**returning_run, "training_distribution": "Threshold"}, "intensity"),
            ({**returning_run, "rpe": 8}, "rpe"),
            ({**returning_run, "training_load": 125}, "load"),
            (
                {"type": "Ride", "training_distribution": "HIIT", "training_load": 300, "rpe": 9},
                "intensity",
            ),
            ({"type": "Ride", "training_distribution": "Base", "training_load": 300, "rpe": 9}, "rpe"),
            # Not hard.
            ({"type": "Ride", "training_distribution": "Base", "training_load": 40}, None),
            ({"type": "Ride", "training_distribution": "Threshold", "training_load": 44}, None),
            ({"type": "Run", "training_distribution": "Base", "training_load": 30}, None),
            ({**returning_run, "run_status_before": None}, None),
            ({**returning_run, "type": "Ride"}, None),
            (
                {"type": "WeightTraining", "strength_phase": "adaptation", "training_load": 300, "rpe": 9},
                None,
            ),
            (
                {"type": "WeightTraining", "tags": ["strength-maximum"], "strength_phase": "maintenance"},
                None,
            ),
        )
        for activity, expected in cases:
            with self.subTest(activity=activity):
                self.assertEqual(
                    prepare_week_for_coach.annotate_hard_sessions([activity], current_ctl=50)[0][
                        "hard_session_reason"
                    ],
                    expected,
                )
                self.assertIs(
                    analyze_week.is_hard_session(activity, current_ctl=50),
                    expected is not None,
                )

    def test_annotate_hard_sessions_places_reason_next_to_flag(self):
        activities = [
            {
                "type": "Run",
                "date": "2026-11-28",
                "training_distribution": "Base",
                "training_distribution_reason": "Z1+2 96.0% >= 85%",
                "training_load": 30,
                "run_status_before": "returning",
                "is_hard_session": False,
                "hard_session_reason": "intensity",
            },
            {"type": "WeightTraining", "date": "2026-11-27", "tags": ["strength-adaptation"]},
        ]

        annotated = prepare_week_for_coach.annotate_hard_sessions(activities, current_ctl=50)

        keys = list(annotated[0])
        self.assertEqual(keys[keys.index("is_hard_session") + 1], "hard_session_reason")
        self.assertEqual(keys[keys.index("is_hard_session") - 1], "training_distribution_reason")
        self.assertEqual(keys.count("hard_session_reason"), 1)
        self.assertEqual(
            (annotated[0]["is_hard_session"], annotated[0]["hard_session_reason"]),
            (True, "returning_run"),
        )
        self.assertEqual(
            (annotated[1]["is_hard_session"], annotated[1]["hard_session_reason"]),
            (False, None),
        )
        self.assertEqual(list(annotated[1])[-2:], ["is_hard_session", "hard_session_reason"])
        from intervals_icu.week_data_schema import Activity

        for activity in annotated:
            Activity.model_validate(activity)

        summary = {"ctl": 50}
        prepare_week_for_coach._update_hard_session_recency(
            summary, annotated, date(2026, 11, 29)
        )
        self.assertEqual(summary["days_since_last_hard_session"], 1)

    def test_only_a_returning_status_makes_an_easy_run_hard(self):
        easy_run = {"type": "Run", "training_distribution": "Base", "training_load": 30}
        cases = (
            ({**easy_run, "run_status_before": "returning"}, True),
            ({**easy_run, "run_status_before": "building"}, False),
            ({**easy_run, "run_status_before": "established"}, False),
            (easy_run, False),
            ({**easy_run, "type": "Ride", "run_status_before": "returning"}, False),
            (
                {**easy_run, "type": "Ride", "training_distribution": "Threshold",
                 "training_load": 60, "run_status_before": "established"},
                True,
            ),
        )
        for activity, expected in cases:
            with self.subTest(activity=activity):
                self.assertIs(analyze_week.is_hard_session(activity, current_ctl=50), expected)

    def test_fueling_form_prioritizes_durability_limited_flag(self):
        fueling_data = {
            "weekly_summary": {
                "avg_carbs_per_hour": 55,
                "number_of_underfueled_sessions": 0,
                "number_of_long_rides": 1,
                "avg_fueling_ratio": 0.6,
            },
            "activities": [
                {"name": "Long drift ride", "carbs_per_hour": 45},
            ],
        }
        activities = [
            {
                "name": "Long drift ride",
                "type": "Ride",
                "moving_time": 2 * 3600,
                "training_distribution": "Base",
                "decoupling": 9.2,
            },
        ]

        result = analyze_week.analyse_fueling_form(-0.35, fueling_data, activities)

        self.assertEqual(result["fueling_status"], "moderate")
        self.assertTrue(result["durability_limited_by_fueling"])
        self.assertEqual(result["interpretation"], "Durability appears limited by fueling")
        self.assertNotIn("adequate", result["interpretation"])

    def test_short_high_decoupling_ride_does_not_limit_durability_by_fueling(self):
        fueling_data = {
            "weekly_summary": {
                "avg_carbs_per_hour": 55,
                "number_of_underfueled_sessions": 0,
                "number_of_long_rides": 1,
                "avg_fueling_ratio": 0.6,
            },
            "activities": [
                {"name": "Short drift ride", "carbs_per_hour": 45},
            ],
        }
        activities = [
            {
                "name": "Short drift ride",
                "type": "Ride",
                "moving_time": 55 * 60,
                "decoupling": 9.2,
            },
        ]

        result = analyze_week.analyse_fueling_form(-0.35, fueling_data, activities)

        self.assertFalse(result["durability_limited_by_fueling"])
        self.assertEqual(result["interpretation"], "High training load, but fueling is adequate")


if __name__ == "__main__":
    unittest.main()
