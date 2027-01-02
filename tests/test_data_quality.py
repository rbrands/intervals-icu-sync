import asyncio
import contextlib
import copy
import importlib.util
import io
import json
import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from intervals_icu.data_quality import check_athlete_data, check_athlete_data_json
from intervals_icu.prompt_templates import render_coach_prompt


def complete_data():
    return {
        "current_date": "2026-10-11",
        "week_starting": "2026-10-05",
        "lookback_days": 7,
        "metrics": {
            "ftp": 250, "rolling_ftp": 250, "eftp": 250,
            "w_prime": 20000, "rolling_w_prime": 20000,
            "resting_hr": 50, "hrv": None, "sleep_secs": None,
            "power_profile": {"p20min": {"watts": 270}, "period_days": 42},
        },
        "week_summary": {"training_plan": [{"week": "2026-10-05", "phase": "Base"},
                                           {"week": "2026-10-12", "phase": "Build"}]},
        "activities": [
            {"date": day, "rpe": 0, "carbs_ingested_g": 0}
            for day in ("2026-10-04", "2026-10-07", "2026-10-11")
        ],
        "training_load_history": [{"weekly_load_target": 0}],
    }


def area(report, name):
    return next(check for check in report["checks"] if check["area"] == name)


class DataQualityTests(unittest.TestCase):
    def test_complete_report_and_no_mutation(self):
        data = complete_data()
        original = copy.deepcopy(data)
        report = check_athlete_data(data)
        self.assertEqual(data, original)
        self.assertEqual(report["overall"], "Good")
        self.assertEqual(report["non_ok_count"], 0)
        self.assertEqual(len(report["checks"]), 8)
        self.assertTrue(all(check["status"] == "OK" for check in report["checks"]))
        self.assertEqual(len(report["report_text"].splitlines()), 9)
        self.assertEqual(json.loads(check_athlete_data_json(json.dumps(data))), report)

    def test_exact_comparison_thresholds_in_both_directions(self):
        for baseline, estimate_name, check_name in (
            ("ftp", "rolling_ftp", "ftp_consistency"),
            ("ftp", "eftp", "ftp_consistency"),
            ("w_prime", "rolling_w_prime", "w_prime_consistency"),
        ):
            for delta, status in (
                (9.999, "OK"), (10, "Warning"), (20, "Warning"), (20.001, "Missing"),
            ):
                for direction in (-1, 1):
                    with self.subTest(field=estimate_name, delta=delta, direction=direction):
                        data = complete_data()
                        data["metrics"][baseline] = 100
                        if baseline == "ftp":
                            data["metrics"]["rolling_ftp"] = 100
                            data["metrics"]["eftp"] = 100
                        data["metrics"][estimate_name] = 100 + direction * delta
                        check = area(check_athlete_data(data), check_name)
                        self.assertEqual(check["status"], status)
                        if status == "Missing":
                            self.assertIn("inconsistent", check["explanation"])

    def test_missing_and_non_positive_comparison_values(self):
        for field in ("ftp", "rolling_ftp", "eftp", "w_prime", "rolling_w_prime"):
            for value in (None, 0, -1):
                with self.subTest(field=field, value=value):
                    data = complete_data()
                    data["metrics"][field] = value
                    name = "w_prime_consistency" if "w_prime" in field else "ftp_consistency"
                    self.assertEqual(area(check_athlete_data(data), name)["status"], "Missing")

    def test_p20_context_does_not_change_status_or_overall(self):
        data = complete_data()
        data["metrics"]["power_profile"]["p20min"]["watts"] = 200
        report = check_athlete_data(data)
        check = area(report, "ftp_consistency")
        self.assertEqual(report["overall"], "Good")
        self.assertEqual(check["status"], "OK")
        self.assertIn("42-day", check["context"][0])
        self.assertIn("not a data error", check["context"][0])
        self.assertEqual(check["evidence"]["p20min_implied_ftp"], 190)

    def test_p20_exact_twenty_percent_is_not_flagged(self):
        data = complete_data()
        data["metrics"]["ftp"] = 95
        data["metrics"]["rolling_ftp"] = 95
        data["metrics"]["eftp"] = 95
        data["metrics"]["power_profile"]["p20min"]["watts"] = 80
        self.assertEqual(area(check_athlete_data(data), "ftp_consistency")["context"], [])

    def test_absent_power_profile_does_not_affect_ftp_comparison(self):
        data = complete_data()
        del data["metrics"]["power_profile"]
        self.assertEqual(area(check_athlete_data(data), "ftp_consistency")["status"], "OK")

    def test_season_plan_requires_macrocycle_phase_for_both_weeks(self):
        data = complete_data()
        data["week_summary"]["training_plan"] = [
            {"week": "2026-10-05", "day_constraints": [{"type": "LIMITED"}]},
            {"week": "2026-10-12", "day_constraints": [{"type": "UNAVAILABLE"}]},
        ]
        check = area(check_athlete_data(data), "season_plan")
        self.assertEqual(check["status"], "Missing")
        self.assertTrue(check["evidence"]["current_week_present"])
        self.assertTrue(check["evidence"]["next_week_present"])
        self.assertFalse(check["evidence"]["current_week_phase_present"])
        self.assertFalse(check["evidence"]["next_week_phase_present"])

        data["week_summary"]["training_plan"][0]["phase"] = "Base"
        check = area(check_athlete_data(data), "season_plan")
        self.assertEqual(check["status"], "Warning")
        self.assertTrue(check["evidence"]["current_week_phase_present"])
        self.assertFalse(check["evidence"]["next_week_phase_present"])

        data["week_summary"]["training_plan"][1]["phase"] = "Build"
        self.assertEqual(area(check_athlete_data(data), "season_plan")["status"], "OK")

    def test_missing_empty_or_next_week_only_plan(self):
        for summary in (None, {}, {"training_plan": None}, {"training_plan": []},
                        {"training_plan": [{"week": "2026-10-05"}]},
                        {"training_plan": [{"week": "2026-10-12", "phase": "Build"}]}):
            with self.subTest(summary=summary):
                data = complete_data()
                data["week_summary"] = summary
                self.assertNotEqual(area(check_athlete_data(data), "season_plan")["status"], "OK")

    def test_wellness_non_null_rule(self):
        for field in ("resting_hr", "hrv", "sleep_secs"):
            data = complete_data()
            data["metrics"].update(resting_hr=None, hrv=None, sleep_secs=None)
            self.assertEqual(area(check_athlete_data(data), "wellness_tracking")["status"], "Missing")
            data["metrics"][field] = 0
            self.assertEqual(area(check_athlete_data(data), "wellness_tracking")["status"], "OK")

    def test_window_includes_lower_boundary_and_today_but_not_future(self):
        data = complete_data()
        data["activities"] += [
            {"date": "2026-10-03"}, {"date": "2026-10-12"},
        ]
        report = check_athlete_data(data)
        self.assertEqual(area(report, "recent_activity_density")["evidence"]["activity_count"], 3)
        self.assertEqual(area(report, "activity_feedback")["status"], "OK")

    def test_activity_density_and_empty_feedback(self):
        for count, status in ((0, "Missing"), (1, "Warning"), (2, "Warning"), (3, "OK")):
            data = complete_data()
            data["activities"] = data["activities"][:count]
            report = check_athlete_data(data)
            self.assertEqual(area(report, "recent_activity_density")["status"], status)
            self.assertEqual(area(report, "activity_feedback")["status"], "OK" if count else "Missing")

    def test_feedback_partial_and_completely_missing_fields(self):
        for field in ("rpe", "carbs_ingested_g"):
            for missing_count, status in ((1, "Warning"), (2, "Warning"), (3, "Missing")):
                data = complete_data()
                for activity in data["activities"][:missing_count]:
                    activity.pop(field)
                check = area(check_athlete_data(data), "activity_feedback")
                self.assertEqual(check["status"], status)

    def test_feedback_complementary_gaps_are_warning(self):
        data = complete_data()
        data["activities"][0]["rpe"] = None
        data["activities"][1]["carbs_ingested_g"] = None
        self.assertEqual(area(check_athlete_data(data), "activity_feedback")["status"], "Warning")

    def test_strength_activities_do_not_require_rpe_or_carbohydrate_intake(self):
        data = complete_data()
        data["activities"] = [
            {"date": "2026-10-07", "type": "WeightTraining"},
            {"date": "2026-10-08", "type": "WeightTraining", "rpe": None, "carbs_ingested_g": None},
        ]
        report = check_athlete_data(data)
        check = area(report, "activity_feedback")
        self.assertEqual(check["status"], "OK")
        self.assertEqual(check["evidence"]["activity_count"], 2)
        self.assertEqual(check["evidence"]["applicable_activities"], 0)
        self.assertEqual(check["evidence"]["strength_activities_excluded"], 2)
        self.assertEqual(check["evidence"]["rpe_recorded"], 0)
        self.assertEqual(check["evidence"]["carbs_recorded"], 0)
        self.assertIn("0/0 applicable activities", check["explanation"])
        self.assertEqual(report["non_ok_count"], 1)
        self.assertEqual(area(report, "recent_activity_density")["status"], "Warning")

    def test_mixed_strength_and_ride_only_checks_ride_feedback(self):
        data = complete_data()
        data["activities"] = [
            {"date": "2026-10-07", "type": "WeightTraining"},
            {"date": "2026-10-08", "type": "Ride", "rpe": 5, "carbs_ingested_g": 50},
        ]
        check = area(check_athlete_data(data), "activity_feedback")
        self.assertEqual(check["status"], "OK")
        self.assertEqual(check["evidence"]["applicable_activities"], 1)
        self.assertEqual(check["evidence"]["strength_activities_excluded"], 1)
        self.assertEqual(check["evidence"]["rpe_recorded"], 1)
        self.assertEqual(check["evidence"]["carbs_recorded"], 1)
        data["activities"][1]["rpe"] = None
        self.assertEqual(area(check_athlete_data(data), "activity_feedback")["status"], "Missing")

    def test_runs_require_rpe_but_no_carbohydrate_intake(self):
        ride = {"date": "2026-10-07", "type": "Ride", "rpe": 5, "carbs_ingested_g": 60}
        run = {"date": "2026-10-08", "type": "Run", "rpe": 4}
        cases = (
            ("rides complete, runs with RPE only",
             [ride, {**ride, "type": "VirtualRide"}, run, {**run, "type": "TrailRun"}],
             "OK", (4, 4), (2, 2)),
            ("run without RPE", [ride, run, {"date": "2026-10-09", "type": "VirtualRun"}],
             "Warning", (2, 3), (1, 1)),
            ("only runs with RPE", [run, {**run, "carbs_ingested_g": None}],
             "OK", (2, 2), (0, 0)),
            ("only runs without RPE", [{"date": "2026-10-08", "type": "Run"}],
             "Missing", (0, 1), (0, 0)),
            ("ride without carbs is not rescued by a run with carbs",
             [{**ride, "carbs_ingested_g": None}, {**run, "carbs_ingested_g": 30}],
             "Missing", (2, 2), (0, 1)),
            ("one of two rides without carbs",
             [ride, {**ride, "carbs_ingested_g": None}, run],
             "Warning", (3, 3), (1, 2)),
            ("strength is excluded from both",
             [ride, run, {"date": "2026-10-09", "type": "WeightTraining"}],
             "OK", (2, 2), (1, 1)),
        )
        for label, activities, status, rpe, carbs in cases:
            with self.subTest(label):
                data = complete_data()
                data["activities"] = activities
                check = area(check_athlete_data(data), "activity_feedback")
                evidence = check["evidence"]

                self.assertEqual(check["status"], status)
                self.assertEqual(
                    (evidence["rpe_recorded"], evidence["rpe_applicable_activities"]), rpe,
                )
                self.assertEqual(
                    (evidence["carbs_recorded"], evidence["carbs_applicable_activities"]), carbs,
                )
                self.assertEqual(evidence["applicable_activities"], rpe[1])
                self.assertIn(
                    f"RPE is recorded for {rpe[0]}/{rpe[1]} applicable activities (rides, "
                    f"runs and swims) and carbohydrate intake for {carbs[0]}/{carbs[1]} rides.",
                    check["explanation"],
                )
                self.assertIn(
                    "Runs and swims are excluded from carbohydrate tracking", check["explanation"],
                )

    def test_swims_require_rpe_but_no_carbohydrate_intake(self):
        ride = {"date": "2026-10-07", "type": "Ride", "rpe": 5, "carbs_ingested_g": 60}
        swim = {"date": "2026-10-08", "type": "Swim", "rpe": 4}
        cases = (
            ("swim only", [swim], "OK", (1, 1), (0, 0)),
            ("complete ride and swim", [ride, swim], "OK", (2, 2), (1, 1)),
            ("swim without RPE", [ride, {**swim, "rpe": None}], "Warning", (1, 2), (1, 1)),
            ("swim only without RPE", [{**swim, "rpe": None}], "Missing", (0, 1), (0, 0)),
            ("swim carbs do not replace ride carbs",
             [{**ride, "carbs_ingested_g": None}, {**swim, "carbs_ingested_g": 30}],
             "Missing", (2, 2), (0, 1)),
        )
        for label, activities, status, rpe, carbs in cases:
            with self.subTest(label):
                data = complete_data()
                data["activities"] = activities
                check = area(check_athlete_data(data), "activity_feedback")
                evidence = check["evidence"]
                self.assertEqual(check["status"], status)
                self.assertEqual(
                    (evidence["rpe_recorded"], evidence["rpe_applicable_activities"]), rpe,
                )
                self.assertEqual(
                    (evidence["carbs_recorded"], evidence["carbs_applicable_activities"]), carbs,
                )

    def test_activity_feedback_fix_names_rides_and_runs_separately(self):
        data = complete_data()
        data["activities"].append({"date": "2026-10-10", "type": "Run"})
        data["metrics"]["run"] = {"lthr": 169}

        report = check_athlete_data(data)

        self.assertEqual(area(report, "activity_feedback")["status"], "Warning")
        self.assertEqual(
            report["suggested_fix"],
            "Record RPE for recent rides, runs and swims and carbohydrate intake for rides.",
        )

    def test_strength_untagged_is_ok_without_reminder_or_strength_summary(self):
        for strength in (None, {"current_phase": None, "tagging_reminder_needed": False},
                         {"tagging_reminder_needed": False}, {}):
            with self.subTest(strength=strength):
                data = complete_data()
                data["activities"].append({
                    "date": "2026-10-07", "type": "WeightTraining", "id": "i1", "name": "Gym",
                })
                if strength is not None:
                    data["week_summary"]["strength"] = strength
                report = check_athlete_data(data)
                check = area(report, "strength_untagged")
                self.assertEqual(check["status"], "OK")
                self.assertFalse(check["evidence"]["tagging_reminder_needed"])
                self.assertEqual(check["evidence"]["untagged_activities"], [])
                self.assertEqual(report["overall"], "Good")
                self.assertNotIn("Tag the listed", report["suggested_fix"])

    def test_strength_untagged_warning_lists_untagged_sessions_in_both_iso_weeks(self):
        data = complete_data()
        data["week_summary"]["strength"] = {
            "current_phase": "maximum", "tagging_reminder_needed": True,
        }
        data["activities"] = [
            {"date": "2026-10-07", "type": "WeightTraining", "id": "i2", "name": "Gym B",
             "tags": ["strength"], "rpe": 0, "carbs_ingested_g": 0},
            {"date": "2026-09-28", "type": "WeightTraining", "id": "i1", "name": "Gym A",
             "tags": [], "rpe": 0, "carbs_ingested_g": 0},
            {"date": "2026-09-27", "type": "WeightTraining", "id": "i0", "name": "Too old"},
            {"date": "2026-10-12", "type": "WeightTraining", "id": "i9", "name": "Future"},
            {"date": "2026-10-09", "type": "WeightTraining", "id": "i3", "name": "Tagged",
             "tags": ["Strength-Maximum"]},
            {"date": "2026-10-10", "type": "Ride", "id": "r1", "name": "Ride", "tags": [],
             "rpe": 0, "carbs_ingested_g": 0},
        ]
        report = check_athlete_data(data)
        check = area(report, "strength_untagged")
        self.assertEqual(check["status"], "Warning")
        self.assertEqual(check["evidence"]["untagged_activities"], [
            {"date": "2026-09-28", "name": "Gym A", "id": "i1"},
            {"date": "2026-10-07", "name": "Gym B", "id": "i2"},
        ])
        self.assertEqual(check["evidence"]["suggested_tag"], "strength-maximum")
        self.assertEqual(check["evidence"]["window_start"], "2026-09-28")
        self.assertEqual(check["evidence"]["window_end"], "2026-10-11")
        self.assertIn("2026-10-07 Gym B (id i2)", check["explanation"])
        self.assertIn("strength-maximum", check["explanation"])
        self.assertIn("Strength tagging: Warning", report["report_text"])
        self.assertEqual(
            [c["area"] for c in report["checks"] if c["status"] != "OK"], ["strength_untagged"],
        )
        self.assertEqual(report["overall"], "Partial")
        self.assertEqual(
            report["suggested_fix"],
            "Tag the session with a strength-<phase> tag so it counts toward the phase.",
        )

    def test_strength_untagged_suggests_adaptation_without_phase_or_listed_activities(self):
        data = complete_data()
        data["week_summary"]["strength"] = {"current_phase": None, "tagging_reminder_needed": True}
        check = area(check_athlete_data(data), "strength_untagged")
        self.assertEqual(check["status"], "Warning")
        self.assertEqual(check["evidence"]["suggested_tag"], "strength-adaptation")
        self.assertEqual(check["evidence"]["untagged_activities"], [])
        self.assertIn("outside the exported activity list", check["explanation"])

    def test_inferred_strength_warning_uses_session_phase_not_current_phase(self):
        data = complete_data()
        data["week_summary"]["strength"] = {
            "current_phase": "maximum", "tagging_reminder_needed": True,
        }
        data["activities"].append({
            "id": "inferred", "name": "Gym", "date": "2026-10-07",
            "type": "WeightTraining", "tags": [],
            "strength_phase": "adaptation", "strength_phase_source": "inferred",
            "strength_tagging_reminder_needed": True,
        })
        report = check_athlete_data(data)
        check = area(report, "strength_untagged")
        self.assertEqual(check["status"], "Warning")
        self.assertIn("counted as adaptation - tag the session if it was a different phase",
                      check["explanation"])
        self.assertNotIn("cannot be tracked", check["explanation"])
        self.assertEqual(check["evidence"]["untagged_activities"], [{
            "id": "inferred", "name": "Gym", "date": "2026-10-07",
            "phase_source": "inferred", "phase": "adaptation",
        }])
        self.assertEqual(report["non_ok_count"], 1)
        self.assertEqual(
            report["suggested_fix"],
            "Untagged strength sessions are counted as the current phase. "
            "Tag a session only if it was a different phase.",
        )
        self.assertTrue(report["report_text"].endswith(report["suggested_fix"]))
        data["week_summary"]["strength"]["tagging_reminder_needed"] = False
        report = check_athlete_data(data)
        self.assertEqual(area(report, "strength_untagged")["status"], "OK")
        self.assertEqual(area(report, "strength_untagged")["evidence"]["untagged_activities"], [])
        self.assertEqual(report["non_ok_count"], 0)

    def test_strength_warning_distinguishes_inferred_none_and_planned_sessions(self):
        data = complete_data()
        data["week_summary"]["strength"] = {
            "current_phase": "adaptation", "tagging_reminder_needed": True,
        }
        for source, needed in (("none", True), ("inferred", True), ("planned", False),
                               ("planned_week", False), ("inferred", False)):
            data["activities"].append({
                "id": f"{source}-{needed}", "name": "Gym", "date": "2026-10-07",
                "type": "WeightTraining", "tags": [],
                "strength_phase": None if source == "none" else "adaptation",
                "strength_phase_source": source, "strength_tagging_reminder_needed": needed,
            })
        check = area(check_athlete_data(data), "strength_untagged")
        self.assertEqual(
            [entry["id"] for entry in check["evidence"]["untagged_activities"]],
            ["none-True", "inferred-True"],
        )
        self.assertIn("no canonical strength phase tag", check["explanation"])
        self.assertIn("Suggested tag: strength-adaptation", check["explanation"])
        self.assertIn("counted as adaptation", check["explanation"])

    def test_strength_summary_guidance_matches_session_sources(self):
        counted = (
            "Untagged strength sessions are counted as the current phase. "
            "Tag a session only if it was a different phase."
        )
        unresolved = "Tag the session with a strength-<phase> tag so it counts toward the phase."
        for sources, phase, expected in (
            (["inferred"], "adaptation", counted),
            (["none"], None, unresolved),
            (["none"], "adaptation", unresolved),
            (["inferred", "none"], "adaptation", counted + " " + unresolved),
            ([None], None, unresolved),
            ([], None, unresolved),
            ([], "adaptation", counted),
        ):
            with self.subTest(sources=sources, phase=phase):
                data = complete_data()
                data["week_summary"]["strength"] = {
                    "current_phase": phase, "tagging_reminder_needed": True,
                }
                for source in sources:
                    activity = {
                        "type": "WeightTraining", "date": "2026-10-07", "tags": [],
                    }
                    if source is not None:
                        activity["strength_phase_source"] = source
                        activity["strength_phase"] = "adaptation" if source == "inferred" else None
                    data["activities"].append(activity)
                report = check_athlete_data(data)
                self.assertEqual(report["suggested_fix"], expected)
                self.assertTrue(report["report_text"].endswith(expected))
                self.assertEqual(area(report, "strength_untagged")["status"], "Warning")
                if "none" in sources:
                    self.assertIn(unresolved, area(report, "strength_untagged")["explanation"])

    def test_inferred_session_without_phase_is_invalid(self):
        data = complete_data()
        data["activities"].append({
            "type": "WeightTraining", "date": "2026-10-07",
            "strength_phase_source": "inferred",
        })
        with self.assertRaisesRegex(ValueError, "must have a strength_phase"):
            check_athlete_data(data)

    def test_strength_untagged_warning_ranks_after_missing_areas_in_suggested_fix(self):
        data = complete_data()
        data["week_summary"]["strength"] = {"tagging_reminder_needed": True}
        data["training_load_history"] = []
        self.assertIn("weekly load targets", check_athlete_data(data)["suggested_fix"])

    def test_invalid_strength_summary_shape_raises(self):
        data = complete_data()
        data["week_summary"]["strength"] = {"tagging_reminder_needed": "yes"}
        with self.assertRaisesRegex(ValueError, "Invalid athlete_data"):
            check_athlete_data(data)

    def test_history_any_non_null_target_including_zero(self):
        for history, status in (
            (None, "Missing"), ([], "Missing"), ([{}], "Missing"),
            ([{"weekly_load_target": None}, {"weekly_load_target": 0}], "OK"),
        ):
            data = complete_data()
            data["training_load_history"] = history
            self.assertEqual(area(check_athlete_data(data), "load_target_history")["status"], status)

    def test_overall_counts_areas_not_missing_individual_fields(self):
        data = complete_data()
        data["metrics"]["rolling_ftp"] = None
        data["metrics"]["eftp"] = None
        self.assertEqual(check_athlete_data(data)["non_ok_count"], 1)
        self.assertEqual(check_athlete_data(data)["overall"], "Partial")
        data["training_load_history"] = []
        self.assertEqual(check_athlete_data(data)["overall"], "Partial")
        data["week_summary"] = None
        self.assertEqual(check_athlete_data(data)["overall"], "Limited")
        self.assertIn("season plan", check_athlete_data(data)["suggested_fix"])

    def test_absent_sections_are_missing_not_invalid(self):
        data = {key: value for key, value in complete_data().items()
                if key in ("current_date", "week_starting", "lookback_days")}
        report = check_athlete_data(data)
        self.assertEqual(report["non_ok_count"], 7)
        self.assertEqual(len(report["checks"]), 8)
        self.assertEqual(area(report, "strength_untagged")["status"], "OK")
        self.assertEqual(report["overall"], "Limited")

    def test_invalid_metadata_and_shapes_raise_explicit_errors(self):
        for update in (
            {"current_date": "not-a-date"}, {"week_starting": "2026-10-06"},
            {"lookback_days": 0}, {"lookback_days": True}, {"lookback_days": "7"},
            {"metrics": []}, {"activities": [{}]}, {"activities": [{"date": "bad"}]},
            {"week_summary": {"training_plan": {}}},
            {"metrics": {"ftp": True}}, {"metrics": {"ftp": float("nan")}},
            {"metrics": {"ftp": float("inf")}},
            {"lookback_days": 999999999999},
        ):
            with self.subTest(update=update):
                data = complete_data()
                data.update(update)
                with self.assertRaisesRegex(ValueError, "Invalid athlete_data"):
                    check_athlete_data(data)
        for field in ("current_date", "week_starting", "lookback_days"):
            data = complete_data()
            del data[field]
            with self.assertRaisesRegex(ValueError, field):
                check_athlete_data(data)

    def test_invalid_json_and_payload_errors_do_not_echo_data(self):
        for payload in ("{secret-key", "[]", "null", '{"metrics": "secret-key"}',
                        '{"current_date": "secret-key", "week_starting": "bad", "lookback_days": 7}'):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError) as caught:
                    check_athlete_data_json(payload)
                self.assertNotIn("secret-key", str(caught.exception))

    def test_consistency_prompt_prefers_tool_and_retains_manual_feedback_rules(self):
        prompt = render_coach_prompt("consistency", "en")
        self.assertIn("check_athlete_data", prompt)
        self.assertIn("carbs_ingested_g", prompt)
        self.assertIn("10-20% (inclusive)", prompt)


RUN_SETTINGS_FIX = (
    "Set a run threshold heart rate in the intervals.icu Run sport settings. "
    "Starting point: cycling threshold heart rate plus about 5-10 bpm, or the "
    "lactate threshold estimate from your watch; refine it after a few weeks of "
    "regular running."
)


def runner_data(run_lthr=169, cycling_lthr=166, threshold_pace="4:10"):
    """Complete data plus one run in the lookback window and run sport settings."""
    data = complete_data()
    data["activities"].append(
        {"date": "2026-10-10", "type": "Run", "rpe": 3, "carbs_ingested_g": 0}
    )
    data["metrics"]["lthr"] = cycling_lthr
    data["metrics"]["run"] = {
        "lthr": run_lthr,
        "max_hr": 186,
        "hr_zones_bpm": [142, 151, 159, 168, 173, 178, 186],
        "threshold_pace_per_km": threshold_pace,
    }
    data["week_summary"]["running"] = {
        "status": "building",
        "status_reason": "Runs in 2 of the last 4 weeks.",
        "days_since_last_run": 1,
        "runs_per_7d_last_6": [0, 0, 0, 0, 1, 1],
        "run_minutes_per_7d_last_6": [0, 0, 0, 0, 62, 44],
        "longest_run_minutes_last_28d": 62,
    }
    return data


def areas(report):
    return [check["area"] for check in report["checks"]]


class RunSettingsQualityTests(unittest.TestCase):
    def test_athlete_without_runs_gets_no_run_settings_check(self):
        for running in ("absent", None):
            with self.subTest(running=running):
                data = complete_data()
                data["metrics"]["run"] = None
                if running != "absent":
                    data["week_summary"]["running"] = running
                report = check_athlete_data(data)

                self.assertNotIn("run_settings", areas(report))
                self.assertEqual(len(report["checks"]), 8)
                self.assertEqual(report["overall"], "Good")
                self.assertNotIn("Run settings", report["report_text"])

    def test_last_run_older_than_28_days_gets_no_run_settings_check(self):
        data = complete_data()
        data["metrics"]["run"] = None
        data["week_summary"]["running"] = {
            "status": "returning", "runs_per_7d_last_6": [2, 1, 0, 0, 0, 0],
        }

        report = check_athlete_data(data)

        self.assertNotIn("run_settings", areas(report))
        self.assertEqual(report["overall"], "Good")

    def test_run_outside_lookback_but_within_28_days_emits_check(self):
        data = complete_data()
        data["metrics"]["run"] = None
        data["week_summary"]["running"] = {
            "status": "returning", "runs_per_7d_last_6": [0, 0, 1, 0, 0, 0],
        }

        check = area(check_athlete_data(data), "run_settings")

        self.assertEqual(check["status"], "Warning")
        self.assertEqual(check["evidence"]["runs_last_28d"], 1)

    def test_run_in_lookback_emits_check_without_running_block(self):
        for run_type in ("Run", "TrailRun", "VirtualRun"):
            with self.subTest(run_type=run_type):
                data = complete_data()
                data["activities"].append(
                    {"date": "2026-10-10", "type": run_type, "rpe": 3, "carbs_ingested_g": 0}
                )
                self.assertIn("run_settings", areas(check_athlete_data(data)))

        ride_only = complete_data()
        ride_only["activities"].append(
            {"date": "2026-10-10", "type": "Ride", "rpe": 3, "carbs_ingested_g": 0}
        )
        self.assertNotIn("run_settings", areas(check_athlete_data(ride_only)))

    def test_missing_run_threshold_heart_rate_is_a_warning_with_the_fix_text(self):
        cases = {
            "no run settings": lambda metrics: metrics.update(run=None),
            "run key absent": lambda metrics: metrics.pop("run"),
            "lthr null": lambda metrics: metrics["run"].update(lthr=None),
            "lthr zero": lambda metrics: metrics["run"].update(lthr=0),
            "lthr negative": lambda metrics: metrics["run"].update(lthr=-5),
        }
        for label, change in cases.items():
            with self.subTest(label):
                data = runner_data()
                change(data["metrics"])
                report = check_athlete_data(data)
                check = area(report, "run_settings")

                self.assertEqual(check["status"], "Warning")
                self.assertIn(
                    "run heart rate zones and run load fall back to unsuitable values",
                    check["explanation"],
                )
                self.assertIn(RUN_SETTINGS_FIX, check["explanation"])
                self.assertEqual(report["suggested_fix"], RUN_SETTINGS_FIX)
                self.assertEqual((report["overall"], report["non_ok_count"]), ("Partial", 1))
                self.assertEqual(len(report["checks"]), 9)
                self.assertIn("Run settings: Warning", report["report_text"])

    def test_distinct_run_threshold_heart_rate_is_ok_without_hint(self):
        report = check_athlete_data(runner_data(run_lthr=169, cycling_lthr=166))
        check = area(report, "run_settings")

        self.assertEqual(check["status"], "OK")
        self.assertEqual(check["explanation"], "A run threshold heart rate is set.")
        self.assertEqual(
            check["evidence"], {"run_lthr": 169, "cycling_lthr": 166, "runs_last_28d": 2},
        )
        self.assertEqual(areas(report)[-1], "run_settings")
        self.assertEqual(report["overall"], "Good")
        self.assertEqual(report["suggested_fix"], "No data-quality fix is required.")
        self.assertEqual(len(report["report_text"].splitlines()), 10)

    def test_run_threshold_equal_to_cycling_threshold_is_ok_with_hint(self):
        report = check_athlete_data(runner_data(run_lthr=166, cycling_lthr=166))
        check = area(report, "run_settings")

        self.assertEqual(check["status"], "OK")
        self.assertIn("usually mean the cycling value was copied", check["explanation"])
        self.assertIn("typically a few beats higher", check["explanation"])
        self.assertEqual(report["overall"], "Good")

        without_cycling = area(
            check_athlete_data(runner_data(run_lthr=166, cycling_lthr=None)), "run_settings",
        )
        self.assertEqual(without_cycling["explanation"], "A run threshold heart rate is set.")

    def test_threshold_pace_never_changes_status_and_is_not_mentioned(self):
        for run_lthr, expected in ((169, "OK"), (None, "Warning")):
            for threshold_pace in (None, "4:10"):
                with self.subTest(run_lthr=run_lthr, threshold_pace=threshold_pace):
                    data = runner_data(run_lthr=run_lthr, threshold_pace=threshold_pace)
                    check = area(check_athlete_data(data), "run_settings")

                    self.assertEqual(check["status"], expected)
                    self.assertNotIn("pace", check["explanation"].lower())
                    self.assertNotIn("threshold_pace_per_km", check["evidence"])

    def test_run_settings_warning_ranks_after_missing_areas_in_suggested_fix(self):
        data = runner_data(run_lthr=None)
        data["training_load_history"] = []

        report = check_athlete_data(data)

        self.assertIn("weekly load targets", report["suggested_fix"])
        self.assertEqual(area(report, "run_settings")["status"], "Warning")


class DataQualityMcpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"INTERVALS_API_KEY": "test-key", "ATHLETE_ID": "test-athlete"}):
            spec = importlib.util.spec_from_file_location(
                "data_quality_local_mcp", REPO_ROOT / "scripts" / "mcp_server.py",
            )
            assert spec and spec.loader
            cls.local = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.local)
        from webservice import mcp_server
        cls.hosted = mcp_server

    def test_both_mcp_tools_return_identical_reports_without_fetching(self):
        data = complete_data()
        data["week_summary"]["strength"] = {
            "current_phase": "adaptation", "tagging_reminder_needed": True,
        }
        data["activities"].append({
            "date": "2026-10-07", "id": "gym", "name": "Gym", "type": "WeightTraining",
            "strength_phase": "adaptation", "strength_phase_source": "inferred",
            "strength_tagging_reminder_needed": True,
        })
        payload = json.dumps(data)
        for server in (self.local, self.hosted):
            with patch.object(server, "prepare_week_data", side_effect=AssertionError("No fetch")):
                report = server.check_athlete_data(payload)
                self.assertEqual(report, check_athlete_data(data))
                tool = server.mcp._tool_manager.get_tool("check_athlete_data")
                self.assertIsNotNone(tool)
                self.assertIn("athlete_data", tool.parameters["properties"])
                self.assertEqual(tool.output_schema["type"], "object")
                self.assertIn("checks", tool.output_schema["properties"])
                self.assertIn("overall", tool.output_schema["properties"])
                result = asyncio.run(server.mcp.call_tool(
                    "check_athlete_data", {"athlete_data": payload},
                ))
                self.assertEqual(json.loads(result.content[0].text), report)
                self.assertEqual(result.structured_content, report)
                self.assertNotIn("result", result.structured_content)

    def test_malformed_payload_raises_tool_error_and_hosted_logs(self):
        with self.assertRaises(ValueError):
            self.local.check_athlete_data("[]")
        with patch.object(self.hosted, "_emit_tool_error") as emit:
            with self.assertRaises(ValueError):
                self.hosted.check_athlete_data("[]")
            emit.assert_called_once()


class DataQualityLocalIntegrationTests(unittest.TestCase):
    def run_cli(self, payload, *args):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "coach_input.json"
            input_path.write_text(payload, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check_athlete_data.py"),
                 "--input", str(input_path), *args],
                cwd=directory, capture_output=True, text=True, check=False,
            )

    def test_cli_text_and_json_match_shared_report_from_any_directory(self):
        data = complete_data()
        data["week_summary"]["strength"] = {
            "current_phase": "adaptation", "tagging_reminder_needed": True,
        }
        data["activities"].append({
            "date": "2026-10-07", "id": "gym", "name": "Gym", "type": "WeightTraining",
            "strength_phase": "adaptation", "strength_phase_source": "inferred",
            "strength_tagging_reminder_needed": True,
        })
        expected = check_athlete_data(data)
        text = self.run_cli(json.dumps(data))
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertEqual(text.stdout.strip(), expected["report_text"])
        structured = self.run_cli(json.dumps(data), "--json")
        self.assertEqual(structured.returncode, 0, structured.stderr)
        self.assertEqual(json.loads(structured.stdout), expected)

    def test_cli_limited_report_is_successful_execution(self):
        data = complete_data()
        data["metrics"] = None
        result = self.run_cli(json.dumps(data), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["overall"], "Limited")

    def test_cli_invalid_inputs_exit_one_without_success_report(self):
        for payload in ("{", "[]", "{}"):
            with self.subTest(payload=payload):
                result = self.run_cli(payload)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Error:", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_cli_missing_file_exits_one(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check_athlete_data.py"),
                 "--input", str(Path(directory) / "missing.json")],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Error:", result.stderr)

    def test_cli_default_is_current_week_not_latest_file(self):
        spec = importlib.util.spec_from_file_location(
            "check_data_cli", REPO_ROOT / "scripts" / "check_athlete_data.py",
        )
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            processed = root / "data" / "processed"
            processed.mkdir(parents=True)
            data = complete_data()
            (processed / "coach_input_2026-10-05.json").write_text(json.dumps(data))
            with patch.object(module, "ROOT", root), patch.object(module, "date") as day:
                from datetime import date
                day.today.return_value = date(2026, 10, 11)
                with patch.object(sys, "argv", ["check_athlete_data.py"]), contextlib.redirect_stdout(io.StringIO()) as out:
                    module.main()
                self.assertIn("Overall data completeness: Good", out.getvalue())
                day.today.return_value = date(2026, 10, 12)
                with patch.object(sys, "argv", ["check_athlete_data.py"]), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        module.main()
                self.assertEqual(caught.exception.code, 1)

    def test_notebook_cell_uses_loaded_data_and_handles_legacy_exports(self):
        import pandas as pd
        notebook = json.loads((REPO_ROOT / "notebooks" / "week_summary.ipynb").read_text())
        code = "".join(next(
            cell["source"] for cell in notebook["cells"] if cell["id"] == "data-quality-check"
        ))
        data = complete_data()
        displays = []
        namespace = {
            "loaded": data, "data": data, "pd": pd, "display": displays.append,
            "input_file": REPO_ROOT / "data" / "processed" / "coach_input_2026-10-05.json",
        }
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, "data-quality-check", "exec"), namespace)
        self.assertEqual(namespace["quality_report"], check_athlete_data(data))
        self.assertEqual(len(displays[0]), 8)
        namespace["loaded"] = []
        with contextlib.redirect_stdout(io.StringIO()) as out:
            exec(compile(code, "data-quality-check", "exec"), namespace)
        self.assertIsNone(namespace["quality_report"])
        self.assertIn("unavailable", out.getvalue())
        self.assertEqual(len(displays), 1)


if __name__ == "__main__":
    unittest.main()
