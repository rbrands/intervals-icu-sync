import importlib.util
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(module_name: str, relative_path: str):
    module_path = REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


prepare_activities = _load_module(
    "prepare_activities_metric_filter_script",
    "scripts/prepare_activities_for_coach.py",
)
get_activities = _load_module(
    "get_activities_metric_filter_script",
    "scripts/get_activities.py",
)
analyze_week = _load_module(
    "analyze_week_metric_filter_script",
    "scripts/analyze_week.py",
)


def _activity(**overrides) -> dict:
    activity = {
        "id": "i1",
        "type": "Ride",
        "source": "GARMIN",
        "start_date_local": date.today().isoformat() + "T09:00:00",
        "moving_time": 2450,
        "icu_training_load": None,
        "tags": ["lactate-threshold-moderate"],
    }
    activity.update(overrides)
    return activity


def _zone_times(z1: int = 0, z2: int = 0, z3: int = 0, z4: int = 0, z5: int = 0) -> list[dict]:
    return [
        {"id": "Z1", "secs": z1},
        {"id": "Z2", "secs": z2},
        {"id": "Z3", "secs": z3},
        {"id": "Z4", "secs": z4},
        {"id": "Z5", "secs": z5},
    ]


class ActivityMetricFilteringTests(unittest.TestCase):
    def test_training_load_deltas_compare_previous_exported_activity(self):
        newest = _activity(
            id="newest", tags=[], icu_training_load=55,
            icu_ctl=45.2, icu_atl=52.1,
        )
        excluded = _activity(
            id="excluded", tags=[], icu_training_load=None,
            start_date_local=(date.today() - timedelta(days=1)).isoformat() + "T09:00:00",
            icu_ctl=44.8, icu_atl=51.0,
        )
        oldest = _activity(
            id="oldest", tags=[], icu_training_load=60,
            start_date_local=(date.today() - timedelta(days=2)).isoformat() + "T09:00:00",
            icu_ctl=44.1, icu_atl=53.3,
        )

        rides = prepare_activities.filter_activities([oldest, excluded, newest])
        rides.sort(key=lambda activity: activity.get("start_date_local") or "", reverse=True)
        exported = [prepare_activities.extract_fields(activity) for activity in rides]
        prepare_activities._add_training_load_deltas(exported)

        self.assertEqual([activity["id"] for activity in exported], ["newest", "oldest"])
        serialized_keys = list(json.loads(json.dumps(exported))[0])
        for field in ("ctl", "atl", "form_absolute"):
            self.assertEqual(serialized_keys.index(f"{field}_delta"), serialized_keys.index(field) + 1)
        self.assertEqual(
            (exported[0]["ctl"], exported[0]["atl"], exported[0]["form_absolute"]),
            (45.2, 52.1, -6.9),
        )
        self.assertEqual(
            (exported[0]["ctl_delta"], exported[0]["atl_delta"], exported[0]["form_absolute_delta"]),
            (1.1, -1.2, 2.3),
        )
        self.assertEqual(
            (exported[1]["ctl_delta"], exported[1]["atl_delta"], exported[1]["form_absolute_delta"]),
            (None, None, None),
        )

    def test_training_load_deltas_are_independently_null_when_values_are_missing(self):
        exported = [
            prepare_activities.extract_fields(_activity(icu_ctl=46, icu_atl=None)),
            prepare_activities.extract_fields(_activity(icu_ctl=44, icu_atl=47)),
            prepare_activities.extract_fields(_activity(icu_ctl=41, icu_atl=48)),
        ]

        prepare_activities._add_training_load_deltas(exported)

        self.assertEqual(exported[0]["ctl_delta"], 2.0)
        self.assertIsNone(exported[0]["atl_delta"])
        self.assertIsNone(exported[0]["form_absolute_delta"])
        self.assertEqual(exported[1]["ctl_delta"], 3.0)
        self.assertEqual(exported[1]["atl_delta"], -1.0)
        self.assertEqual(exported[1]["form_absolute_delta"], 4.0)
        self.assertIsNone(exported[2]["ctl_delta"])

    def test_tagged_activity_without_metrics_is_dropped(self):
        empty = _activity()

        self.assertEqual(prepare_activities.filter_activities([empty]), [])
        self.assertEqual(analyze_week.filter_activities([empty]), [])

    def test_tagged_activity_with_power_is_kept(self):
        with_power = _activity(icu_average_watts=210)

        self.assertEqual(len(prepare_activities.filter_activities([with_power])), 1)
        self.assertEqual(len(analyze_week.filter_activities([with_power])), 1)

    def test_tagged_activity_with_zone_times_is_kept(self):
        with_zones = _activity(icu_zone_times=[{"id": "Z2", "secs": 1800}])

        self.assertEqual(len(prepare_activities.filter_activities([with_zones])), 1)
        self.assertEqual(len(analyze_week.filter_activities([with_zones])), 1)

    def test_untagged_activity_above_load_threshold_is_kept(self):
        heavy = _activity(tags=[], icu_training_load=85)

        self.assertEqual(len(prepare_activities.filter_activities([heavy])), 1)
        self.assertEqual(len(analyze_week.filter_activities([heavy])), 1)

    def test_untagged_run_with_any_training_load_is_kept(self):
        light_run = _activity(type="Run", tags=[], icu_training_load=3)

        self.assertEqual(len(prepare_activities.filter_activities([light_run])), 1)
        self.assertEqual(len(analyze_week.filter_activities([light_run])), 1)

    def test_untagged_run_without_training_load_is_dropped(self):
        empty_run = _activity(type="Run", tags=[], icu_training_load=None)

        self.assertEqual(prepare_activities.filter_activities([empty_run]), [])
        self.assertEqual(analyze_week.filter_activities([empty_run]), [])

    def test_swim_without_training_load_is_kept_with_basic_fields(self):
        swim = _activity(type="Swim", tags=[], icu_training_load=None)

        self.assertIn("Swim", get_activities._SUPPORTED_ACTIVITY_TYPES)
        self.assertIn("Swim", prepare_activities._SUPPORTED_ACTIVITY_TYPES)
        self.assertTrue(get_activities._passes_load_filter(swim))
        self.assertTrue(prepare_activities._passes_load_filter(swim))
        self.assertEqual(prepare_activities.filter_activities([swim]), [swim])

        exported = prepare_activities.extract_fields(swim)
        self.assertEqual(exported["id"], "i1")
        self.assertEqual(exported["type"], "Swim")
        self.assertNotIn("training_distribution", exported)

    def test_weight_training_with_load_is_kept_by_both_activity_load_filters(self):
        strength = _activity(
            type="WeightTraining",
            tags=[],
            icu_training_load=25,
        )

        self.assertIn("WeightTraining", get_activities._SUPPORTED_ACTIVITY_TYPES)
        self.assertIn("WeightTraining", prepare_activities._SUPPORTED_ACTIVITY_TYPES)
        self.assertTrue(get_activities._passes_load_filter(strength))
        self.assertTrue(prepare_activities._passes_load_filter(strength))
        self.assertEqual(prepare_activities.filter_activities([strength]), [strength])

        light_strength = _activity(
            id="light-strength",
            type="WeightTraining",
            tags=[],
            icu_training_load=3,
        )
        self.assertTrue(get_activities._passes_load_filter(light_strength))
        self.assertTrue(prepare_activities._passes_load_filter(light_strength))
        self.assertEqual(prepare_activities.filter_activities([light_strength]), [light_strength])

    def test_weight_training_with_optional_load_is_kept(self):
        for load in (None, 0):
            for tags in ([], ["strength-maximum"]):
                with self.subTest(load=load, tags=tags):
                    strength = _activity(type="WeightTraining", tags=tags, icu_training_load=load)
                    self.assertTrue(get_activities._passes_load_filter(strength))
                    self.assertTrue(prepare_activities._passes_load_filter(strength))
                    self.assertEqual(prepare_activities.filter_activities([strength]), [strength])
                    self.assertEqual(analyze_week.filter_activities([strength]), [strength])
                    exported = prepare_activities.extract_fields(strength)
                    self.assertEqual(exported["training_load"], load)
                    prepare_activities._add_training_load_deltas([exported])
                    for field in ("ctl_delta", "atl_delta", "form_absolute_delta"):
                        self.assertIsNone(exported[field])
                    duplicate = dict(strength, source="STRAVA")
                    self.assertEqual(prepare_activities.filter_activities([duplicate]), [])
                    self.assertEqual(analyze_week.filter_activities([duplicate]), [])

    def test_raw_and_coach_exports_keep_strength_with_null_and_zero_load(self):
        strengths = [
            _activity(id=f"strength-{index}", type="WeightTraining",
                      tags=["strength-maximum"], icu_training_load=load)
            for index, load in enumerate((None, 0))
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            directory = Path(tmpdir)
            with (
                patch.object(get_activities, "API_KEY", "test-key"),
                patch.object(get_activities, "ATHLETE_ID", "test-athlete"),
                patch.object(get_activities, "DATA_DIR", directory),
                patch.object(get_activities, "get_activities", return_value=[
                    *strengths, dict(strengths[0], source="STRAVA"),
                ]),
            ):
                get_activities.main()
            raw = json.loads((directory / f"activities_{date.today().isoformat()}.json").read_text())
            self.assertEqual(raw, strengths)
            with (
                patch.object(prepare_activities, "OUTPUT_DIR", directory),
                patch.object(prepare_activities, "load_data", return_value=raw),
                patch.object(prepare_activities.subprocess, "run", return_value=Mock(returncode=0)),
            ):
                prepare_activities.main()
            monday = date.today() - timedelta(days=date.today().weekday())
            exported = json.loads((directory / f"coach_input_{monday.isoformat()}.json").read_text())
            self.assertEqual([row["training_load"] for row in exported], [None, 0])

    def test_weight_training_export_has_only_the_reduced_field_set(self):
        strength = _activity(
            type="WeightTraining",
            icu_training_load=25,
            icu_ctl=48.2,
            icu_atl=55.1,
            icu_rpe=8,
            tags=["strength-maximum"],
            description="Heavy lifting session",
            icu_average_watts=210,
            average_heartrate=145,
            max_heartrate=170,
            icu_zone_times=_zone_times(z1=100, z2=200),
            interval_summary=["3x 5m 200w"],
            carbs_used=80,
            carbs_ingested=60,
            average_weather_temp=18,
            decoupling=4.2,
            icu_max_wbal_depletion=1000,
            icu_ftp=250,
            icu_pm_ftp=245,
        )

        exported = prepare_activities.extract_fields(strength)

        self.assertEqual(
            set(exported),
            {
                "id",
                "type",
                "date",
                "name",
                "duration_hours",
                "training_load",
                "ctl",
                "atl",
                "form_absolute",
                "rpe",
                "tags",
                "notes",
            },
        )
        self.assertEqual(exported["type"], "WeightTraining")
        self.assertEqual(exported["training_load"], 25)
        self.assertEqual(exported["ctl"], 48.2)
        self.assertEqual(exported["atl"], 55.1)
        self.assertEqual(exported["form_absolute"], -6.9)
        self.assertEqual(exported["tags"], ["strength-maximum"])

    def test_weight_training_load_deltas_are_still_added(self):
        newest = prepare_activities.extract_fields(
            _activity(type="WeightTraining", icu_ctl=48, icu_atl=55)
        )
        previous = prepare_activities.extract_fields(
            _activity(type="WeightTraining", icu_ctl=45, icu_atl=50)
        )

        prepare_activities._add_training_load_deltas([newest, previous])

        self.assertEqual(newest["ctl_delta"], 3.0)
        self.assertEqual(newest["atl_delta"], 5.0)
        self.assertEqual(newest["form_absolute_delta"], -2.0)

    def test_weight_training_main_loop_does_not_fetch_analysis_data(self):
        strength = _activity(
            type="WeightTraining",
            icu_training_load=25,
            icu_average_watts=210,
            icu_ctl=48,
            icu_atl=55,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            with (
                patch.object(prepare_activities, "load_data", return_value=[strength]),
                patch.object(prepare_activities, "OUTPUT_DIR", Path(tmpdir)),
                patch.object(
                    prepare_activities.subprocess, "run", return_value=Mock(returncode=0)
                ),
                patch.object(prepare_activities, "get_activity_streams") as streams,
                patch.object(prepare_activities, "get_activity_power_curve") as power_curve,
                patch.object(prepare_activities, "get_activity_intervals") as intervals,
                patch.object(prepare_activities, "_compute_wbal_summary") as wbal,
                patch.object(prepare_activities, "_compute_dfa_a1_summary") as dfa_a1,
            ):
                prepare_activities.main()

        streams.assert_not_called()
        power_curve.assert_not_called()
        intervals.assert_not_called()
        wbal.assert_not_called()
        dfa_a1.assert_not_called()

    def test_run_with_hr_zones_without_power_is_kept_without_power_fields(self):
        run = _activity(
            type="Run",
            icu_zone_times=None,
            icu_hr_zone_times=[1800, 0, 0, 0, 0, 0, 0],
            average_heartrate=142,
        )

        self.assertEqual(len(prepare_activities.filter_activities([run])), 1)
        self.assertEqual(len(analyze_week.filter_activities([run])), 1)

        exported = prepare_activities.extract_fields(
            run,
            interval_hr_analysis={
                "hr_start_avg": 140,
                "hr_end_avg": 145,
                "hr_drift_pct": 3.6,
                "hr_power_decoupling": None,
            },
        )
        self.assertEqual(exported["type"], "Run")
        self.assertEqual(exported["avg_hr"], 142)
        self.assertEqual(exported["z1_z2_pct"], 100.0)
        self.assertNotIn("decoupling", exported)
        self.assertNotIn("decoupling_label", exported)
        self.assertNotIn("interval_hr_analysis", exported)
        self.assertNotIn("avg_power", exported)
        self.assertNotIn("norm_power", exported)
        self.assertNotIn("activity_ftp", exported)
        self.assertNotIn("polarization_index", exported)
        self.assertNotIn("power_curve", exported)
        self.assertNotIn("wbal_summary", exported)
        self.assertFalse(prepare_activities._needs_wbal(run, 25.0))

    def test_run_exports_distance_pace_and_load_source_fields(self):
        run = _activity(
            type="Run",
            tags=[],
            icu_training_load=62,
            distance=10004.0,
            icu_distance=9000.0,
            total_elevation_gain=121.6,
            pace=3.0,
            average_speed=2.5,
            gap=3.3,
            threshold_pace=4.0,
            pace_load=61.4,
            hr_load=48,
        )

        exported = prepare_activities.extract_fields(run)

        self.assertEqual(exported["distance_km"], 10.0)
        self.assertEqual(exported["elevation_gain_m"], 122)
        self.assertIsInstance(exported["elevation_gain_m"], int)
        self.assertEqual(exported["avg_pace_per_km"], "5:33")
        self.assertEqual(exported["gap_per_km"], "5:03")
        self.assertEqual(exported["threshold_pace_per_km"], "4:10")
        self.assertEqual(exported["gap_intensity_pct"], 82.5)
        self.assertEqual(exported["load_source"], "pace")

    def test_hr_only_run_exports_null_run_fields_and_hr_load_source(self):
        run = _activity(
            type="TrailRun",
            tags=[],
            icu_training_load=18,
            icu_hr_zone_times=[1800, 0, 0, 0, 0, 0, 0],
            average_heartrate=142,
            hr_load=18,
            pace_load=None,
            power_load=None,
        )

        exported = prepare_activities.extract_fields(run)

        for field in (
            "distance_km",
            "elevation_gain_m",
            "avg_pace_per_km",
            "gap_per_km",
            "threshold_pace_per_km",
            "gap_intensity_pct",
        ):
            self.assertIn(field, exported)
            self.assertIsNone(exported[field])
        self.assertEqual(exported["load_source"], "hr")

    def test_run_pace_falls_back_to_distance_and_moving_time(self):
        run = _activity(
            type="Run", tags=[], icu_training_load=30,
            icu_distance=5000, moving_time=1500, threshold_pace=4.0,
        )

        exported = prepare_activities.extract_fields(run)

        self.assertEqual(exported["distance_km"], 5.0)
        self.assertEqual(exported["avg_pace_per_km"], "5:00")
        self.assertIsNone(exported["gap_per_km"])
        # Without GAP the intensity falls back to plain pace: 3.333 / 4.0 m/s.
        self.assertEqual(exported["gap_intensity_pct"], 83.3)
        self.assertIsNone(exported["load_source"])

        from_average_speed = prepare_activities.extract_fields(
            _activity(type="Run", icu_training_load=30, average_speed=2.5)
        )
        self.assertEqual(from_average_speed["avg_pace_per_km"], "6:40")

    def test_run_gap_intensity_is_null_without_usable_threshold_pace(self):
        for threshold_pace in (0, None, -3.5, "4.0"):
            with self.subTest(threshold_pace=threshold_pace):
                exported = prepare_activities.extract_fields(
                    _activity(
                        type="Run", icu_training_load=30,
                        pace=3.0, gap=3.3, threshold_pace=threshold_pace,
                    )
                )

                self.assertEqual(exported["gap_per_km"], "5:03")
                self.assertIsNone(exported["threshold_pace_per_km"])
                self.assertIsNone(exported["gap_intensity_pct"])

        without_key = prepare_activities.extract_fields(
            _activity(type="Run", icu_training_load=30, pace=3.0)
        )
        self.assertIsNone(without_key["gap_intensity_pct"])

    def test_run_fields_tolerate_malformed_input(self):
        for speed in (None, 0, -2.5, "3.0", True, float("nan"), float("inf"), 5e-324, 1000 / 1801):
            with self.subTest(speed=speed):
                self.assertIsNone(prepare_activities._pace_per_km(speed))
        self.assertEqual(prepare_activities._pace_per_km(1000 / 1800), "30:00")
        self.assertEqual(prepare_activities._pace_per_km(1000 / 359.6), "6:00")

        exported = prepare_activities.extract_fields(
            _activity(
                type="VirtualRun",
                icu_training_load="high",
                distance="far",
                total_elevation_gain=[],
                pace={},
                gap="fast",
                threshold_pace=False,
                pace_load="x",
                hr_load=None,
            )
        )

        for field in (
            "distance_km",
            "elevation_gain_m",
            "avg_pace_per_km",
            "gap_per_km",
            "threshold_pace_per_km",
            "gap_intensity_pct",
            "load_source",
        ):
            self.assertIsNone(exported[field])

    def test_run_load_source_requires_a_match_within_tolerance(self):
        def load_source(**loads):
            return prepare_activities.extract_fields(
                _activity(type="Run", icu_training_load=50, **loads)
            )["load_source"]

        self.assertEqual(load_source(power_load=51, hr_load=40), "power")
        self.assertEqual(load_source(pace_load=51, hr_load=50), "hr")
        self.assertIsNone(load_source(pace_load=52, hr_load=47.5))
        self.assertIsNone(load_source())

    def test_ride_and_weight_training_do_not_export_run_fields(self):
        run_inputs = dict(
            icu_training_load=62,
            distance=10004.0,
            total_elevation_gain=121.6,
            pace=3.0,
            average_speed=3.0,
            gap=3.2,
            threshold_pace=4.0,
            pace_load=62,
            hr_load=62,
            power_load=62,
        )
        run_fields = set(
            prepare_activities._extract_run_fields(_activity(type="Run", **run_inputs))
        )
        self.assertEqual(
            run_fields,
            {
                "distance_km",
                "elevation_gain_m",
                "avg_pace_per_km",
                "gap_per_km",
                "threshold_pace_per_km",
                "gap_intensity_pct",
                "load_source",
            },
        )

        for activity_type in ("Ride", "VirtualRide", "WeightTraining"):
            with self.subTest(activity_type=activity_type):
                exported = prepare_activities.extract_fields(
                    _activity(type=activity_type, **run_inputs)
                )
                self.assertEqual(run_fields & set(exported), set())

    def test_short_base_ride_does_not_get_decoupling_label(self):
        short_base = _activity(
            moving_time=55 * 60,
            icu_training_load=45,
            icu_zone_times=_zone_times(z1=1200, z2=2000, z3=100, z4=0, z5=0),
            decoupling=0.91,
        )

        exported = prepare_activities.extract_fields(short_base)

        self.assertEqual(exported["duration_hours"], 0.92)
        self.assertEqual(exported["training_distribution"], "Base")
        self.assertEqual(exported["decoupling"], 0.91)
        self.assertIsNone(exported["decoupling_label"])

    def test_week_decoupling_ignores_short_base_ride(self):
        short_base = _activity(
            moving_time=55 * 60,
            icu_training_load=45,
            icu_zone_times=_zone_times(z1=1200, z2=2000, z3=100, z4=0, z5=0),
            decoupling=0.91,
        )

        metrics = analyze_week.compute_metrics([short_base])

        self.assertEqual(metrics["avg_decoupling"], 0.0)
        self.assertEqual(metrics["avg_decoupling_label"], "no durability data")
        self.assertEqual(metrics["high_decoupling_rides"], 0)

    def test_long_hiit_ride_is_excluded_from_week_decoupling(self):
        long_hiit = _activity(
            moving_time=144 * 60,
            icu_training_load=100,
            icu_zone_times=_zone_times(z1=2000, z2=1000, z3=1000, z4=1200, z5=3400),
            decoupling=10.76,
        )
        long_base = _activity(
            id="base",
            moving_time=180 * 60,
            icu_training_load=100,
            icu_zone_times=_zone_times(z1=3000, z2=7000, z3=500, z4=0, z5=0),
            decoupling=0.29,
        )

        exported = prepare_activities.extract_fields(long_hiit)
        metrics = analyze_week.compute_metrics([long_hiit, long_base])

        self.assertEqual(exported["training_distribution"], "HIIT")
        self.assertIsNone(exported["decoupling_label"])
        self.assertEqual(metrics["avg_decoupling"], 0.29)
        self.assertEqual(metrics["avg_decoupling_label"], "excellent durability")
        self.assertEqual(metrics["high_decoupling_rides"], 0)


class ActivityDateWindowTests(unittest.TestCase):
    def test_activity_outside_lookback_window_is_dropped(self):
        old = _activity(
            icu_average_watts=210,
            start_date_local=(date.today() - timedelta(days=60)).isoformat() + "T09:00:00",
        )

        self.assertEqual(prepare_activities.filter_activities([old]), [])

    def test_get_latest_activities_output_keeps_run_type_visible(self):
        module = _load_module("get_latest_activities_script", "scripts/get_latest_activities.py")

        monday = date.today() - timedelta(days=date.today().weekday())
        payload = {
            "activities": [
                {
                    "id": 42,
                    "date": "2026-09-04T09:00:00",
                    "name": "Easy run",
                    "type": "Run",
                    "duration_hours": 1.0,
                    "training_load": 3,
                    "avg_hr": 140,
                    "max_hr": 160,
                    "rpe": 5,
                    "tags": [],
                }
            ]
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            module.PROCESSED_DIR = Path(tmpdir)
            try:
                path = Path(tmpdir) / f"coach_input_{monday.isoformat()}.json"
                path.write_text(json.dumps(payload), encoding="utf-8")

                result = module.load_activities(10)
                self.assertEqual(result["activities"][0]["id"], 42)
                self.assertEqual(result["activities"][0]["type"], "Run")
                self.assertEqual(result["activities"][0]["name"], "Easy run")
            finally:
                module.PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"


if __name__ == "__main__":
    unittest.main()
