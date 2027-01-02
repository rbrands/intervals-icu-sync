import json
import re
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator


REPO_ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = REPO_ROOT / "prompts"
COACH_LOGIC_DIR = REPO_ROOT / "coach-logic"
PLACEHOLDER = "<<INSERT ATHLETE / DISCIPLINE BLOCK HERE>>"
MAX_INSTRUCTION_CHARS = 8000


class SystemPromptSizeTests(unittest.TestCase):
    def setUp(self):
        self.prompt = (PROMPTS_DIR / "system_prompt.md").read_text(encoding="utf-8")

    def test_prompt_with_any_discipline_fits_instruction_limit(self):
        self.assertEqual(self.prompt.count(PLACEHOLDER), 1)
        discipline_files = sorted(PROMPTS_DIR.glob("discipline_*.md"))
        self.assertTrue(discipline_files)
        for path in discipline_files:
            with self.subTest(discipline=path.name):
                block = path.read_text(encoding="utf-8").strip()
                assembled = self.prompt.replace(PLACEHOLDER, block)
                # Pasting from Windows editors can count a line break as two characters.
                size = len(assembled) + assembled.count("\n")
                self.assertLessEqual(size, MAX_INSTRUCTION_CHARS)

    def test_mandatory_knowledge_files_exist(self):
        section = self.prompt.split("## Mandatory Knowledge Files", 1)[1].split("\n## ", 1)[0]
        names = set(re.findall(r"`([\w-]+\.md)`", section))
        self.assertLessEqual({"tss-calculation.md", "output-contract.md"}, names)
        for name in names:
            with self.subTest(file=name):
                self.assertTrue((COACH_LOGIC_DIR / name).is_file())

    def test_output_contract_example_is_valid_and_consistent(self):
        contract = (COACH_LOGIC_DIR / "output-contract.md").read_text(encoding="utf-8")
        plan = json.loads(re.search(r"```json\n(.*?)```", contract, re.DOTALL).group(1))
        schema = json.loads(
            (REPO_ROOT / "contracts/week-plan/week-plan.schema.json").read_text(encoding="utf-8")
        )
        Draft202012Validator(schema).validate(plan)
        for workout in plan["workouts"]:
            steps = workout["steps"]
            tss = sum(
                step["duration_seconds"] / 3600 * (step["power_pct_ftp"] / 100) ** 2 * 100
                for step in steps
            )
            self.assertEqual(round(tss), workout["tss"])
            self.assertIn(f"TSS: {workout['tss']}", workout["description"])
            self.assertEqual(
                sum(step["duration_seconds"] for step in steps),
                workout["duration_minutes"] * 60,
            )


if __name__ == "__main__":
    unittest.main()
