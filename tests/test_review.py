"""Run the same review and workspace commands as both plugin hosts, in fresh processes."""
import json
import os
from datetime import date, timedelta
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/productivity/learn-socratic/scripts"
WS = SCRIPTS / "workspace.py"
REVIEW = SCRIPTS / "review.py"
# Keep production free of date overrides. Freeze only the scheduler's local calendar.
RUN = """import datetime,sys
sys.path.insert(0,sys.argv.pop(1))
import review
day = datetime.date.fromisoformat(sys.argv.pop(1))
review.today = lambda: day
sys.exit(review.main())
"""
START = date(2027, 1, 1)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "personal notes"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("LEARN_SOCRATIC_")}
        self.env.update(HOME=str(self.home), LEARN_SOCRATIC_ROOT=str(self.root))
        self.day = 0
        self.cwd = self.home

    def command(self, *args):
        return [sys.executable, "-c", RUN, str(SCRIPTS), str(START + timedelta(days=self.day)), *args]

    def run_cli(self, *args, fail=False, stdin=None, workspace=False):
        cmd = [sys.executable, str(WS), "--root", self.root, *args] if workspace else self.command(*args)
        p = subprocess.run(cmd, env=self.env, cwd=self.cwd, input=stdin, text=True,
                           capture_output=True, timeout=15)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(p.returncode != 0, fail, (p.stdout, p.stderr))
        if fail or (workspace and args[0] != "snapshot"):
            return p.stdout + p.stderr
        return json.loads(p.stdout)

    def add(self, topic="cache", skill="key", *, prompt="结果是什么？", fail=False):
        return self.run_cli("add", topic, skill, "--title", "记忆", "--name", "选择依据",
                            "--question", "刚才的问题", "--source", "secret.py",
                            "--misconception", "保密的旧误解", "--verdict", "partial",
                            "--prompt", prompt, fail=fail)

    def snapshot(self):
        return self.run_cli("snapshot", "cache", workspace=True)

    def record(self, card, *args, verdict="correct", fail=False):
        return self.run_cli("record", card["id"], card["revision"], "--verdict", verdict, *args,
                            fail=fail)

    def test_empty_reads_have_no_side_effects_and_new_cards_are_opt_in(self):
        self.assertEqual(self.run_cli("next"), {"next_due": None})
        self.assertFalse(self.root.exists())
        self.assertEqual(self.add()["due"], "2027-01-02")
        self.assertFalse((self.root / ".server.json").exists())
        self.assertFalse((self.home / "learning").exists())
        self.assertEqual(self.run_cli("due"), [])
        self.assertEqual(self.run_cli("next"), {"next_due": "2027-01-02"})
        self.assertIn("已有计划", self.add(fail=True))

    def test_calendar_and_maintenance_across_clients(self):
        self.add()
        for n, (day, following) in enumerate(zip((1, 3, 7, 14, 30, 60), (3, 7, 14, 30, 60, 90)), 1):
            self.day = day
            self.cwd = self.home / f"project-{n % 2}"
            self.cwd.mkdir(exist_ok=True)
            card = self.run_cli("next")
            self.assertEqual(set(card), {"id", "revision", "prompt"})
            self.assertNotIn("secret", str(card))
            self.assertNotIn("旧误解", str(card))
            self.assertNotIn("cache", str(card))
            detail = self.run_cli("evidence", card["id"], card["revision"])
            self.assertEqual(detail["source"], "secret.py")
            result = self.record(card, "--unprompted", "--prompt", "变式")
            self.assertEqual(result["due"], str(START + timedelta(days=following)))
            self.assertEqual((result["streak"], result["level"]), (n, 0))
        self.assertEqual(self.run_cli("stats")["maintenance"], 1)
        self.assertEqual(self.snapshot()["state"]["records"][-1]["question"], "变式")

    def test_late_early_hints_and_repeated_answers(self):
        self.add()
        self.day = 9
        self.assertEqual(self.run_cli("stats")["overdue"], 1)
        late = self.record(self.run_cli("next"), "--unprompted")
        self.assertEqual(late["due"], "2027-01-12")
        again = self.record(self.run_cli("next", "--early"), "--unprompted")
        self.assertEqual(again, late)
        self.day = 11
        hint = self.record(self.run_cli("next"))
        self.assertEqual((hint["due"], hint["streak"]), ("2027-01-13", 0))
        self.day = 12
        miss = self.record(self.run_cli("next"), "--misconception", "错因", verdict="wrong")
        self.assertEqual(miss, self.record(self.run_cli("next", "--early"), "--unprompted"))
        self.assertEqual(self.snapshot()["state"]["subskills"][0]["note"], "错因")

    def test_cross_root_order_skip_and_original_writeback(self):
        self.add(prompt="最早")
        personal = self.root
        self.root = self.home / "other"
        self.env["LEARN_SOCRATIC_ROOT"] = str(self.root)
        self.day = 1
        self.add(prompt="较晚")
        self.env["LEARN_SOCRATIC_EXTRA_ROOTS"] = os.pathsep.join(map(str, [personal, self.root]))
        self.day = 3
        first = self.run_cli("next")
        self.assertEqual(first["prompt"], "最早")
        other = self.run_cli("next", "--skip", first["id"])
        self.assertEqual(other["prompt"], "较晚")
        self.assertEqual(len(self.run_cli("due")), 2)
        self.record(first, "--unprompted")
        self.assertEqual(len(self.run_cli("--root", personal, "due")), 0)
        self.assertEqual(self.run_cli("next"), other)

    def test_parallel_submit_and_stale_full_mode_write(self):
        self.add()
        self.day = 1
        old = self.snapshot()
        card = self.run_cli("next")
        cmd = self.command("record", card["id"], card["revision"], "--verdict", "correct", "--unprompted")
        ps = [subprocess.Popen(cmd, cwd=self.home, env=self.env, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True) for _ in range(2)]
        responses = [p.communicate(timeout=15) for p in ps]
        self.assertEqual(sorted(p.returncode for p in ps), [0, 1], responses)
        self.assertIn("已变化", self.run_cli("save", "cache", old["revision"], workspace=True,
                                          stdin=json.dumps(old["state"]), fail=True))
        current = self.snapshot()
        self.assertEqual(len(current["state"]["records"]), 2)
        del current["state"]["subskills"][0]["review"]
        self.assertIn("review.py", self.run_cli("save", "cache", current["revision"], workspace=True,
                                               stdin=json.dumps(current["state"]), fail=True))

    def test_old_workspace_keeps_progress_and_cap_is_independent(self):
        self.run_cli("init", "cache", workspace=True)
        old = self.snapshot()
        state = old["state"]
        state.update(status="learning", mission="保留", subskills=[
            {"id": "key", "name": "原名", "level": 3, "target": 5, "note": ""}])
        state["records"] = [{"question": str(i), "at": state["updated_at"], "subskill": "key",
                             "verdict": "correct"} for i in range(50)]
        self.run_cli("save", "cache", old["revision"], workspace=True, stdin=json.dumps(state))
        self.assertEqual(self.run_cli("stats")["scheduled"], 0)
        self.add()
        new = self.snapshot()["state"]
        self.assertEqual(len(new["records"]), 50)
        self.assertEqual(new["records"][0]["question"], "1")
        self.assertEqual(new["mission"], "保留")
        self.assertEqual(new["subskills"][0]["level"], 3)
        self.day = 1
        self.record(self.run_cli("next"), "--unprompted")
        self.day = 3
        card = self.run_cli("next")
        self.record(card, "--unprompted", "--promote", "concept", fail=True)
        self.assertEqual(self.record(card, "--unprompted", "--promote", "practice")["level"], 4)
        self.day = 7
        self.assertEqual(self.record(self.run_cli("next"), verdict="partial")["level"], 3)
        self.run_cli("check", "cache", workspace=True)

    def test_corrupt_topic_is_skipped_and_unsafe_ids_rejected(self):
        self.add()
        self.add("other", prompt="正常")
        self.add("../outside", fail=True)
        self.add(skill="../outside", fail=True)
        self.assertFalse((self.home / "outside").exists())
        data = self.snapshot()["state"]
        data["subskills"][0]["review"].update(due="2027-02-30", streak=True, prompt=" ")
        (self.root / "cache/state.js").write_text("window.LEARN_STATE = " + json.dumps(data) + ";")
        errors = self.run_cli("check", "cache", workspace=True, fail=True)
        for key in ("due", "streak", "prompt"):
            self.assertIn("review." + key, errors)
        self.day = 1
        self.assertEqual(self.run_cli("next")["prompt"], "正常")

    def test_promotion_requires_fresh_evidence_even_after_extra_practice(self):
        self.add()
        self.day = 1
        card = self.run_cli("next")
        self.record(card, "--unprompted", "--promote", "concept", fail=True)
        self.record(card, "--unprompted")
        self.day = 3
        self.assertEqual(self.record(self.run_cli("next"), "--unprompted",
                                     "--promote", "concept")["level"], 1)
        self.record(self.run_cli("next", "--early"), "--unprompted")
        self.day = 7
        card = self.run_cli("next")
        self.record(card, "--unprompted", "--promote", "concept", fail=True)
        self.record(card, "--unprompted")
        self.day = 14
        self.assertEqual(self.record(self.run_cli("next"), "--unprompted",
                                     "--promote", "concept")["level"], 2)

    def test_timezone_and_default_root(self):
        del self.env["LEARN_SOCRATIC_ROOT"]
        self.add()
        self.assertTrue((self.home / "snow-learning/learning/cache/state.js").exists())
        for zone, day in [("Asia/Shanghai", "2027-01-02"), ("America/Los_Angeles", "2027-01-01")]:
            self.env["LEARN_SOCRATIC_TZ"] = zone
            code = """import review
from datetime import datetime
class Clock(datetime):
    @classmethod
    def now(cls, tz):
        return datetime.fromisoformat('2027-01-01T17:00:00+00:00').astimezone(tz)
review.datetime = Clock
print(review.today())
"""
            self.assertEqual(subprocess.check_output([sys.executable, "-c", code], env=self.env,
                                                     cwd=SCRIPTS, text=True).strip(), day)
