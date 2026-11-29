import unittest
from pathlib import Path

from src.intervals_icu.prompt_templates import render_coach_prompt


REPO_ROOT = Path(__file__).resolve().parents[1]


class LibraryWorkoutPromptContractTests(unittest.TestCase):
    def test_analysis_prompts_require_athlete_facing_readability(self):
        for name in ("weekly_analysis", "single_workout_analysis"):
            prompt = " ".join(render_coach_prompt(name, "de").split())
            with self.subTest(prompt=name):
                for requirement in (
                    "system prompt's output and language guidance",
                    "findings and their consequences",
                    "never echo instructions",
                    "data caveats only when they change the assessment",
                    "at most four sentences",
                ):
                    self.assertIn(requirement, prompt)
                self.assertTrue(prompt.endswith("Please respond in de."))

    def test_system_prompts_keep_technical_fields_out_of_athlete_prose(self):
        for path in ("prompts/system_prompt.md", "foundry-agent/agent.yaml"):
            prompt = " ".join((REPO_ROOT / path).read_text(encoding="utf-8").split())
            with self.subTest(path=path):
                self.assertIn(
                    "In athlete-facing prose, never quote JSON keys, field names, "
                    "or enum values, or use code formatting; describe states in "
                    "plain language in the response language.",
                    prompt,
                )
                self.assertIn("BEGIN_UPLOAD_JSON", prompt)
        agent = (REPO_ROOT / "foundry-agent/agent.yaml").read_text(encoding="utf-8")
        self.assertIn("In upload JSON, field names and tag values stay in English", agent)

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
        self.assertIn("Internal guidance", running)
        self.assertIn("Keep the entire Running section to at most four sentences", running)
        self.assertIn("`week_summary.run_sessions == 0`", running)
        self.assertIn("Do not infer a missing status or trend", running)
        self.assertIn("each run", running)
        self.assertIn("premature", running)
        self.assertIn("when it changes the assessment", running)
        self.assertIn("run settings", running)

    def test_single_workout_running_guidance_skips_rides(self):
        prompt = render_coach_prompt("single_workout_analysis", "en")
        for requirement in (
            "Only if the session is a run", "skip this point for rides",
            "run_status_before", "is_hard_session", "hard_session_reason",
            "week_summary.running",
        ):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, prompt)

    def test_documented_running_guidance_matches_weekly_template(self):
        template = (REPO_ROOT / "prompts/library/02_weekly_analysis.md").read_text(
            encoding="utf-8"
        )
        running = template.split("**Running**", 1)[1].split("**Fueling**", 1)[0].strip()
        library = (REPO_ROOT / "docs/prompt_library.md").read_text(encoding="utf-8")
        self.assertEqual(library.count(running), 2)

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