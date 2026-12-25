import json
import unittest
from pathlib import Path
from unittest.mock import patch

from webservice import mcp_server


class LatestActivitiesMcpTests(unittest.TestCase):
    def test_compact_response_includes_activity_id(self):
        swim = {
            "id": "i192144191",
            "type": "Swim",
            "date": "2026-10-01",
            "name": "Pool swim",
            "duration_hours": 0.75,
            "training_load": None,
            "avg_hr": 130,
            "max_hr": 150,
            "rpe": None,
            "tags": [],
        }

        def fake_run_script(script, *, extra_env):
            if script == "prepare_activities_for_coach.py":
                processed_dir = Path(extra_env["INTERVALS_PROCESSED_DIR"])
                monday = mcp_server._current_monday().isoformat()
                (processed_dir / f"coach_input_{monday}.json").write_text(
                    json.dumps({"activities": [swim]}),
                    encoding="utf-8",
                )
            return True, "ok", 0

        with (
            patch.object(mcp_server, "_check_credentials", return_value=None),
            patch.object(mcp_server, "_run_script", side_effect=fake_run_script),
        ):
            response = json.loads(mcp_server.get_latest_activities())

        self.assertEqual(response["activities"][0]["id"], "i192144191")
        self.assertEqual(response["activities"][0]["type"], "Swim")


if __name__ == "__main__":
    unittest.main()
