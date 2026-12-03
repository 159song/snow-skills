#!/usr/bin/env python3
"""把 src/*.md 编译成 lessons/*.html，并（加 --state 时）同步 state.js 里的讲解页和子技能。

    python3 build.py            只编译
    python3 build.py --state    编译，并把 state.js 的 lessons / subskills 改成与 src/ 一致

每个源文件的 front matter：

    ---
    part: <所属部分，写在 kicker 里；同时决定归属哪个子技能>
    title: <页面标题>
    lede: <标题下的一句话>
    ---

正文是一小套 Markdown：## / ### 标题、段落、- 和 1. 列表（可嵌套一层）、
| 表格 |、``` 代码块、> [!KEY] / > [!NOTE] / > [!PITFALL] 提示框。结尾的 `## 来源` 用列表写，
相对路径会解析到公开仓库 159song/snow-skills 的 main。eng/ prod/ oa/ books/ ls/ 是目录缩写。
只用标准库。
"""

import datetime
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "lessons"
BASE = "https://github.com/159song/snow-skills/blob/main/"
ALIAS = {
    "eng/": "skills/engineering/",
    "prod/": "skills/productivity/",
    "oa/": "skills/orchestra-auto/",
    "books/": "skills/books/",
    "ls/": "skills/productivity/learn-socratic/",
}

#: (子技能 id, 面板上的名字, 源文件 part 的取值, 当前的误解或下一步)。
#: lessons 的顺序就是 src/ 的文件名顺序；subskills 的顺序就是这里的顺序。
PARTS = [
    ("overview", "总览与速查", "总览与速查", "未考查：用户选择只听讲解。"),
    ("plugin-packaging", "插件骨架与双端清单", "插件骨架", "未考查：用户选择只听讲解。"),
    ("skill-anatomy", "skill 的结构与写法", "skill 的结构与写法", "未考查：用户选择只听讲解。"),
    ("flow-skills-design", "流程 skill 的系统设计", "流程 skill 的系统设计", "未考查：用户选择只听讲解。"),
    ("orchestra-front", "orchestra-auto：分工、路由与派发", "orchestra-auto · 前半", "未考查：用户选择只听讲解。"),
    ("orchestra-back", "orchestra-auto：台账、验收与收尾", "orchestra-auto · 后半", "未考查：用户选择只听讲解。"),
    ("learn-explain-design", "learn-socratic 与 explain 的设计", "learn-socratic 与 explain", "未考查：用户选择只听讲解。"),
    ("rag-design", "rag-lifecycle 的设计", "rag-lifecycle", "未考查：用户选择只听讲解。"),
    ("piagent-design", "dg-piagent 的设计", "dg-piagent", "未考查：用户选择只听讲解。"),
    ("books-design", "books 的三档加载", "books", "未考查：用户选择只听讲解。"),
]
PART_TO_ID = {label: pid for pid, _, label, _ in PARTS}

ITEM = re.compile(r"^(\s*)([-*+]|\d+[.、)])\s+(.*)$")
FENCE = re.compile(r"^\s*```")
HEADING = re.compile(r"^(#{2,3})\s+(.*?)\s*#*\s*$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}.*\|")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
CALLOUT = re.compile(r"^\[!(KEY|NOTE|PITFALL)\]\s*")


# ── 行内 ───────────────────────────────────────────────────────────────────

def href(match):
    label, target = match.group(1), html.unescape(match.group(2))
    if re.match(r"^(https?:|mailto:|#)", target) or target.endswith(".html"):
        url = target
    else:
        for short, full in ALIAS.items():
            if target.startswith(short):
                target = full + target[len(short):]
                break
        url = BASE + target
    return '<a href="%s">%s</a>' % (html.escape(url, quote=True), label)


def inline(text):
    """`code` 先换成占位符保护起来，再转义、处理链接和 **粗体**，最后换回去。

    用占位符而不是按反引号切段，是为了让粗体和链接的文字里可以包含代码段。
    """
    spans = []

    def keep(match):
        spans.append("<code>" + html.escape(match.group(1)) + "</code>")
        return "\x00%d\x00" % (len(spans) - 1)

    text = re.sub(r"`([^`]+)`", keep, text)
    text = LINK.sub(href, html.escape(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub("\x00(\\d+)\x00", lambda match: spans[int(match.group(1))], text)


# ── 块级 ───────────────────────────────────────────────────────────────────

def split_row(line):
    line = line.strip().strip("|")
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line)]


def table(rows):
    out = ['<div class="table-scroll"><table><tr>']
    out += ["<th>%s</th>" % inline(c) for c in split_row(rows[0])]
    out.append("</tr>")
    for row in rows[2:]:
        out.append("<tr>" + "".join("<td>%s</td>" % inline(c) for c in split_row(row)) + "</tr>")
    out.append("</table></div>")
    return "".join(out)


def listing(items, force_ordered=False):
    """items: [(缩进, 是否有序, 文本)]。缩进更深的是上一项的子列表。"""
    tag = "ol" if force_ordered or items[0][1] else "ul"
    out, i, base = ["<%s>" % tag], 0, items[0][0]
    while i < len(items) and items[i][0] >= base:
        item = "<li>" + inline(items[i][2])
        i += 1
        if i < len(items) and items[i][0] > base:
            start = i
            while i < len(items) and items[i][0] > base:
                i += 1
            item += listing(items[start:i])
        out.append(item + "</li>")
    out.append("</%s>" % tag)
    return "".join(out)


def callout(lines):
    kind = "NOTE"
    if CALLOUT.match(lines[0]):
        match = CALLOUT.match(lines[0])
        kind, lines[0] = match.group(1), lines[0][match.end():]
    blocks, para, items = [], [], []

    def flush_para():
        if para:
            blocks.append("<p>%s</p>" % inline(" ".join(para)))
            del para[:]

    def flush_items():
        if items:
            blocks.append(listing(items))
            del items[:]

    for line in lines + [""]:
        text = line.strip()
        item = ITEM.match(text)
        if item:
            flush_para()
            items.append((0, item.group(2)[0].isdigit(), item.group(3)))
        elif text:
            flush_items()
            para.append(text)
        else:
            flush_para()
            flush_items()
    flush_para()
    flush_items()
    if kind == "KEY":
        return '<p class="key-point">%s</p>' % inline(" ".join(lines).strip())
    cls = "callout pitfall" if kind == "PITFALL" else "callout"
    return '<aside class="%s">%s</aside>' % (cls, "".join(blocks))


def list_items(lines, i):
    """从第 i 行起收集一个列表，返回 (items, 下一个下标)。"""
    items = []
    while i < len(lines):
        line = lines[i]
        match = ITEM.match(line)
        if match:
            items.append((len(line) - len(line.lstrip()), match.group(2)[0].isdigit(), match.group(3)))
        elif line.strip() and items and line.startswith((" ", "\t")) and not FENCE.match(line) \
                and not line.lstrip().startswith(">"):
            items[-1] = (items[-1][0], items[-1][1], items[-1][2] + " " + line.strip())
        elif not line.strip():
            # 空行之后如果还是缩进的续行，属于同一个列表；否则列表结束
            nxt = i + 1
            while nxt < len(lines) and not lines[nxt].strip():
                nxt += 1
            if nxt < len(lines) and lines[nxt].startswith((" ", "\t")) and not ITEM.match(lines[nxt]) \
                    and items and not FENCE.match(lines[nxt]) and not lines[nxt].lstrip().startswith(">"):
                items[-1] = (items[-1][0], items[-1][1], items[-1][2] + " " + lines[nxt].strip())
                i = nxt + 1
                continue
            break
        else:
            break
        i += 1
    return items, i


def blocks(lines):
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if FENCE.match(line):
            i += 1
            code = []
            while i < len(lines) and not FENCE.match(lines[i]):
                code.append(lines[i])
                i += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(code)))
            i += 1
            continue
        heading = HEADING.match(line)
        if heading:
            title, level = heading.group(2), len(heading.group(1))
            i += 1
            if title == "来源" and level == 2:
                while i < len(lines) and not lines[i].strip():
                    i += 1
                items, i = list_items(lines, i)
                out.append('<section class="sources"><h2>来源</h2><ol>%s</ol></section>' % "".join(
                    "<li>%s</li>" % inline(t[2]) for t in items))
                continue
            out.append("<h%d>%s</h%d>" % (level, inline(title), level))
            continue
        if line.lstrip().startswith(">"):
            quote = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote.append(lines[i].lstrip()[1:].lstrip())
                i += 1
            out.append(callout(quote))
            continue
        if "|" in line and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                rows.append(lines[i])
                i += 1
            out.append(table(rows))
            continue
        if ITEM.match(line):
            items, i = list_items(lines, i)
            out.append(listing(items))
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^\s*(#{2,3}\s|```|>|\s([-*+]|\d+[.、)])\s)", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))
    return "\n".join(out)


PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="../assets/learn.css">
<link rel="stylesheet" href="../assets/pages.css">
</head>
<body class="page lesson">
<nav class="crumbs"><a href="../">← 进度面板</a></nav>
<header>
  <p class="kicker">讲解 {num} · {part}</p>
  <h1>{title}</h1>
  <p class="lede">{lede}</p>
</header>
<main>
{body}
</main>
<footer class="page-foot">{nav}</footer>
</body>
</html>
"""


def load(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise SystemExit("%s: 缺少 front matter" % path.name)
    _, head, body = text.split("---", 2)
    meta = dict((k.strip(), v.strip()) for k, v in
                (line.split(":", 1) for line in head.strip().splitlines() if ":" in line))
    for key in ("part", "title", "lede"):
        if not meta.get(key):
            raise SystemExit("%s: front matter 缺少 %s" % (path.name, key))
    if meta["part"] not in PART_TO_ID:
        raise SystemExit("%s: part「%s」不在 build.py 的 PARTS 里" % (path.name, meta["part"]))
    return meta, body.lstrip("\n").splitlines()


def main(sync_state):
    sources = sorted(SRC.glob("*.md"))
    if not sources:
        raise SystemExit("src/ 下没有 .md")
    OUT.mkdir(exist_ok=True)
    pages = [(path, *load(path)) for path in sources]
    lessons = []
    for index, (path, meta, body) in enumerate(pages):
        name = path.stem + ".html"
        nav = []
        if index:
            nav.append('<a href="%s">← %s</a>' % (pages[index - 1][0].stem + ".html", pages[index - 1][1]["title"]))
        if index + 1 < len(pages):
            nav.append('<a href="%s">%s →</a>' % (pages[index + 1][0].stem + ".html", pages[index + 1][1]["title"]))
        (OUT / name).write_text(PAGE.format(
            num=path.name[:4], part=html.escape(meta["part"]), title=html.escape(meta["title"]),
            lede=html.escape(meta["lede"]), body=blocks(body), nav=" · ".join(nav)), encoding="utf-8")
        lessons.append({"file": "lessons/" + name, "title": meta["title"], "subskill": PART_TO_ID[meta["part"]]})
        print("built lessons/" + name)

    if sync_state:
        state_path = ROOT / "state.js"
        state = json.loads(state_path.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
        state["lessons"] = lessons
        state["subskills"] = [
            {"id": pid, "name": name, "level": 0, "target": 4, "note": note}
            for pid, name, _, note in PARTS if any(l["subskill"] == pid for l in lessons)]
        if state.get("focus") not in {s["id"] for s in state["subskills"]}:
            state["focus"] = state["subskills"][0]["id"] if state["subskills"] else None
        state["updated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        state_path.write_text(
            "window.LEARN_STATE = " + json.dumps(state, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")
        print("state.js: %d 页，%d 个子技能" % (len(lessons), len(state["subskills"])))


if __name__ == "__main__":
    main("--state" in sys.argv[1:])
