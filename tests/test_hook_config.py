import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


GENERATOR = Path(__file__).resolve().parents[1] / "scripts" / "hook_config.py"


class HookRegistrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name) / "Shua's project $(unused)"
        self.workspace.mkdir()
        self.skill = Path(temporary.name) / "skill with spaces"
        self.skill.mkdir()
        self.generator = self.skill / GENERATOR.name
        shutil.copyfile(GENERATOR, self.generator)
        self.checker = self.skill / "bubble_preflight.py"
        self.checker.write_text("import json, sys\nprint(json.dumps([sys.argv[1:], json.load(sys.stdin)]))\n")

    def generate(self, client, *extra, check=True):
        return subprocess.run(
            [sys.executable, str(self.generator), client, *extra],
            cwd=self.workspace, capture_output=True, text=True, check=check,
        )

    def test_matchers_and_launched_arguments_across_clients(self):
        for client in ("claude", "codex"):
            with self.subTest(client=client):
                generated = self.generate(client, "--server", "dev.team-bubble")
                group, = json.loads(generated.stdout)["hooks"]["PreToolUse"]
                handler, = group["hooks"]
                self.assertEqual(handler.get("onFailure"), "block" if client == "claude" else None)
                matcher = re.compile(group["matcher"])
                for name in ("mcp__bubble__apply_changes", "mcp__codex_apps__bubble_create_thing",
                             "mcp__dev.team-bubble__future_tool"):
                    self.assertRegex(name, matcher)
                for name in ("mcp__codex_apps__github_create_issue", "x_mcp__bubble__apply_changes",
                             "mcp__devXteam-bubble__future_tool", "mcp__bubble_backup__create_thing",
                             "mcp__bubble__", "Bash"):
                    self.assertNotRegex(name, matcher)
                result = subprocess.run(
                    ["/bin/sh", "-c", handler["command"]], cwd=self.skill, input='{"a":1}',
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(json.loads(result.stdout),
                                 [["hook", "--project", str(self.workspace.resolve()),
                                   "--server", "dev.team-bubble"], {"a": 1}])
                self.assertEqual(list(self.workspace.iterdir()), [])

    def test_missing_checker_or_failed_runtime_blocks(self):
        output = self.generate("codex", "--project", str(self.workspace)).stdout
        handler = json.loads(output)["hooks"]["PreToolUse"][0]["hooks"][0]
        self.checker.write_text("raise RuntimeError('unavailable')\n")
        for remove in (False, True):
            if remove:
                self.checker.unlink()
            result = subprocess.run(["/bin/sh", "-c", handler["command"]], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertTrue(result.stderr)

    def test_missing_interpreter_blocks(self):
        old_python = self.skill / "old python"
        old_python.symlink_to(sys.executable)
        result = subprocess.run(
            [str(old_python), str(self.generator), "codex"], cwd=self.workspace,
            capture_output=True, text=True, check=True,
        )
        command = json.loads(result.stdout)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        old_python.unlink()
        launched = subprocess.run(["/bin/sh", "-c", command], capture_output=True)
        self.assertEqual(launched.returncode, 2)
        self.assertTrue(launched.stderr)

    def test_invalid_server_alias_or_workspace_emits_no_config(self):
        for args in (("--server", "bubble|other"), ("--server", "mcp__bubble__read"),
                     ("--server", "codex_apps"), ("--project", "missing")):
            result = self.generate("claude", *args, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def test_checked_in_configs_run_the_real_checker_from_subdirectories(self):
        root = GENERATOR.parents[1]
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(root)}
        for client, filename in (("codex", ".codex/hooks.json"), ("claude", ".claude/settings.json")):
            group, = json.loads((root / filename).read_text())["hooks"]["PreToolUse"]
            generated, = json.loads(self.generate(client).stdout)["hooks"]["PreToolUse"]
            self.assertEqual(group["matcher"], generated["matcher"])
            command = group["hooks"][0]["command"]
            for cwd in (root, root / "references"):
                with self.subTest(client=client, cwd=cwd):
                    def run_event(tool, arguments):
                        event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": arguments}
                        return subprocess.run(["/bin/sh", "-c", command], input=json.dumps(event),
                                              cwd=cwd, env=env, capture_output=True, text=True)

                    read = run_event("mcp__bubble__get_pages", {"appname": "example"})
                    self.assertEqual((read.returncode, read.stdout, read.stderr), (0, "", ""))
                    probe = run_event("mcp__codex_apps__bubble_check_app_name",
                                      {"name": "bubble-preflight-hook-check"})
                    self.assertEqual(probe.returncode, 2)
                    self.assertIn("Probe intercepted", probe.stderr)

    def test_checked_in_configs_block_when_the_project_cannot_be_resolved(self):
        root = GENERATOR.parents[1]
        env = os.environ.copy()
        env.pop("CLAUDE_PROJECT_DIR", None)
        for filename in (".codex/hooks.json", ".claude/settings.json"):
            group, = json.loads((root / filename).read_text())["hooks"]["PreToolUse"]
            command = group["hooks"][0]["command"]
            result = subprocess.run(["/bin/sh", "-c", command], cwd=self.workspace,
                                    env=env, capture_output=True, input=b"{}")
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
