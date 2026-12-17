"""hooks/guard-merge-push.sh: merging a PR or pushing to main/master asks; the rest passes."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "hooks" / "guard-merge-push.sh"
HOOKS_JSON = ROOT / "hooks" / "hooks.json"


def run_hook(command, cwd, env=None):
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)})
    result = subprocess.run(
        ["bash", str(HOOK)], input=payload, capture_output=True, text=True,
        env={**os.environ, **(env or {})}, check=True,
    )
    out = result.stdout.strip()
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"


@unittest.skipUnless(shutil.which("jq") and shutil.which("git"), "needs jq and git")
class GuardMergePushTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.on_main = base / "on-main"
        cls.on_feature = base / "on-feature"
        for repo, branch in ((cls.on_main, "main"), (cls.on_feature, "feature/x")):
            subprocess.run(["git", "init", "-q", "-b", branch, str(repo)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_asks(self):
        cases = [
            "gh pr merge 12 --squash",
            "cd x && gh pr merge --auto 3",
            "gh api -X PUT repos/a/b/pulls/5/merge",
            "git push origin main",
            "git push origin HEAD:main",
            "git push origin refs/heads/master",
            "git push --all origin",
            f"git -C {self.on_main} push origin",
        ]
        for command in cases:
            with self.subTest(command=command):
                self.assertEqual(run_hook(command, self.on_feature), "ask")

    def test_bare_push_on_main_asks(self):
        self.assertEqual(run_hook("git push", self.on_main), "ask")
        self.assertEqual(run_hook("git push -u origin", self.on_main), "ask")

    def test_allows(self):
        cases = [
            "git push -u origin feature/x",
            "git push origin feature/main-menu",
            "git push origin main:feature-x",
            "git push",
            "git log --oneline | grep push",
            "git merge --ff-only feature/x",
            'echo "git push origin main" > notes.txt',
            "ls -la",
        ]
        for command in cases:
            with self.subTest(command=command):
                self.assertEqual(run_hook(command, self.on_feature), "allow")

    def test_opt_out(self):
        self.assertEqual(
            run_hook("gh pr merge 1", self.on_feature, env={"SNOW_GUARD_MERGE_PUSH": "0"}), "allow"
        )

    def test_unparseable_input_asks(self):
        result = subprocess.run(["bash", str(HOOK)], input="not json", capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")


class HooksJsonTest(unittest.TestCase):
    def test_registers_guard_for_bash(self):
        data = json.loads(HOOKS_JSON.read_text())
        entries = data["hooks"]["PreToolUse"]
        commands = [h["command"] for e in entries if e["matcher"] == "Bash" for h in e["hooks"]]
        self.assertIn('bash "${CLAUDE_PLUGIN_ROOT}/hooks/guard-merge-push.sh"', commands)
        self.assertTrue(os.access(HOOK, os.X_OK))


if __name__ == "__main__":
    unittest.main()
