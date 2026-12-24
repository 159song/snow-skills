#!/usr/bin/env python3
"""Workspace and server helper for the full mode of the learn-socratic skill.

    workspace.py init <slug> [--title TITLE]   create or refresh ./learning/<slug>/
    workspace.py check <slug>                  validate ./learning/<slug>/state.js
    workspace.py snapshot <slug>               read state and revision
    workspace.py save <slug> <revision>        validated replacement from JSON stdin
    workspace.py serve                         start (or reuse) the static server for ./learning/
    workspace.py status                        say whether that server is running
    workspace.py stop                          stop it

The pages are served by Python's own ``http.server``; this script only starts and stops it and
remembers where it is (``learning/.server.json``). There is no login: every file under
``learning/`` can be read by whoever can reach the port.

Environment:
    LEARN_SOCRATIC_BIND   address to bind, default 0.0.0.0
    LEARN_SOCRATIC_PORT   port to use; without it the first free port from 8765 upward is taken

Standard library only.
"""

import argparse
import datetime
import fcntl
import hashlib
import html
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = SKILL_DIR / "template"
# Files the skill owns inside a topic directory. `init` overwrites them, so a newer version of
# the skill reaches existing workspaces. Everything else in the workspace belongs to the learner.
SHIPPED_FILES = ("index.html", "assets/learn.css", "assets/dashboard.js")

STATE_FILE = "state.js"
STATE_PREFIX = "window.LEARN_STATE = "
SERVER_FILE = ".server.json"
SCHEMA = 1
MAX_RECORDS = 50
DEFAULT_BIND = "0.0.0.0"
DEFAULT_PORT = 8765
PORT_SPAN = 50
# `http.server` looks up the host name of its own address before it accepts connections. That is
# instant on most machines and takes 35 s (127.0.0.1) to 70 s (0.0.0.0) where reverse lookup is
# slow, as measured on GitHub's macOS runners. The budget covers the slow case.
READY_SECONDS = 90.0
SLOW_START_SECONDS = 5.0
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
LESSON_FILE = re.compile(r"^lessons/\d{4}-[a-z0-9][a-z0-9-]*\.html$")
REFERENCE_FILE = re.compile(r"^reference/[a-z0-9][a-z0-9-]*\.html$")
STATUSES = ("diagnosing", "learning", "graduated")
VERDICTS = ("correct", "partial", "wrong")

MISSION_STUB = """# 学习目的：{title}

## 为什么学
{{1–3 句。学会之后，工作或生活里具体有什么不一样。}}

## 学成的标志
- {{一件具体的、看得见的、到时候能做到的事}}

## 约束
- {{时间、已有基础、偏好的学习方式}}

## 暂不涉及
- {{相邻但现在不追的主题}}
"""

RESOURCES_STUB = """# {title} 的资料

第一次需要直接讲解之前才开始查找。只收可信度高的来源；每条写明它讲什么、什么时候用。

## 知识

## 社区

## 缺口
"""


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("not a string")
    return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))


def write_state(path, state):
    text = STATE_PREFIX + json.dumps(state, ensure_ascii=False, indent=2) + ";\n"
    fd, filename = tempfile.mkstemp(dir=path.parent)
    tmp = Path(filename)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def locked(topic):
    """Lock the directory, since atomic replacement changes the state file inode."""
    fd = os.open(topic, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def revision(state):
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()


def topic_path(root, slug):
    if not SLUG.fullmatch(slug):
        raise ValueError("无效主题目录名")
    topic = Path(root).expanduser().resolve() / slug
    if topic.is_symlink() or (topic / STATE_FILE).is_symlink():
        raise ValueError("主题或进度文件不能是符号链接")
    return topic


def plans(state):
    return {item["id"]: item["review"] for item in state["subskills"] if "review" in item}


def commit_state(topic, state, *, previous=None):
    state["updated_at"] = now_iso()
    errors, _ = check_state(topic, state)
    if errors:
        raise ValueError("，".join(errors))
    if previous is not None and plans(previous) != plans(state):
        raise ValueError("复习计划请用 review.py 更新")
    write_state(topic / STATE_FILE, state)


def cmd_snapshot(args):
    state = read_state(topic_path(args.root, args.slug) / STATE_FILE)
    print(json.dumps({"revision": revision(state), "state": state}, ensure_ascii=False))


def cmd_save(args):
    topic = topic_path(args.root, args.slug)
    state = json.load(sys.stdin)
    if not isinstance(state, dict):
        raise ValueError("需要完整的 JSON 对象")
    with locked(topic):
        old = read_state(topic / STATE_FILE)
        if revision(old) != args.revision:
            raise ValueError("进度已变化，请重新读取并合并")
        commit_state(topic, state, previous=old)
    print("status: ok")


def read_state(path):
    """Return the object assigned in state.js. Raises ValueError when it is not that shape."""
    text = path.read_text(encoding="utf-8").strip()
    if not text.startswith(STATE_PREFIX):
        raise ValueError(f"文件必须以 `{STATE_PREFIX}` 开头")
    body = text[len(STATE_PREFIX):].rstrip()
    if body.endswith(";"):
        body = body[:-1]
    try:
        state = json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError(f"赋值号右边不是合法的 JSON：{error}") from error
    if not isinstance(state, dict):
        raise ValueError("赋值号右边必须是一个对象")
    return state


def empty_state(title):
    return {
        "schema": SCHEMA,
        "topic": title,
        "mission": "",
        "status": "diagnosing",
        "target_level": 4,
        "updated_at": now_iso(),
        "focus": None,
        "subskills": [],
        "records": [],
        "lessons": [],
        "references": [],
        "notes": [],
    }


# --------------------------------------------------------------------------------------- init


def enclosing_git_repo(path):
    for parent in [path, *path.parents]:
        marker = parent / ".git"
        # A worktree has a `.git` file. An empty `.git` directory is not a repository: some
        # agent sandboxes mount one into the working directory to protect it.
        if marker.is_file() or (marker / "HEAD").exists():
            return parent
    return None


def topic_dirs(root):
    return sorted(p.parent for p in root.glob(f"*/{STATE_FILE}") if SLUG.match(p.parent.name))


def write_root_index(root):
    """A plain list of topics, so the server root is a page and not a directory listing."""
    items = []
    for topic in topic_dirs(root):
        try:
            title = str(read_state(topic / STATE_FILE).get("topic") or topic.name)
        except (OSError, ValueError):
            title = topic.name
        items.append(f'<li><a href="{topic.name}/">{html.escape(title)}</a></li>')
    page = (
        '<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>学习主题</title>\n"
        "<style>body{font:16px/1.7 system-ui,sans-serif;max-width:36rem;margin:2rem auto;"
        "padding:0 1rem;color-scheme:light dark}li{margin:.4rem 0}</style>\n"
        "</head>\n<body>\n<h1>学习主题</h1>\n<ul>\n" + "\n".join(items) + "\n</ul>\n</body>\n</html>\n"
    )
    (root / "index.html").write_text(page, encoding="utf-8")


def cmd_init(args):
    if not SLUG.match(args.slug):
        print("error: 主题目录名只能用小写字母、数字和连字符，例如 rust-ownership")
        return 2
    root = Path(args.root).expanduser().resolve()
    root_is_new = not root.exists()
    topic = topic_path(root, args.slug)
    topic_is_new = init_topic(topic, args.title or args.slug)

    print(f"status: {'created' if topic_is_new else 'refreshed'}")
    print(f"workspace: {topic}")
    print(f"state: {topic / STATE_FILE}")
    repo = enclosing_git_repo(root.parent)
    if root_is_new and repo is not None:
        print(f"note: learning/ 建在 git 仓库 {repo} 里。要不要提交或忽略它由你决定，脚本没有改 .gitignore。")
    return 0


def init_topic(topic, title):
    topic.mkdir(parents=True, exist_ok=True)
    with locked(topic):
        fresh = not (topic / STATE_FILE).exists()
        for name in ("lessons", "reference", "assets"):
            (topic / name).mkdir(exist_ok=True)
        for name in SHIPPED_FILES:
            shutil.copyfile(TEMPLATE_DIR / name, topic / name)
        if fresh:
            write_state(topic / STATE_FILE, empty_state(title))
        for name, stub in (("MISSION.md", MISSION_STUB), ("RESOURCES.md", RESOURCES_STUB)):
            if not (topic / name).exists():
                (topic / name).write_text(stub.format(title=title), encoding="utf-8")
    write_root_index(topic.parent)
    return fresh


# -------------------------------------------------------------------------------------- check


def review_errors(plan, where):
    if not isinstance(plan, dict):
        return [f"{where} 必须是对象"]
    errors = []
    for key in ("due", "last_attempt_day"):
        value = plan.get(key)
        try:
            if datetime.date.fromisoformat(value).isoformat() != value:
                raise ValueError
        except (ValueError, TypeError):
            errors.append(f"{where}.{key} 必须是 YYYY-MM-DD")
    if not errors and plan["due"] <= plan["last_attempt_day"]:
        errors.append(f"{where}.due 必须晚于上次练习")
    streak = plan.get("streak")
    if type(streak) is not int or streak < 0:
        errors.append(f"{where}.streak 必须是非负整数")
    promoted = plan.get("promoted_at", 0)
    if type(promoted) is not int or (type(streak) is int and not 0 <= promoted <= streak):
        errors.append(f"{where}.promoted_at 超出连续通过次数")
    for key in ("prompt", "source", "kind"):
        if not isinstance(plan.get(key), str) or not plan[key].strip():
            errors.append(f"{where}.{key} 必须是非空字符串")
    return errors


def check_state(topic, state=None):
    """Return (errors, warnings) for the workspace at `topic`."""
    errors, warnings = [], []
    path = topic / STATE_FILE
    try:
        if state is None:
            state = read_state(path)
    except OSError as error:
        return [f"读不到 {path}：{error}"], warnings
    except ValueError as error:
        return [f"{STATE_FILE}：{error}"], warnings

    def text(key, required=True):
        value = state.get(key)
        if not isinstance(value, str) or (required and not value.strip()):
            errors.append(f"`{key}` 必须是{'非空' if required else ''}字符串")

    if state.get("schema") != SCHEMA:
        errors.append(f"`schema` 必须是 {SCHEMA}")
    text("topic")
    text("mission", required=False)
    if state.get("status") not in STATUSES:
        errors.append(f"`status` 必须是 {' / '.join(STATUSES)} 之一")
    if not is_level(state.get("target_level"), low=1):
        errors.append("`target_level` 必须是 1 到 5 的整数")
    try:
        updated = parse_time(state.get("updated_at"))
    except ValueError:
        errors.append("`updated_at` 必须是 ISO 8601 时间，例如 2026-12-02T05:30:00Z")
    else:
        drift = abs(updated.timestamp() - path.stat().st_mtime)
        if drift > 600:
            warnings.append("`updated_at` 和文件的修改时间相差超过 10 分钟；用 `date -u +%Y-%m-%dT%H:%M:%SZ` 取当前时间")

    ids = set()
    subskills = state.get("subskills")
    if not isinstance(subskills, list):
        errors.append("`subskills` 必须是列表")
        subskills = []
    for index, item in enumerate(subskills):
        where = f"subskills[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where} 必须是对象")
            continue
        if "review" in item:
            errors.extend(review_errors(item["review"], f"{where}.review"))
        ident = item.get("id")
        if not isinstance(ident, str) or not SLUG.fullmatch(ident):
            errors.append(f"{where}.id 只能用小写字母、数字和连字符，例如 borrow-rules")
        elif ident in ids:
            errors.append(f"{where}.id 重复：{ident}")
        else:
            ids.add(ident)
        if not isinstance(item.get("name"), str) or not item["name"].strip():
            errors.append(f"{where}.name 必须是非空字符串")
        if not is_level(item.get("level")):
            errors.append(f"{where}.level 必须是 0 到 5 的整数")
        if not is_level(item.get("target"), low=1):
            errors.append(f"{where}.target 必须是 1 到 5 的整数")
        if not isinstance(item.get("note", ""), str):
            errors.append(f"{where}.note 必须是字符串")

    focus = state.get("focus")
    if focus is not None and (not isinstance(focus, str) or focus not in ids):
        errors.append(f"`focus` 指向不存在的子技能：{focus!r}")

    records = state.get("records")
    if not isinstance(records, list):
        errors.append("`records` 必须是列表")
        records = []
    if len(records) > MAX_RECORDS:
        errors.append(f"`records` 最多保留 {MAX_RECORDS} 条；把更早的并入对应子技能的 note")
    for index, item in enumerate(records):
        where = f"records[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where} 必须是对象")
            continue
        try:
            parse_time(item.get("at"))
        except ValueError:
            errors.append(f"{where}.at 必须是 ISO 8601 时间")
        if not isinstance(item.get("subskill"), str) or item["subskill"] not in ids:
            errors.append(f"{where}.subskill 指向不存在的子技能：{item.get('subskill')!r}")
        if not isinstance(item.get("question"), str) or not item["question"].strip():
            errors.append(f"{where}.question 必须是非空字符串")
        if item.get("verdict") not in VERDICTS:
            errors.append(f"{where}.verdict 必须是 {' / '.join(VERDICTS)} 之一")
        if not isinstance(item.get("misconception", ""), str):
            errors.append(f"{where}.misconception 必须是字符串")
        if not isinstance(item.get("unprompted", False), bool):
            errors.append(f"{where}.unprompted 必须是 true 或 false")

    for key, folder, pattern, example in (
        ("lessons", "lessons", LESSON_FILE, "lessons/0001-borrow-rules.html"),
        ("references", "reference", REFERENCE_FILE, "reference/borrowing.html"),
    ):
        pages = state.get(key)
        if not isinstance(pages, list):
            errors.append(f"`{key}` 必须是列表")
            pages = []
        listed = set()
        for index, item in enumerate(pages):
            where = f"{key}[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{where} 必须是对象")
                continue
            name = item.get("file")
            if not isinstance(item.get("title"), str) or not item["title"].strip():
                errors.append(f"{where}.title 必须是非空字符串")
            if not isinstance(item.get("subskill"), str) or item["subskill"] not in ids:
                errors.append(f"{where}.subskill 指向不存在的子技能：{item.get('subskill')!r}")
            if not isinstance(name, str) or not pattern.match(name):
                errors.append(f"{where}.file 的写法应当像 {example}")
                continue
            listed.add(name)
            page = topic / name
            if not page.is_file():
                errors.append(f"{where}.file 不存在：{name}")
            elif "../assets/learn.css" not in page.read_text(encoding="utf-8", errors="replace"):
                errors.append(f"{name} 没有引用 ../assets/learn.css")
        for page in sorted((topic / folder).glob("*.html")):
            if f"{folder}/{page.name}" not in listed:
                errors.append(f"{folder}/{page.name} 没有登记在 `{key}` 里")

    notes = state.get("notes")
    if not isinstance(notes, list) or not all(isinstance(note, str) for note in notes):
        errors.append("`notes` 必须是字符串列表")
    return errors, warnings


def is_level(value, low=0):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= 5


def cmd_check(args):
    topic = Path(args.root).expanduser().resolve() / args.slug
    errors, warnings = check_state(topic)
    for warning in warnings:
        print(f"warning: {warning}")
    for error in errors:
        print(f"error: {error}")
    print(f"status: {'invalid' if errors else 'ok'}")
    return 1 if errors else 0


# ------------------------------------------------------------------------------------- server


def local_host(bind):
    """The address this machine uses to reach a server bound to `bind`."""
    return "127.0.0.1" if bind in ("", "0.0.0.0") else "[::1]" if bind == "::" else bind


def read_server(root):
    try:
        info = json.loads((root / SERVER_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    wanted = isinstance(info, dict) and isinstance(info.get("port"), int) and info.get("token")
    return info if wanted else None


def is_ours(info):
    """True when the server on the recorded port serves this very `learning/` directory.

    The record itself sits in the served directory, so the server can be asked for it. A token
    that matches proves both that something answers on the port and that it is this workspace's
    server, which a bare pid check cannot: pids are reused.
    """
    url = f"http://{local_host(info.get('bind', DEFAULT_BIND))}:{info['port']}/{SERVER_FILE}"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as response:
            served = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return False
    return isinstance(served, dict) and served.get("token") == info["token"]


def port_is_free(bind, port):
    """False when the port is taken. Raises OSError when sockets are not allowed at all."""
    family = socket.AF_INET6 if ":" in bind else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((bind, port))
        except PermissionError:
            raise
        except OSError:
            return False
    return True


def candidate_ports(first, strict):
    """An explicitly requested port is the only candidate; the default walks upward."""
    return [first] if strict else list(range(first, first + PORT_SPAN))


def outward_address():
    """The address of the interface that carries outbound traffic. No packet is sent."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
    except OSError:
        return None


def describe(root, info, status):
    bind, port = info.get("bind", DEFAULT_BIND), info["port"]
    print(f"status: {status}")
    print(f"bind: {bind}")
    print(f"port: {port}")
    base = f"http://{local_host(bind)}:{port}/"
    print(f"local: {base}")
    if bind in ("", "0.0.0.0", "::"):
        address = outward_address()
        if address:
            print(f"network: http://{address}:{port}/")
        print(
            "exposure: 页面没有登录。能连到这个端口的人都能读 learning/ 下的全部文件，"
            "包括 MISSION.md 和答题记录。只想本机访问时，先 stop，再设 LEARN_SOCRATIC_BIND=127.0.0.1 后 serve。"
        )
    for topic in topic_dirs(root):
        print(f"topic: {base}{topic.name}/")


def manual_command(root):
    """The same `serve`, for the user to run where listening on a port is allowed."""
    settings = "".join(
        f"{name}={shlex.quote(os.environ[name])} "
        for name in ("LEARN_SOCRATIC_BIND", "LEARN_SOCRATIC_PORT") if os.environ.get(name)
    )
    return f"{settings}python3 {shlex.quote(str(Path(__file__).resolve()))} --root {shlex.quote(str(root))} serve"


def cmd_serve(args):
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"error: {root} 不存在；先运行 init")
        return 1
    bind = os.environ.get("LEARN_SOCRATIC_BIND") or DEFAULT_BIND
    requested = os.environ.get("LEARN_SOCRATIC_PORT")
    try:
        first = int(requested) if requested else DEFAULT_PORT
    except ValueError:
        print(f"error: LEARN_SOCRATIC_PORT 不是数字：{requested!r}")
        return 2

    running = read_server(root)
    if running and is_ours(running):
        describe(root, running, "reused")
        if running.get("bind") != bind or (requested and running["port"] != first):
            print("note: 正在运行的服务和当前的环境变量设置不一致；要按新设置运行，先 stop 再 serve。")
        return 0

    record = root / SERVER_FILE
    try:
        info, reason = start_server(root, record, bind, first, strict=bool(requested))
    except OSError as error:
        # Agent sandboxes commonly forbid opening a listening socket at all.
        info, reason = None, f"当前环境不允许监听端口（{error}）；常见原因是 agent 的沙箱"
    if info:
        describe(root, info, "started")
        if info["startup_seconds"] > SLOW_START_SECONDS:
            print(f"note: 服务启动用了 {info['startup_seconds']:.0f} 秒，原因是这台机器把自己的地址解析成主机名很慢。"
                  "只影响启动，不影响页面访问；服务在运行期间不需要再等。")
        return 0
    record.unlink(missing_ok=True)
    print("status: failed")
    print(f"reason: {reason}")
    print(f"manual: {manual_command(root)}")
    return 1


def start_server(root, record, bind, first, strict):
    """Start the server on the first usable candidate port. Returns (record, None) or (None, why)."""
    reason = f"从 {first} 起的 {PORT_SPAN} 个端口都被占用"
    if strict:
        reason = f"端口 {first} 被占用（LEARN_SOCRATIC_PORT 指定的端口不会自动换）"
    for port in candidate_ports(first, strict):
        if not port_is_free(bind, port):
            continue
        info = {"token": secrets.token_hex(16), "bind": bind, "port": port, "pid": None,
                "started_at": now_iso()}
        record.write_text(json.dumps(info), encoding="utf-8")
        child = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(port), "--bind", bind,
             "--directory", str(root)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        started = time.monotonic()
        deadline = started + READY_SECONDS
        while time.monotonic() < deadline and child.poll() is None:
            if is_ours(info):
                info["pid"] = child.pid
                record.write_text(json.dumps(info), encoding="utf-8")
                return dict(info, startup_seconds=time.monotonic() - started), None
            time.sleep(0.1)
        if child.poll() is None:
            child.terminate()
            return None, f"服务进程在 {READY_SECONDS:.0f} 秒内没有就绪"
        # The child exited: most likely another process took the port between the probe and the
        # bind. Try the next candidate.
        reason = f"服务进程启动后立刻退出（退出码 {child.returncode}）"
    return None, reason


def cmd_status(args):
    root = Path(args.root).expanduser().resolve()
    info = read_server(root)
    if info and is_ours(info):
        describe(root, info, "running")
        return 0
    print("status: stopped")
    return 0


def cmd_stop(args):
    root = Path(args.root).expanduser().resolve()
    info = read_server(root)
    if not info or not is_ours(info):
        (root / SERVER_FILE).unlink(missing_ok=True)
        print("status: stopped")
        print("note: 没有正在运行的服务。")
        return 0
    pid = info.get("pid")
    if not isinstance(pid, int):
        print("status: running")
        print("error: 记录里没有进程号，无法停止；请手动结束占用该端口的进程。")
        return 1
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    except PermissionError as error:
        print("status: running")
        print(f"error: 无权结束进程 {pid}：{error}")
        return 1
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and is_ours(info):
        time.sleep(0.1)
    (root / SERVER_FILE).unlink(missing_ok=True)
    print("status: stopped")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="learn-socratic 完整模式：工作区与服务")
    parser.add_argument("--root", default="learning", help="工作区根目录，默认 ./learning")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="创建或刷新一个主题的工作区")
    init.add_argument("slug")
    init.add_argument("--title", help="主题的显示名，只在新建时使用")
    init.set_defaults(run=cmd_init)
    snapshot = commands.add_parser("snapshot", help="读取完整进度与版本")
    snapshot.add_argument("slug")
    snapshot.set_defaults(run=cmd_snapshot)
    save = commands.add_parser("save", help="从标准输入校验并原子保存完整 JSON")
    save.add_argument("slug")
    save.add_argument("revision")
    save.set_defaults(run=cmd_save)
    check = commands.add_parser("check", help="校验一个主题的 state.js")
    check.add_argument("slug")
    check.set_defaults(run=cmd_check)
    commands.add_parser("serve", help="启动或复用服务").set_defaults(run=cmd_serve)
    commands.add_parser("status", help="服务是否在运行").set_defaults(run=cmd_status)
    commands.add_parser("stop", help="停止服务").set_defaults(run=cmd_stop)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError) as error:
        # A read-only directory or a sandbox that forbids the write: say so in one line.
        print("status: failed")
        print(f"reason: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
