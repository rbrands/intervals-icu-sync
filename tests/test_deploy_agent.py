import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

import yaml


_REPO_ROOT = Path(__file__).resolve().parents[1]
_MODULE_PATH = _REPO_ROOT / "foundry-agent" / "deploy_agent.py"


spec = importlib.util.spec_from_file_location("deploy_agent", _MODULE_PATH)
deploy_agent = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(deploy_agent)


class DeployAgentTests(unittest.TestCase):
    def setUp(self):
        from types import ModuleType

        class HttpResponseError(Exception):
            pass

        exceptions = ModuleType("azure.core.exceptions")
        exceptions.HttpResponseError = HttpResponseError
        self.enterContext(
            patch.dict("sys.modules", {"azure.core.exceptions": exceptions})
        )

    def test_build_skill_reuses_unchanged_version_with_stable_sdk(self):
        skill_files = {"SKILL.md": b"unchanged"}
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as skill_zip:
            skill_zip.writestr("SKILL.md", skill_files["SKILL.md"])

        skills = Mock()
        skills.get.return_value = SimpleNamespace(default_version="7")
        skills.download_version.return_value = iter([archive.getvalue()])
        project_client = SimpleNamespace(skills=skills)

        with patch.object(deploy_agent, "_read_skill_source_files", return_value=skill_files):
            result = deploy_agent._build_skill(project_client, "test-skill")

        self.assertEqual(result, ("test-skill", "7", False))
        skills.get.assert_called_once_with(name="test-skill")
        skills.download_version.assert_called_once_with(name="test-skill", version="7")
        skills.create_from_files.assert_not_called()
        skills.update.assert_not_called()

    def test_build_skill_creates_and_promotes_changed_version_with_stable_sdk(self):
        skill_files = {"SKILL.md": b"updated"}
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as skill_zip:
            skill_zip.writestr("SKILL.md", b"previous")
        skills = Mock()
        skills.get.return_value = SimpleNamespace(default_version="7")
        skills.download_version.return_value = iter([archive.getvalue()])
        skills.create_from_files.return_value = SimpleNamespace(version="8")
        project_client = SimpleNamespace(skills=skills)

        with (
            patch.object(deploy_agent, "_read_skill_source_files", return_value=skill_files),
            patch.object(deploy_agent, "_zip_skill", return_value=b"skill archive"),
        ):
            result = deploy_agent._build_skill(project_client, "test-skill")

        self.assertEqual(result, ("test-skill", "8", True))
        skills.download_version.assert_called_once_with(name="test-skill", version="7")
        upload = skills.create_from_files.call_args.kwargs
        self.assertEqual(upload["name"], "test-skill")
        self.assertTrue(upload["content"]["default"])
        filename, stream, content_type = upload["content"]["files"][0]
        self.assertEqual((filename, content_type), ("test-skill.zip", "application/zip"))
        self.assertEqual(stream.getvalue(), b"skill archive")
        skills.update.assert_called_once_with(name="test-skill", default_version="8")

    def test_pull_requests_deploy_only_staging(self):
        workflow = yaml.load(
            (_REPO_ROOT / ".github" / "workflows" / "deploy-agent.yml").read_text(
                encoding="utf-8"
            ),
            Loader=yaml.BaseLoader,
        )
        self.assertEqual(workflow["on"]["pull_request"]["branches"], ["main"])
        self.assertEqual(
            workflow["on"]["pull_request"]["paths"], workflow["on"]["push"]["paths"]
        )
        job = workflow["jobs"]["deploy-agent"]
        self.assertEqual(
            job["if"],
            "github.event_name != 'pull_request' || "
            "github.event.pull_request.head.repo.full_name == github.repository",
        )
        steps = {step["name"]: step for step in job["steps"]}
        self.assertEqual(
            steps["Deploy production agent"]["if"],
            "github.event_name != 'pull_request'",
        )
        self.assertNotIn("if", steps["Deploy staging agent"])
        self.assertIn(
            "--config foundry-agent/agent-staging.yaml",
            steps["Deploy staging agent"]["run"],
        )

    def test_staging_config_inherits_agent_and_uses_isolated_resources(self):
        production = deploy_agent._load_agent_definition()
        staging_source = yaml.safe_load(
            (_REPO_ROOT / "foundry-agent" / "agent-staging.yaml").read_text(
                encoding="utf-8"
            )
        )
        staging = deploy_agent._load_agent_definition(
            _REPO_ROOT / "foundry-agent" / "agent-staging.yaml"
        )

        self.assertEqual(production["definition"]["model"], "gpt-6-luna")
        self.assertEqual(staging["name"], "training-architect-agent-staging")
        self.assertEqual(staging["definition"]["model"], "gpt-6-luna")
        self.assertEqual(staging["definition"]["tools"], production["definition"]["tools"])
        self.assertNotIn("instructions", staging_source["definition"])
        self.assertEqual(
            staging["definition"]["instructions"],
            production["definition"]["instructions"],
        )
        self.assertIn("strength-maximum", staging["definition"]["instructions"])
        self.assertIn("strength-maximum", production["definition"]["instructions"])
        self.assertEqual(
            staging["definition"]["structured_inputs"],
            production["definition"]["structured_inputs"],
        )
        self.assertEqual(staging["deployment"]["vector_store_name"], "coach-logic-staging")
        self.assertEqual(
            staging["deployment"]["skill_name"], "training-plan-generation-staging"
        )
        self.assertEqual(
            staging["deployment"]["toolbox_name"], "training-plan-toolbox-staging"
        )

    def test_output_rules_are_embedded_once(self):
        instructions = deploy_agent._load_agent_definition()["definition"]["instructions"]
        rendered = deploy_agent._embed_output_rules(
            deploy_agent._embed_discipline_profiles(instructions)
        )

        self.assertNotIn("<<INSERT", rendered)
        self.assertIn("# TSS Calculation", rendered)
        self.assertEqual(rendered.count("# Output Contract"), 1)
        self.assertEqual(rendered.count('"workouts": ['), 1)
        for name in deploy_agent._OUTPUT_RULE_FILES:
            with self.subTest(file=name):
                text = (deploy_agent._COACH_LOGIC_DIR / name).read_text(encoding="utf-8")
                # The agent resolves {{...}} placeholders at runtime.
                self.assertNotIn("{{", text)
                self.assertNotIn(name, deploy_agent._KNOWLEDGE_FILES)

    def test_missing_output_rules_placeholder_fails(self):
        with patch("builtins.print"), self.assertRaises(SystemExit):
            deploy_agent._embed_output_rules("no placeholder")

    def test_embed_discipline_profiles_replaces_placeholder(self):
        rendered = deploy_agent._embed_discipline_profiles(
            f"before\n{deploy_agent._PROFILES_PLACEHOLDER}\nafter"
        )

        self.assertNotIn(deploy_agent._PROFILES_PLACEHOLDER, rendered)
        self.assertIn("before", rendered)
        self.assertIn("after", rendered)

        self.assertIn("fitness", deploy_agent._DISCIPLINES)
        self.assertIn("cross", deploy_agent._DISCIPLINES)
        self.assertIn("zwift", deploy_agent._DISCIPLINES)
        self.assertIn("gravel", deploy_agent._DISCIPLINES)
        for discipline in deploy_agent._DISCIPLINES:
            self.assertIn(f"### {discipline}", rendered)
        self.assertIn("Discipline: Fitness / Health (no race goal)", rendered)
        self.assertIn("Discipline: Cyclocross", rendered)
        self.assertIn("Discipline: Zwift Racing", rendered)
        self.assertIn("Discipline: Gravel Race", rendered)


if __name__ == "__main__":
    unittest.main()
