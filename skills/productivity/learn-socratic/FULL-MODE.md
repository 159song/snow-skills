# 完整模式

完整模式在 [SKILL.md](./SKILL.md) 的规则之上增加三样东西：一个保存进度的工作区、一个用户能在浏览器里看的进度面板、需要时写成网页的讲解。提问、回答、追问仍然只在对话里进行，页面是只读的。

下面只写和 SKILL.md 不同的地方。提问方式、评估标准、结业条件以 SKILL.md 为准。

## 工作区

工作区在运行本 skill 时所在目录的 `learning/<主题目录>/` 下，一个主题一个目录：

    learning/
      index.html              主题列表（脚本生成）
      .server.json            服务的端口和进程号（脚本管理）
      rust-ownership/
        index.html            进度面板（skill 发布，不要改）
        state.js              进度的唯一来源，你只改写这一个文件来更新面板
        MISSION.md            用户为什么学
        RESOURCES.md          查到的可信来源
        lessons/              讲解页，0001-<名字>.html 依次编号
        reference/            速查页，<子技能 id>.html
        assets/               learn.css、dashboard.js（skill 发布，不要改）；你新增的可复用组件也放这里

主题目录名用简短的小写英文加连字符（`rust-ownership`、`sql-window-functions`）。它会出现在网址里，用户可能要在手机上输入。主题的中文名写在 `state.js` 的 `topic` 里。

## 脚本

工作区和服务都通过一个脚本操作。它在本 skill 目录的 `scripts/workspace.py`，在包含 `learning/` 的目录里运行：

    python3 <本 skill 所在目录>/scripts/workspace.py <子命令>

| 子命令 | 作用 |
| --- | --- |
| `init <主题目录> --title "<主题名>"` | 新建工作区；已存在时只刷新 skill 发布的三个文件，不动进度 |
| `snapshot <主题目录>` | 读取版本和完整状态 |
| `save <主题目录> <版本>` | 从标准输入校验并保存状态 |
| `check <主题目录>` | 校验 `state.js` 和已登记的页面，逐条列出错误 |
| `serve` | 启动网页服务；已在运行就复用。输出地址 |
| `status` | 服务是否在运行 |
| `stop` | 停止服务 |

不要自己拼命令去启动服务、找端口或写 `.server.json`，这些都由脚本做。

## 开始一个新主题

1. 运行 `init`。输出里有 `note:` 时，把那一句原样告诉用户一次。
2. 运行 `serve`，然后按[服务](#服务)一节把地址告诉用户。
3. 只问一个问题：为什么学这个，学会之后具体想做到什么。回答含糊就追问一次，要一个看得见的结果（「两周内能独立改团队的 Rust 服务」好过「想了解 Rust」）。
4. 按 `MISSION.md` 里的小标题把回答写进去，全文不超过一屏。把其中一句话的目的写进 `state.js` 的 `mission`。
5. 立刻开始摸底（SKILL.md「开场」）。这时不要查资料，也不要写讲解页。
6. 摸底结束后，把子技能和起始等级写进 `state.js`，`status` 改为 `learning`，`focus` 指向要开始的子技能。

## 恢复上次的学习

1. 先按 [REVIEW.md](./REVIEW.md) 运行 `review.py --root learning next --topic <主题目录>`，用实际工作区替换 learning。若有到期题，先只出这一题，作答后再读依据并按该文件记录一次，全程沿用同一个 --root。不要把同一次作答再追加到课程记录。然后读最新的 `state.js` 和 `MISSION.md`。
2. 运行 `init <主题目录>`（刷新面板文件）和 `serve`，把地址告诉用户。
3. 若本轮还没做过到期题，第一个问题是一次间隔复习：从已经学过的子技能里挑一个，不给提示地重考。然后回到 `focus` 指向的子技能，接着 `records` 里最近暴露出的误解和子技能的 `note` 往下问。

## state.js

面板每 2 秒重新读取这个文件。你改写它，用户的页面就跟着变，不需要刷新。

文件是一条赋值语句，等号右边必须是严格的 JSON：

```js
window.LEARN_STATE = {
  "schema": 1,
  "topic": "Rust 所有权",
  "mission": "两周内能独立读懂并修改团队的 Rust 服务代码。",
  "status": "learning",
  "target_level": 4,
  "updated_at": "2026-12-02T05:30:00Z",
  "focus": "borrowing",
  "subskills": [
    {"id": "borrowing", "name": "借用规则", "level": 2, "target": 4,
     "note": "把「可变借用期间不能读」理解成了运行时加锁。"}
  ],
  "records": [
    {"at": "2026-12-02T05:28:00Z", "subskill": "borrowing",
     "question": "同时持有一个 &mut 和一个 & 会发生什么？",
     "verdict": "partial", "misconception": "认为是运行时报错", "unprompted": false}
  ],
  "lessons": [
    {"file": "lessons/0001-one-mutable-borrow.html", "title": "同一时刻只能有一个可变借用", "subskill": "borrowing"}
  ],
  "references": [
    {"file": "reference/borrowing.html", "title": "借用规则速查", "subskill": "borrowing"}
  ],
  "notes": ["偏好先看代码再听解释。"]
};
```

字段说明：

- `status`：`diagnosing`（摸底中）、`learning`、`graduated`（已通过综合考核）。
- `target_level`：整个主题的目标等级，默认 4。每个子技能的 `target` 默认取它，用户可以单独调。
- `subskills[].id`：小写英文加连字符。速查页的文件名用它。
- `subskills[].note`：这个子技能当前的误解或下一步，一两句。恢复学习时靠它接上。
- 子技能可带 `review` 对象，由 [REVIEW.md](./REVIEW.md) 中的脚本维护。已有工作区无需迁移。用户明确要把课程中的子技能加入复习时，用相同工作区、主题及子技能 ID，选择尚未入库的一次复述提交。
- `records`：每评估完一个回答追加一条，最新的在最后。`question` 写问题的一句话摘要，不抄用户的回答。`verdict` 取 `correct`、`partial`、`wrong`。`unprompted` 表示这是不是一次无提示回忆。最多保留 50 条：超出时删掉最早的，把其中仍然有用的信息并进对应子技能的 `note`。
- `notes`：用户对教学方式的偏好，以及其他下次会话要记得的事。

什么时候改写：

- 每评估完一个回答：追加一条 `records`，更新 `updated_at`。
- 等级变化、换了重点子技能、新增了页面：改对应字段。
- 学习目的变了：先和用户确认，再改 `MISSION.md` 和 `mission`。

怎么改写：

1. 用 `date -u +%Y-%m-%dT%H:%M:%SZ` 取当前时间，写进 `updated_at` 和新记录的 `at`。不要凭印象写时间：面板用它判断会话是否还在进行。
2. 所有状态写入都用同一工作区的 `snapshot <主题目录>` 取 revision 和 state，只对 state 做本次变更，保留未知字段与 review。用 `save <主题目录> <revision>` 从标准输入传入完整 state 的 JSON（不含赋值前缀）。它锁定主题并校验后原子替换。版本冲突时重读合并，不能直接覆盖文件。
3. 运行 `check <主题目录>`。有 `error:` 就马上改到通过为止。文件无效期间，用户的面板停在上一次的内容并显示一条报错。

完整模式下，对话里不再每次等级变化都画 ASCII 技能图：面板上有。等级变化时在对话里说一句（「借用规则 2 → 3」）即可；用户说「看进度」时照常画，并附上面板地址。

## 讲解页

SKILL.md 规定了什么时候可以直接讲解：用户连续 2–3 次没答上来，或者要引入他们确实推不出来的新内容。完整模式下，这种讲解写成一个网页，对话里只留要点。

第一次要写讲解页之前，先查资料：找这个主题的一手来源和公认的权威材料，把选中的记进 `RESOURCES.md`，每条注明它讲什么、什么时候用。之后的讲解页优先从这里取材，不够再查。讲解内容以查到的来源为准，不要只凭记忆。

每一页的规则：

- 只讲一个子技能的一个点，一两屏能看完。
- 文件名 `lessons/0001-<小写英文加连字符>.html`，编号依次递增。
- 必须引用 `../assets/learn.css`，用下面的骨架和已有组件。这样所有页面看起来是同一门课，在手机上也能看。
- 结尾有「来源」一节，链接到支撑本页说法的材料。
- 不放带答案的自测题。考查在对话里做；页面里有答案，就没法知道用户是不是真的会了。
- 写之前先看 `assets/` 里有什么。第二页会重复用到的东西（一段图示脚本、一组样式）写成 `assets/` 里的新文件再引用，不要内联；不要改 `learn.css` 和 `dashboard.js`，`init` 会覆盖它们。

骨架：

```html
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>同一时刻只能有一个可变借用</title>
<link rel="stylesheet" href="../assets/learn.css">
</head>
<body class="page lesson">
<nav class="crumbs"><a href="../">← 进度面板</a></nav>
<header>
  <p class="kicker">讲解 0001 · 借用规则</p>
  <h1>同一时刻只能有一个可变借用</h1>
  <p class="lede">一两句话说出结论。</p>
</header>
<main>
  <p class="key-point">最重要的那一条规则。</p>
  <h2>小标题</h2>
  <p>正文。</p>
  <aside class="callout pitfall"><p>常见误解。</p></aside>
  <section class="sources">
    <h2>来源</h2>
    <ol><li><a href="https://example.com">来源的名称和章节</a></li></ol>
  </section>
</main>
<footer class="page-foot">看完回到对话。我会换一个角度再问你一次。</footer>
</body>
</html>
```

`learn.css` 提供的组件：

| 写法 | 用途 |
| --- | --- |
| `<p class="key-point">` | 一句话结论 |
| `<aside class="callout">`、`<aside class="callout pitfall">` | 旁注；常见误解 |
| `<pre><code>` | 代码。`<`、`>`、`&` 要转义 |
| `<div class="table-scroll"><table>` | 表格，窄屏可横向滚动 |
| `<figure>` 加 `<figcaption>` | 图（内联 SVG 或图片）和图注 |
| `<section class="sources">` | 来源列表 |
| `<div class="cheatsheet">`，里面每个 `<section>` 一张卡片 | 速查页的卡片网格 |

写完之后：

1. 在 `state.js` 的 `lessons` 里登记这一页，运行 `check`。
2. 在对话里用两三句话说出要点，给出这一页的地址。
3. 等用户说看完了，换一个角度在对话里重新考同一个点。这次回答不算无提示回忆。

## 速查页

一个子技能达到目标等级时，把它压缩成一页速查：`reference/<子技能 id>.html`，`<body class="page reference">`，其余和讲解页的骨架相同。内容是用户以后回来查的东西：规则、语法、步骤、术语表，不是讲解的重复。在 `state.js` 的 `references` 里登记，运行 `check`，在对话里给出地址。

## 服务

`serve` 的输出是一行一个字段。处理方式：

- `status: started` 或 `reused`：把 `topic:` 那一行里当前主题的地址告诉用户。有 `network:` 时也给出，它是本机的网卡地址；用户从别的网络访问时，要把主机换成这台机器的公网地址或域名，端口和路径不变，并且端口要在防火墙或安全组里放行。用户告诉过你公网地址后，记进 `notes`，以后直接给完整地址。
- `exposure:` 那一行在每次会话第一次启动或复用服务时原样告诉用户。这是用户知道页面对外可读的唯一途径，不要省略，也不要改写得更轻。
- `status: failed`：最常见的原因是运行环境的沙箱不允许监听端口（Codex 的默认沙箱就是这样）。环境支持申请在沙箱外运行命令时，申请一次，在沙箱外重新运行 `serve`。不支持或被拒绝时，把 `reason:` 和 `manual:` 两行告诉用户：后者是同一条 `serve` 命令，用户在自己的终端里运行即可。然后照常继续学习，进度仍然写进文件。不要反复重试，也不要换别的办法起服务。
- `note:` 原样转告。

服务在会话结束后继续运行，用户随时可以回来看。只有用户说「停止学习服务」（或同样意思的话）时才运行 `stop`。结业时提醒一次：服务还在运行，说「停止学习服务」可以关掉。

本机有图形界面时，可以试着用 `xdg-open` 或 `open` 打开本机地址；打不开不用报告。

## 从简单模式升级

用户在简单模式中途说「升级为完整模式」时：

1. 运行 `init` 和 `serve`，按[服务](#服务)一节告知地址。
2. 把对话里已有的进度写进 `state.js`：子技能、当前等级、当前重点，以及本次会话里你还看得到的每一次评估（各一条 `records`）。对话很长、早期内容已经看不到时，只写你确实看得到的，并告诉用户记录不完整。
3. 问一句学习目的，写 `MISSION.md` 和 `mission`。
4. 回到升级前正在问的那个问题。不要重新摸底。

## 结业

通过综合考核后：`status` 改为 `graduated`；确认每个子技能都有速查页；在对话里展示最终技能图，总结最薄弱的几处，给出面板地址。
