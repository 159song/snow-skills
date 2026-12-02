#!/usr/bin/env python3
"""Contract tests for how ``orchestra-auto`` is wired into the snow-skills plugin.

Upstream published the bundle on its own, next to flat per-user skill directories. Here it ships
inside a plugin whose chain skills live under ``skills/engineering`` and ``skills/productivity``,
and it must use those and no others. These tests pin the wiring:

* the bundle locates its scripts and its chain skills from its own directory;
* every skill a route names exists in the plugin;
* the entry behaviour without Orca, and with an old Orca, is written down;
* worker agents come from two environment variables;
* both host manifests register the bundle under the same plugin version.

They read files only. Nothing here needs Orca, a network or a login.
"""

import importlib.util
import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS = REPO_ROOT / "skills"
BUNDLE = SKILLS / "orchestra-auto"
ENTRY = BUNDLE / "SKILL.md"
REFERENCES = BUNDLE / "references"
CHAIN_GROUPS = ("engineering", "productivity")
MIN_ORCA = "1.4.277"


def bundle_text():
    files = [ENTRY, *sorted(REFERENCES.glob("*.md"))]
    return "\n".join(path.read_text(encoding="utf-8") for path in files)


def chain_skill(name):
    """The plugin's own copy of a chain skill, or None."""
    for group in CHAIN_GROUPS:
        path = SKILLS / group / name / "SKILL.md"
        if path.is_file():
            return path
    return None


class PathResolutionTests(unittest.TestCase):
    def test_scripts_are_located_from_the_bundle_directory(self):
        entry = ENTRY.read_text(encoding="utf-8")
        self.assertIn('SKILLS_ROOT="<本 SKILL.md 所在目录的上一级>"', entry)
        self.assertIn('SCRIPTS="$SKILLS_ROOT/orchestra-auto/scripts"', entry)
        self.assertNotIn("当前安装路径", bundle_text())

    def test_every_script_a_reference_names_exists(self):
        named = set(re.findall(r"\$SKILLS_ROOT/orchestra-auto/scripts/([a-z-]+\.py)", bundle_text()))
        self.assertGreaterEqual(len(named), 7, named)
        for script in sorted(named):
            self.assertTrue((BUNDLE / "scripts" / script).is_file(), script)

    def test_chain_skills_come_from_the_plugin_and_not_from_user_directories(self):
        text = bundle_text()
        self.assertIn("$SKILLS_ROOT/engineering/<名称>/SKILL.md", text)
        self.assertIn("$SKILLS_ROOT/productivity/<名称>/SKILL.md", text)
        rule = (REFERENCES / "preflight-and-spec.md").read_text(encoding="utf-8")
        self.assertIn("不使用 `~/.claude/skills`、`~/.agents/skills`", rule)

    def test_every_skill_a_route_names_ships_in_the_plugin(self):
        entry = ENTRY.read_text(encoding="utf-8")
        routes = dict(re.findall(r"^\| \*\*(R\d+)\*\* \| `([a-z-]+)` \|", entry, re.M))
        self.assertEqual(len(routes), 17, routes)
        skills = {name for route, name in routes.items() if route != "R0"}
        # R3 and R4 are two modes of one skill; the rest are named after the skill they run.
        skills = {"wayfinder" if name.startswith("wayfinder-") else name for name in skills}
        skills |= {"grilling", "domain-modeling", "tdd", "code-review", "pr", "setup-snow-skills"}
        for name in sorted(skills):
            self.assertIsNotNone(chain_skill(name), f"{name} is named by a route but not in the plugin")

    def test_the_bootstrap_probe_looks_for_triage_only_in_the_plugin(self):
        spec = importlib.util.spec_from_file_location("init_check", BUNDLE / "scripts" / "init-check.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        candidates = [Path(path) for path in module._default_triage_candidates()]
        self.assertEqual(candidates, [SKILLS / "engineering" / "triage" / "SKILL.md"])
        self.assertEqual(module.triage_skill_path(), SKILLS / "engineering" / "triage" / "SKILL.md")

    def test_eval_fixtures_use_the_plugin_layout(self):
        evals = (BUNDLE / "evals" / "evals.json").read_text(encoding="utf-8")
        self.assertIn("<skills-root>/engineering/implement/SKILL.md", evals)
        self.assertNotIn("<skills-root>/implement/SKILL.md", evals)


class EntryBehaviourTests(unittest.TestCase):
    def setUp(self):
        self.entry = ENTRY.read_text(encoding="utf-8")

    def test_the_entry_check_comes_before_the_routing_gate(self):
        self.assertLess(self.entry.index("## 入口检查"), self.entry.index("## 四阶段主闭环"))

    def test_without_orca_the_skill_says_one_line_and_steps_aside(self):
        section = self.entry.split("## 入口检查", 1)[1].split("## 四阶段主闭环", 1)[0]
        self.assertIn("「未检测到 Orca，本次不走编排」", section)
        self.assertIn("退出本 skill", section)
        self.assertIn("ORCA_CLI_COMMAND", section)

    def test_an_old_orca_is_warned_about_and_does_not_stop_the_run(self):
        section = self.entry.split("## 入口检查", 1)[1].split("## 四阶段主闭环", 1)[0]
        self.assertIn(MIN_ORCA, section)
        self.assertIn("继续", section)

    def test_worker_agents_come_from_two_environment_variables(self):
        rule = (REFERENCES / "preflight-and-spec.md").read_text(encoding="utf-8")
        for text in (self.entry, rule):
            self.assertIn("ORCHESTRA_AGENT_PLAN", text)
            self.assertIn("ORCHESTRA_AGENT_IMPL", text)
        # Review is a step of the implementing worker, so there is no third variable.
        self.assertNotIn("ORCHESTRA_AGENT_REVIEW", bundle_text())
        self.assertIn("问用户一次", rule)

    def test_an_agent_named_in_the_request_beats_the_environment(self):
        """People switch agents per task; a shell default must not pin every run to one agent."""
        rule = (REFERENCES / "preflight-and-spec.md").read_text(encoding="utf-8")
        choice = next(line for line in rule.splitlines() if line.startswith("- **`agent-choice`**"))
        named, variable, asked = (choice.index("(1) 用户在本次请求里点名的 agent"),
                                  choice.index("(2) 对应的环境变量"), choice.index("(3) 两者都没有时"))
        self.assertLess(named, variable)
        self.assertLess(variable, asked)
        self.assertIn("压过环境变量", choice)
        self.assertIn("用户在本次请求里点名的 agent 优先", self.entry)
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("用 codex 跑", readme.split("## 首次使用", 1)[1].split("\n## ", 1)[0])

    def test_the_chosen_agent_is_handed_to_the_preflight_check(self):
        """Otherwise a host with no Orca default agent needs a waiver on every dispatch."""
        rule = (REFERENCES / "preflight-and-spec.md").read_text(encoding="utf-8")
        self.assertEqual(self.entry.count('--agent "$AGENT"'), 2, "both example commands pass it")
        self.assertIn("preflight.py check --agent <id>", rule)
        self.assertIn("`defaultTuiAgent` 可以为空", rule)
        script = (BUNDLE / "scripts" / "preflight.py").read_text(encoding="utf-8")
        self.assertIn('"--agent"', script)

    def test_an_unregistered_repository_is_a_documented_stop_not_a_failed_dispatch(self):
        dispatch = (REFERENCES / "dispatch-and-comms.md").read_text(encoding="utf-8")
        self.assertIn("repo_not_found", dispatch)
        self.assertIn("repo add --path", dispatch)

    def test_the_readme_documents_first_use(self):
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("## 首次使用", 1)[1].split("\n## ", 1)[0]
        for phrase in (MIN_ORCA, "setup-snow-skills", "ORCHESTRA_AGENT_PLAN", "ORCHESTRA_AGENT_IMPL",
                       "未检测到 Orca，本次不走编排"):
            self.assertIn(phrase, section)


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.claude = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.codex = json.loads((REPO_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))

    def test_both_hosts_carry_the_same_version(self):
        self.assertEqual(self.claude["version"], self.codex["version"])
        self.assertRegex(self.claude["version"], r"^\d+\.\d+\.\d+$")

    def test_the_claude_manifest_lists_exactly_the_skills_on_disk(self):
        """Codex discovers skills by directory; Claude Code needs each one listed."""
        on_disk = {"./" + path.parent.relative_to(REPO_ROOT).as_posix() for path in SKILLS.rglob("SKILL.md")}
        self.assertEqual(set(self.claude["skills"]), on_disk)
        self.assertEqual(len(self.claude["skills"]), len(set(self.claude["skills"])))
        self.assertIn("./skills/orchestra-auto", self.claude["skills"])

    def test_every_skill_is_named_after_its_directory(self):
        for path in sorted(SKILLS.rglob("SKILL.md")):
            head = path.read_text(encoding="utf-8").split("---", 2)[1]
            name = re.search(r"^name:\s*(.+)$", head, re.M).group(1).strip().strip("\"'")
            self.assertEqual(name, path.parent.name, path)

    def test_the_renamed_skills_leave_no_old_name_behind(self):
        for path in sorted(REPO_ROOT.rglob("*")):
            if not path.is_file() or ".git" in path.parts or path.suffix not in {".md", ".json", ".yaml", ".yml"}:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if path.name == "README.md" and path.parent == REPO_ROOT:
                # The acknowledgements say what the two skills used to be called.
                text = text.split("## 来源与致谢", 1)[0]
            self.assertNotIn("setup-matt-pocock-skills", text, path)
            self.assertNotIn("ask-matt", text, path)


if __name__ == "__main__":
    unittest.main()
