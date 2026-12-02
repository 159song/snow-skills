#!/usr/bin/env python3
"""Behaviour tests for the full mode of ``learn-socratic``: its workspace script and its pages.

The seams:

* **CLI seam** for everything a tutor does. ``workspace.py`` runs as a subprocess in a temporary
  directory, exactly as the skill tells the agent to run it. The server it starts is a real
  ``http.server`` child bound to ``127.0.0.1`` on a port the test picked, and the tests talk to
  it over HTTP. Nothing is mocked: "the server is running" means a request was answered.
* **Module seam** for the one rule the CLI cannot reach deterministically: walking upward from a
  busy default port. The default port is a module constant, so the test replaces it with a port
  it is holding.
* **Document seam** for the promises the prose makes about the shipped files: the state example
  in ``FULL-MODE.md`` must validate, the components it lists must exist in the stylesheet, and
  the dashboard must stay read-only.

Every test that starts a server registers ``stop`` as a cleanup, so a failing assertion does not
leave a child process behind.

Server tests are slow on GitHub's macOS runners, about 35 s each: ``http.server`` resolves the host
name of its own address before it listens, and reverse lookup of 127.0.0.1 takes that long there.
The script waits for it, so the tests pass; the subprocess timeout below leaves room for it.
"""

import contextlib
import gc
import importlib.util
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import warnings
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "productivity" / "learn-socratic"
SCRIPT = SKILL_DIR / "scripts" / "workspace.py"
TEMPLATE = SKILL_DIR / "template"
FULL_MODE = SKILL_DIR / "FULL-MODE.md"
SLUG = "rust-ownership"

LESSON_PAGE = (
    '<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">\n'
    '<link rel="stylesheet" href="../assets/learn.css"></head>\n'
    '<body class="page lesson"><main><p>正文</p></main></body></html>\n'
)


def load_script():
    spec = importlib.util.spec_from_file_location("learn_socratic_workspace", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def fields(output):
    """Parse the script's ``key: value`` lines into {key: [value, ...]}."""
    parsed = {}
    for line in output.splitlines():
        key, separator, value = line.partition(": ")
        if separator:
            parsed.setdefault(key, []).append(value)
    return parsed


def fetch(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, response.read().decode("utf-8")


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.port = free_port()

    if not hasattr(unittest.TestCase, "enterContext"):  # Python 3.10
        def enterContext(self, manager):
            value = manager.__enter__()
            self.addCleanup(manager.__exit__, None, None, None)
            return value

    def run_script(self, *args, port="test", cwd=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("LEARN_SOCRATIC_")}
        env["LEARN_SOCRATIC_BIND"] = "127.0.0.1"
        if port is not None:
            env["LEARN_SOCRATIC_PORT"] = str(self.port if port == "test" else port)
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=cwd or self.tmp, env=env, capture_output=True, text=True, timeout=240,
        )

    def serve(self, **kwargs):
        self.addCleanup(self.run_script, "stop")
        return self.run_script("serve", **kwargs)

    @property
    def topic(self):
        return self.tmp / "learning" / SLUG

    def write_state(self, **changes):
        """A populated, valid state with one lesson and one reference page on disk."""
        module = load_script()
        state = {
            "schema": 1,
            "topic": "Rust 所有权",
            "mission": "两周内能独立修改团队的 Rust 服务。",
            "status": "learning",
            "target_level": 4,
            "updated_at": module.now_iso(),
            "focus": "borrowing",
            "subskills": [
                {"id": "move", "name": "所有权与移动", "level": 4, "target": 4, "note": ""},
                {"id": "borrowing", "name": "借用规则", "level": 2, "target": 4, "note": "误以为是运行时加锁"},
            ],
            "records": [
                {"at": module.now_iso(), "subskill": "borrowing", "question": "同时持有 &mut 和 & 会怎样？",
                 "verdict": "partial", "misconception": "认为是运行时报错", "unprompted": False},
            ],
            "lessons": [{"file": "lessons/0001-one-mutable-borrow.html", "title": "一个可变借用", "subskill": "borrowing"}],
            "references": [{"file": "reference/move.html", "title": "移动速查", "subskill": "move"}],
            "notes": ["偏好先看代码。"],
        }
        state.update(changes)
        (self.topic / "lessons" / "0001-one-mutable-borrow.html").write_text(LESSON_PAGE, encoding="utf-8")
        (self.topic / "reference" / "move.html").write_text(LESSON_PAGE, encoding="utf-8")
        module.write_state(self.topic / "state.js", state)
        return state


class InitTests(WorkspaceCase):
    def test_a_new_workspace_has_the_dashboard_and_passes_check(self):
        result = self.run_script("init", SLUG, "--title", "Rust 所有权")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(fields(result.stdout)["status"], ["created"])
        self.assertEqual(fields(result.stdout)["workspace"], [str(self.topic)])
        for name in ("index.html", "state.js", "MISSION.md", "RESOURCES.md",
                     "assets/learn.css", "assets/dashboard.js"):
            self.assertTrue((self.topic / name).is_file(), name)
        for name in ("lessons", "reference"):
            self.assertTrue((self.topic / name).is_dir(), name)
        self.assertIn("Rust 所有权", (self.topic / "state.js").read_text(encoding="utf-8"))
        self.assertEqual(self.run_script("check", SLUG).returncode, 0)

    def test_init_again_restores_shipped_files_and_keeps_progress(self):
        self.run_script("init", SLUG, "--title", "Rust 所有权")
        state = self.write_state()
        (self.topic / "MISSION.md").write_text("# 我的目的\n", encoding="utf-8")
        (self.topic / "index.html").write_text("broken", encoding="utf-8")
        (self.topic / "assets" / "diagram.js").write_text("// mine\n", encoding="utf-8")

        result = self.run_script("init", SLUG, "--title", "别的名字")

        self.assertEqual(fields(result.stdout)["status"], ["refreshed"])
        self.assertEqual((self.topic / "index.html").read_bytes(), (TEMPLATE / "index.html").read_bytes())
        self.assertEqual(load_script().read_state(self.topic / "state.js"), state)
        self.assertEqual((self.topic / "MISSION.md").read_text(encoding="utf-8"), "# 我的目的\n")
        self.assertTrue((self.topic / "assets" / "diagram.js").is_file())

    def test_a_directory_name_that_cannot_go_in_a_url_is_refused(self):
        for name in ("Rust 所有权", "Rust", "../escape", "-leading"):
            with self.subTest(name=name):
                result = self.run_script("init", name)
                self.assertEqual(result.returncode, 2, result.stdout)
        self.assertFalse((self.tmp / "learning").exists())

    def test_creating_learning_inside_a_git_repository_is_mentioned_once(self):
        (self.tmp / ".git").mkdir()
        (self.tmp / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")

        first = self.run_script("init", SLUG)
        second = self.run_script("init", "sql-window-functions")

        self.assertIn(str(self.tmp), fields(first.stdout)["note"][0])
        self.assertNotIn("note", fields(second.stdout))
        self.assertFalse((self.tmp / ".gitignore").exists())

    def test_an_empty_git_directory_is_not_taken_for_a_repository(self):
        """Some agent sandboxes mount an empty ``.git`` into the working directory."""
        if load_script().enclosing_git_repo(self.tmp) is not None:
            self.skipTest("temporary directory is inside a git repository")
        (self.tmp / ".git").mkdir()
        self.assertNotIn("note", fields(self.run_script("init", SLUG).stdout))

    def test_outside_a_git_repository_nothing_is_mentioned(self):
        # The temporary directory may itself sit under a repository on some machines.
        if load_script().enclosing_git_repo(self.tmp) is not None:
            self.skipTest("temporary directory is inside a git repository")
        self.assertNotIn("note", fields(self.run_script("init", SLUG).stdout))

    def test_the_root_page_links_every_topic_by_its_title(self):
        self.run_script("init", SLUG, "--title", "Rust 所有权")
        self.run_script("init", "sql-window-functions", "--title", "SQL <窗口> 函数")

        page = (self.tmp / "learning" / "index.html").read_text(encoding="utf-8")

        self.assertIn('<a href="rust-ownership/">Rust 所有权</a>', page)
        self.assertIn('<a href="sql-window-functions/">SQL &lt;窗口&gt; 函数</a>', page)


class CheckTests(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.run_script("init", SLUG, "--title", "Rust 所有权")

    def assert_invalid(self, fragment):
        result = self.run_script("check", SLUG)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(fields(result.stdout)["status"], ["invalid"])
        self.assertTrue(
            any(fragment in error for error in fields(result.stdout).get("error", [])),
            f"no error mentions {fragment!r}:\n{result.stdout}",
        )

    def test_a_populated_state_with_its_pages_is_valid(self):
        self.write_state()
        result = self.run_script("check", SLUG)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(fields(result.stdout), {"status": ["ok"]})

    def test_an_ascii_quote_inside_a_string_is_reported_as_broken_json(self):
        self.write_state()
        path = self.topic / "state.js"
        path.write_text(path.read_text(encoding="utf-8").replace("误以为是运行时加锁", '误以为是"运行时"加锁'),
                        encoding="utf-8")
        self.assert_invalid("JSON")

    def test_a_file_that_is_not_the_assignment_is_reported(self):
        (self.topic / "state.js").write_text('{"schema": 1}\n', encoding="utf-8")
        self.assert_invalid("window.LEARN_STATE = ")

    def test_references_to_an_unknown_subskill_are_reported(self):
        self.write_state(focus="lifetimes")
        self.assert_invalid("focus")

    def test_a_level_outside_zero_to_five_is_reported(self):
        state = self.write_state()
        state["subskills"][0]["level"] = 6
        load_script().write_state(self.topic / "state.js", state)
        self.assert_invalid("subskills[0].level")

    def test_a_page_on_disk_that_the_state_does_not_list_is_reported(self):
        self.write_state()
        (self.topic / "lessons" / "0002-lifetimes.html").write_text(LESSON_PAGE, encoding="utf-8")
        self.assert_invalid("lessons/0002-lifetimes.html")

    def test_a_listed_page_that_does_not_exist_is_reported(self):
        self.write_state()
        (self.topic / "reference" / "move.html").unlink()
        self.assert_invalid("reference/move.html")

    def test_a_page_without_the_shared_stylesheet_is_reported(self):
        self.write_state()
        (self.topic / "lessons" / "0001-one-mutable-borrow.html").write_text("<p>bare</p>", encoding="utf-8")
        self.assert_invalid("learn.css")

    def test_more_than_fifty_records_are_reported(self):
        state = self.write_state()
        state["records"] = state["records"] * 51
        load_script().write_state(self.topic / "state.js", state)
        self.assert_invalid("records")

    def test_a_stale_timestamp_is_a_warning_not_an_error(self):
        self.write_state(updated_at="2020-01-01T00:00:00Z")
        result = self.run_script("check", SLUG)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("updated_at", fields(result.stdout)["warning"][0])


class ServerTests(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.run_script("init", SLUG, "--title", "Rust 所有权")
        self.base = f"http://127.0.0.1:{self.port}/"

    def answers(self):
        try:
            return fetch(self.base)[0] == 200
        except (OSError, urllib.error.URLError):
            return False

    def test_serve_starts_a_server_that_outlives_the_command(self):
        result = self.serve()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        out = fields(result.stdout)
        self.assertEqual(out["status"], ["started"])
        self.assertEqual(out["port"], [str(self.port)])
        self.assertEqual(out["topic"], [f"{self.base}{SLUG}/"])
        status, dashboard = fetch(out["topic"][0])
        self.assertEqual(status, 200)
        self.assertIn("assets/dashboard.js", dashboard)
        self.assertIn("window.LEARN_STATE = ", fetch(out["topic"][0] + "state.js")[1])
        record = json.loads((self.tmp / "learning" / ".server.json").read_text(encoding="utf-8"))
        self.assertEqual((record["port"], record["bind"]), (self.port, "127.0.0.1"))
        self.assertIsInstance(record["pid"], int)

    def test_a_server_bound_to_loopback_carries_no_exposure_notice(self):
        self.assertNotIn("exposure", fields(self.serve().stdout))

    def test_a_slow_start_is_explained(self):
        """A learner who waited half a minute is told why, and that it will not happen again."""
        module = load_script()
        output = io.StringIO()
        self.addCleanup(self.run_script, "stop")
        environment = {"LEARN_SOCRATIC_BIND": "127.0.0.1", "LEARN_SOCRATIC_PORT": str(self.port)}
        with mock.patch.object(module, "SLOW_START_SECONDS", 0.0), \
                mock.patch.dict(os.environ, environment), \
                contextlib.redirect_stdout(output), warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)
            code = module.main(["--root", str(self.tmp / "learning"), "serve"])
            gc.collect()

        self.assertEqual(code, 0, output.getvalue())
        self.assertIn("主机名", fields(output.getvalue())["note"][0])
        record = json.loads((self.tmp / "learning" / ".server.json").read_text(encoding="utf-8"))
        self.assertNotIn("startup_seconds", record)

    def test_serve_again_reuses_the_running_server(self):
        self.serve()
        first = json.loads((self.tmp / "learning" / ".server.json").read_text(encoding="utf-8"))

        again = self.run_script("serve")

        self.assertEqual(fields(again.stdout)["status"], ["reused"])
        self.assertEqual(json.loads((self.tmp / "learning" / ".server.json").read_text(encoding="utf-8")), first)

    def test_status_follows_the_server(self):
        self.assertEqual(fields(self.run_script("status").stdout)["status"], ["stopped"])
        self.serve()
        self.assertEqual(fields(self.run_script("status").stdout)["status"], ["running"])

    def test_stop_ends_the_server_and_forgets_it(self):
        self.serve()
        self.assertTrue(self.answers())

        result = self.run_script("stop")

        self.assertEqual(fields(result.stdout)["status"], ["stopped"])
        self.assertFalse(self.answers())
        self.assertFalse((self.tmp / "learning" / ".server.json").exists())
        self.assertEqual(self.run_script("stop").returncode, 0)

    def test_a_requested_port_that_is_busy_fails_with_a_command_to_run_by_hand(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as holder:
            holder.bind(("127.0.0.1", self.port))
            holder.listen()
            result = self.serve()

        out = fields(result.stdout)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(out["status"], ["failed"])
        self.assertIn(str(self.port), out["reason"][0])
        self.assertEqual(
            out["manual"],
            [f"LEARN_SOCRATIC_BIND=127.0.0.1 LEARN_SOCRATIC_PORT={self.port} "
             f"python3 {SCRIPT} --root {self.tmp / 'learning'} serve"],
        )
        self.assertFalse((self.tmp / "learning" / ".server.json").exists())

    def test_a_record_left_by_a_dead_server_does_not_block_a_new_one(self):
        (self.tmp / "learning" / ".server.json").write_text(
            json.dumps({"token": "gone", "bind": "127.0.0.1", "port": free_port(), "pid": 1}), encoding="utf-8")

        self.assertEqual(fields(self.run_script("status").stdout)["status"], ["stopped"])
        self.assertEqual(fields(self.serve().stdout)["status"], ["started"])
        self.assertTrue(self.answers())

    def test_stop_never_signals_a_process_it_cannot_prove_is_its_server(self):
        # pid 1 with a token nothing serves: the record is stale, so it is dropped, not acted on.
        (self.tmp / "learning" / ".server.json").write_text(
            json.dumps({"token": "gone", "bind": "127.0.0.1", "port": free_port(), "pid": 1}), encoding="utf-8")
        with mock.patch("os.kill") as kill:
            module = load_script()
            with contextlib.redirect_stdout(io.StringIO()):
                code = module.main(["--root", str(self.tmp / "learning"), "stop"])
        self.assertEqual(code, 0)
        kill.assert_not_called()

    def test_an_environment_that_forbids_sockets_fails_with_the_same_command(self):
        """Agent sandboxes refuse the socket itself. The learner gets a command, not a traceback."""
        module = load_script()
        output = io.StringIO()
        with mock.patch.object(module.socket, "socket", side_effect=PermissionError(1, "Operation not permitted")), \
                mock.patch.object(module, "is_ours", return_value=False), \
                mock.patch.dict(os.environ, {"LEARN_SOCRATIC_BIND": "127.0.0.1"}), \
                contextlib.redirect_stdout(output):
            os.environ.pop("LEARN_SOCRATIC_PORT", None)
            code = module.main(["--root", str(self.tmp / "learning"), "serve"])

        out = fields(output.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(out["status"], ["failed"])
        self.assertIn("沙箱", out["reason"][0])
        self.assertEqual(
            out["manual"],
            [f"LEARN_SOCRATIC_BIND=127.0.0.1 python3 {SCRIPT} --root {self.tmp / 'learning'} serve"],
        )
        self.assertFalse((self.tmp / "learning" / ".server.json").exists())

    def test_serve_before_init_says_what_to_do(self):
        result = self.run_script("serve", cwd=self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(result.returncode, 1)
        self.assertIn("init", result.stdout)

    def test_the_default_port_walks_upward_past_a_busy_one(self):
        module = load_script()
        root = self.tmp / "learning"
        self.addCleanup(self.run_script, "stop")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as holder:
            holder.bind(("127.0.0.1", self.port))
            holder.listen()
            environment = {k: v for k, v in os.environ.items() if not k.startswith("LEARN_SOCRATIC_")}
            environment["LEARN_SOCRATIC_BIND"] = "127.0.0.1"
            output = io.StringIO()
            # In-process, the detached server child outlives its Popen object, which Python
            # reports when that object is collected. Here that is the intended outcome.
            with mock.patch.object(module, "DEFAULT_PORT", self.port), \
                    mock.patch.dict(os.environ, environment, clear=True), \
                    contextlib.redirect_stdout(output), warnings.catch_warnings():
                warnings.simplefilter("ignore", ResourceWarning)
                code = module.main(["--root", str(root), "serve"])
                gc.collect()

        out = fields(output.getvalue())
        self.assertEqual(code, 0, output.getvalue())
        self.assertEqual(out["status"], ["started"])
        chosen = int(out["port"][0])
        self.assertGreater(chosen, self.port)
        self.assertLess(chosen, self.port + module.PORT_SPAN)
        self.assertEqual(fetch(f"http://127.0.0.1:{chosen}/{SLUG}/")[0], 200)


class ShippedPagesTests(unittest.TestCase):
    def test_the_dashboard_is_read_only(self):
        """Pages are viewed from other networks without a login, so they take no input at all."""
        for name in ("index.html", "assets/dashboard.js"):
            text = (TEMPLATE / name).read_text(encoding="utf-8")
            for forbidden in ("<input", "<form", "<textarea", "<button", "<select",
                              "contenteditable", "createElement('input'", "createElement('button'"):
                self.assertNotIn(forbidden, text, f"{name} has {forbidden}")

    def test_the_dashboard_writes_state_as_text_never_as_markup(self):
        """state.js holds text typed by the learner and the agent; none of it may become HTML."""
        script = (TEMPLATE / "assets" / "dashboard.js").read_text(encoding="utf-8")
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(forbidden, script)

    def test_the_dashboard_only_links_to_pages_inside_the_workspace(self):
        script = (TEMPLATE / "assets" / "dashboard.js").read_text(encoding="utf-8")
        pattern = re.search(r"PAGE_LINK = /(.+?)/;", script).group(1)
        allowed = re.compile(pattern.replace("\\/", "/"))
        self.assertTrue(allowed.match("lessons/0001-one-mutable-borrow.html"))
        self.assertTrue(allowed.match("reference/move.html"))
        for hostile in ("javascript:alert(1)", "https://example.com/x.html", "lessons/../../x.html",
                        "//example.com/lessons/x.html"):
            self.assertIsNone(allowed.match(hostile), hostile)

    def test_the_dashboard_polls_every_two_seconds_and_flags_thirty_idle_minutes(self):
        script = (TEMPLATE / "assets" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn("POLL_MS = 2000", script)
        self.assertIn("STALE_MS = 30 * 60 * 1000", script)
        self.assertIn("RECENT_RECORDS = 10", script)

    def test_pages_declare_a_viewport_for_phones(self):
        self.assertIn('name="viewport"', (TEMPLATE / "index.html").read_text(encoding="utf-8"))
        self.assertIn('name="viewport"', FULL_MODE.read_text(encoding="utf-8"))


class FullModeDocumentTests(WorkspaceCase):
    def test_the_state_example_in_the_document_validates(self):
        """The example is what the agent copies; if it drifts from the checker, every run fails."""
        text = FULL_MODE.read_text(encoding="utf-8")
        example = re.search(r"```js\n(window\.LEARN_STATE = .+?)\n```", text, re.S).group(1)
        self.run_script("init", SLUG)
        (self.topic / "state.js").write_text(example + "\n", encoding="utf-8")
        state = load_script().read_state(self.topic / "state.js")
        for page in state["lessons"] + state["references"]:
            (self.topic / page["file"]).write_text(LESSON_PAGE, encoding="utf-8")

        result = self.run_script("check", SLUG)

        self.assertEqual(fields(result.stdout).get("error", []), [])
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_the_lesson_skeleton_in_the_document_validates_as_a_lesson(self):
        text = FULL_MODE.read_text(encoding="utf-8")
        skeleton = re.search(r"```html\n(<!doctype html>.+?)\n```", text, re.S).group(1)
        self.run_script("init", SLUG)
        state = self.write_state()
        (self.topic / state["lessons"][0]["file"]).write_text(skeleton, encoding="utf-8")
        self.assertEqual(self.run_script("check", SLUG).returncode, 0)

    def test_every_class_the_document_teaches_exists_in_the_stylesheet(self):
        text = FULL_MODE.read_text(encoding="utf-8")
        css = (TEMPLATE / "assets" / "learn.css").read_text(encoding="utf-8")
        taught = set()
        for value in re.findall(r'class="([^"]+)"', text):
            taught.update(value.split())
        self.assertGreaterEqual(taught, {"page", "lesson", "reference", "key-point", "callout", "sources"})
        for name in sorted(taught):
            self.assertRegex(css, r"\." + re.escape(name) + r"(?![\w-])", f".{name} is not styled")

    def test_every_subcommand_the_document_names_exists(self):
        text = FULL_MODE.read_text(encoding="utf-8")
        for command in ("init", "check", "serve", "status", "stop"):
            self.assertIn(f"`{command}", text)
            help_text = subprocess.run([sys.executable, str(SCRIPT), command, "--help"],
                                       capture_output=True, text=True, timeout=30)
            self.assertEqual(help_text.returncode, 0, command)

    def test_the_skill_reads_the_full_mode_document_only_on_demand(self):
        skill = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(./FULL-MODE.md)", skill)
        self.assertNotIn("workspace.py", skill)


if __name__ == "__main__":
    unittest.main()
