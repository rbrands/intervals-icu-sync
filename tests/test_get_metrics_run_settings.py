"""Tests for the Run sport settings export in get_metrics.py."""

import importlib.util
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_get_metrics_module():
    module_path = REPO_ROOT / "scripts" / "get_metrics.py"
    spec = importlib.util.spec_from_file_location("get_metrics_run_settings_script", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


module = _load_get_metrics_module()

RIDE_SETTINGS = {
    "types": ["Ride", "VirtualRide", "GravelRide"],
    "ftp": 250,
    "w_prime": 20000,
    "power_zones": [55, 75, 90, 105, 120, 150, 999],
    "lthr": 160,
    "max_hr": 180,
    "hr_zones": [130, 145, 152, 160, 166, 172, 180],
    "threshold_pace": None,
}
RUN_SETTINGS = {
    "types": ["Run", "VirtualRun", "TrailRun"],
    "ftp": None,
    "lthr": 168,
    "max_hr": 188,
    "hr_zones": [140, 150, 158, 167, 172, 177, 188],
    "threshold_pace": 4.0,
}


def _athlete_response(sport_settings: object) -> Mock:
    response = Mock()
    response.json.return_value = {
        "icu_weight": 70,
        "sex": "M",
        "icu_date_of_birth": "1990-01-01",
        "sportSettings": sport_settings,
    }
    return response


def _fetch_athlete_info(sport_settings: object) -> dict:
    with patch.object(
        module.requests, "get", return_value=_athlete_response(sport_settings)
    ) as get:
        result, _ = module.fetch_athlete_info()
    get.assert_called_once()
    return result


class RunSettingsTests(unittest.TestCase):
    def test_ride_and_run_settings_fill_run_block_and_keep_ride_fields(self):
        result = _fetch_athlete_info([RIDE_SETTINGS, RUN_SETTINGS])

        self.assertEqual(
            result["run"],
            {
                "lthr": 168,
                "max_hr": 188,
                "hr_zones_bpm": [140, 150, 158, 167, 172, 177, 188],
                "threshold_pace_per_km": "4:10",
            },
        )
        self.assertEqual(result["ftp"], 250)
        self.assertEqual(result["w_prime"], 20000)
        self.assertEqual(result["power_zones_pct"], [55.0, 75.0, 90.0, 105.0, 120.0, 150.0, 999.0])
        self.assertEqual(result["weight"], 70.0)
        self.assertNotIn("lthr", result)
        self.assertNotIn("max_hr", result)

        ride_only = _fetch_athlete_info([RIDE_SETTINGS])
        self.assertEqual(
            {key: value for key, value in result.items() if key != "run"},
            {key: value for key, value in ride_only.items() if key != "run"},
        )

    def test_run_settings_without_threshold_pace_keep_heart_rate_fields(self):
        unset = {**RUN_SETTINGS, "threshold_pace": None}
        absent = {key: value for key, value in RUN_SETTINGS.items() if key != "threshold_pace"}
        for run_settings in (unset, absent):
            with self.subTest(run_settings=run_settings):
                run = _fetch_athlete_info([RIDE_SETTINGS, run_settings])["run"]

                self.assertIsNone(run["threshold_pace_per_km"])
                self.assertEqual(run["lthr"], 168)
                self.assertEqual(run["max_hr"], 188)
                self.assertEqual(run["hr_zones_bpm"], [140, 150, 158, 167, 172, 177, 188])

    def test_athlete_without_run_entry_has_null_run_block(self):
        for sport_settings in ([RIDE_SETTINGS], [], None):
            with self.subTest(sport_settings=sport_settings):
                result = _fetch_athlete_info(sport_settings)

                self.assertIn("run", result)
                self.assertIsNone(result["run"])

    def test_threshold_pace_is_exported_as_minutes_and_seconds_per_km(self):
        run = _fetch_athlete_info([{**RUN_SETTINGS, "threshold_pace": 4.0}])["run"]

        self.assertEqual(run["threshold_pace_per_km"], "4:10")

    def test_malformed_run_settings_yield_nulls_without_raising(self):
        malformed = {
            "types": ["Run"],
            "lthr": "n/a",
            "max_hr": -5,
            "hr_zones": "140,150",
            "threshold_pace": 0,
        }

        result = _fetch_athlete_info(["Run", {"types": "Run"}, RIDE_SETTINGS, malformed])

        self.assertEqual(
            result["run"],
            {"lthr": None, "max_hr": None, "hr_zones_bpm": None, "threshold_pace_per_km": None},
        )
        self.assertEqual(result["ftp"], 250)
        self.assertEqual(
            _fetch_athlete_info([{"types": ["Run"]}])["run"],
            {"lthr": None, "max_hr": None, "hr_zones_bpm": None, "threshold_pace_per_km": None},
        )
        self.assertIsNone(_fetch_athlete_info([{"types": ["Run"], "hr_zones": []}])["run"]["hr_zones_bpm"])

    def test_main_exports_run_block_next_to_unchanged_cycling_heart_rate(self):
        with (
            TemporaryDirectory() as output_dir,
            patch.object(module, "OUTPUT_DIR", Path(output_dir)),
            patch.object(module, "API_KEY", "test-key"),
            patch.object(module, "ATHLETE_ID", "test-athlete"),
            patch.object(module, "fetch_metrics_from_activities", return_value={
                "rolling_ftp": 245, "lthr": 160, "max_hr": 180,
            }),
            patch.object(
                module.requests, "get",
                return_value=_athlete_response([RIDE_SETTINGS, RUN_SETTINGS]),
            ),
            patch.object(module, "fetch_wellness", return_value={}),
            patch.object(module, "fetch_power_profile", return_value={}),
            patch("builtins.print"),
        ):
            module.main()
            payload = json.loads(next(Path(output_dir).glob("metrics_*.json")).read_text())

        self.assertEqual((payload["ftp"], payload["lthr"], payload["max_hr"]), (250, 160, 180))
        self.assertEqual(payload["run"]["lthr"], 168)
        self.assertEqual(payload["run"]["threshold_pace_per_km"], "4:10")
        keys = list(payload)
        self.assertEqual(keys[keys.index("run") - 1], "power_zones_pct")
        self.assertEqual(keys[keys.index("run") + 1], "weight")


if __name__ == "__main__":
    unittest.main()
