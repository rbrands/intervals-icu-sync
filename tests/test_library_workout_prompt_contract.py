import unittest
from pathlib import Path

from src.intervals_icu.prompt_templates import render_coach_prompt


REPO_ROOT = Path(__file__).resolve().parents[1]


class LibraryWorkoutPromptContractTests(unittest.TestCase):
    def test_weekly_analysis_prompt_uses_ride_history_and_explicit_running_section(self):
        prompt = render_coach_prompt("weekly_analysis", "en")
        load_balance = prompt.split("**Load Balance**", 1)[1].split("**Training Quality**", 1)[0]
        running = prompt.split("**Running**", 1)[1].split("**Fueling**", 1)[0]
        self.assertIn("ride_load", load_balance)
        self.assertIn("run_load", load_balance)
        self.assertIn("subtraction", load_balance)
        for field in (
            "week_summary.running", "week_summary.run_sessions", "run_status_before",
            "is_hard_session", "hard_session_reason", "runs_per_7d_last_6",
            "run_minutes_per_7d_last_6", "load_source",
        ):
            with self.subTest(field=field):
                self.assertIn(field, running)
        self.assertIn("run settings", running)

    def test_plan_prompt_templates_require_single_batched_lookup_and_fallback(self):
        for prompt_name in (
            "training_plan_generation_manual",
            "training_plan_generation_automatic",
        ):
            with self.subTest(prompt_name=prompt_name):
                prompt = render_coach_prompt(prompt_name, "en")
                self.assertIn("exactly once", prompt)
                self.assertIn("list_library_workouts", prompt)
                self.assertIn("no matching workout", prompt)
                self.assertIn("library_workout_id", prompt)

    def test_system_prompts_leave_library_orchestration_to_plan_prompts(self):
        system_prompts = [
            (REPO_ROOT / "foundry-agent" / "agent.yaml").read_text(encoding="utf-8"),
            (REPO_ROOT / "prompts" / "system_prompt.md").read_text(encoding="utf-8"),
        ]
        for prompt in system_prompts:
            with self.subTest():
                self.assertNotIn("exactly once per generated plan", prompt)
                self.assertNotIn("Library Workout Lookup (CRITICAL)", prompt)

    def test_documented_plan_prompts_include_library_lookup_and_fallback(self):
        prompt_library = (REPO_ROOT / "docs" / "prompt_library.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(prompt_library.count("`list_library_workouts`"), 8)
        self.assertEqual(prompt_library.count("`library_workout_id`"), 8)
        self.assertEqual(prompt_library.count("include_untagged=false"), 4)
        self.assertEqual(prompt_library.count("Final self-check before returning output"), 2)
        self.assertEqual(prompt_library.count("Abschließender Selbstcheck vor der Ausgabe"), 2)
        self.assertEqual(prompt_library.count("TSS Calculation rules"), 2)
        self.assertEqual(prompt_library.count("Regeln zur TSS-Berechnung"), 2)


if __name__ == "__main__":
    unittest.main()