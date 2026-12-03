---
part: 流程 skill 的系统设计
title: 配置只写一次：setup-snow-skills 和它身后那份看不见的契约
lede: 六个 skill 都知道 issue tracker 在哪，却没有任何一个 skill 的正文里写着那个路径。配置是怎么送到它们手里的，是这一组 skill 里最不显眼、也最容易出问题的设计。
---

> [!KEY] setup-snow-skills 把配置写成「常驻的一行指针 + 外置的一份适配器文档」。skill 只说抽象动词，文档负责把动词翻译成命令，同一份 skill 因此能跑在 GitHub、GitLab 和本地文件三种 tracker 上。

## 机制：setup 写了哪两样东西

`setup-snow-skills` 开头自述是「提示词驱动，不是确定性脚本。先探索，呈现发现，与用户确认，然后再写」。它的流程有四步：

1. **探索。** 读 `git remote`、根目录的 CLAUDE.md 和 AGENTS.md、GLOSSARY.md、`docs/adr/`、`.scratch/`，以及 monorepo 信号。能靠探索定论的小节直接跳过：没装 triage 就不问标签，不是 monorepo 就不问布局。
2. **逐节提问。** 一节一个问题，每个问题都先给推荐答案，你回一个词就能接受。
3. **给草稿。** 把要写进每个文件的内容先给你改。
4. **写入。** 只编辑已经存在的那一个文件：有 CLAUDE.md 就改它，否则改 AGENTS.md，都没有就问你要建哪个。文件里已经有 `## Agent skills` 块时就地更新，不追加第二份。

它最终留下的是两类文件。第一类是写进 CLAUDE.md 或 AGENTS.md 的一个块，每个小节只有一句话加一个指针：

```markdown
## Agent skills

### Issue tracker

Issue 存放在 GitHub Issues（acme/api），用 gh。见 `docs/agents/issue-tracker.md`。

### Triage labels

沿用五个默认角色标签。见 `docs/agents/triage-labels.md`。

### Domain docs

single-context。见 `docs/agents/domain.md`。
```

第二类是 `docs/agents/` 下的三份文档，它们才是配置的正文。

## 关键决定：skill 说动词，文档给命令

to-tickets 的正文只说「把 ticket 发布到已配置的 tracker」，不说 `gh issue create`。翻译工作在 `docs/agents/issue-tracker.md` 里完成。以本地 tracker 的种子文档为例，它就是一张「skill 说 X，你做 Y」的对照表：

| skill 说的抽象动词 | 本地 tracker 文档给的命令或路径 |
|---|---|
| 发布到 issue tracker | 在 `.scratch/<feature-slug>/` 下新建文件 |
| 取回相关 ticket | 读取被引用路径上的文件 |
| 寻路操作：地图 | `.scratch/<effort>/map.md` |
| 寻路操作：认领 | 设 `Status: claimed` 并保存，然后才开始任何工作 |
| 寻路操作：前沿 | 扫描 `.scratch/<effort>/issues/`，找未关闭、未阻塞且未被认领的文件 |

GitHub 的种子文档做同样的翻译，只是右边换成 `gh issue create`、`gh issue view` 这类命令。setup-snow-skills 目录里因此有四个种子文件：`issue-tracker-github.md`、`issue-tracker-gitlab.md`、`issue-tracker-local.md`，以及一个「其他 tracker」的口子，由你用一段话描述，它从零写。

> [!NOTE] 为什么这样设计：这相当于把 ports & adapters 用在了提示词上。skill 是深模块，tracker 文档是 adapter（这一句是我的推断，文件里没有明说）。好处是 to-tickets、to-spec、wayfinder、triage 都不必关心你用的是哪种 tracker。

## 消费方怎么拿到配置

六个 skill 用的是同一句话：「issue tracker（和 triage 标签词汇表）应该已经提供给你了。如果没有，让用户运行 `/setup-snow-skills`」。这句话出现在 to-spec、to-tickets、implement-spec、code-review、wayfinder、triage 里。

我对 `skills/engineering` 和 `skills/productivity` 做了全文搜索：**除了 setup-snow-skills 自己，没有任何流程 skill 写出 `docs/agents/` 这个路径。** 也就是说，真正把配置送进上下文的是 CLAUDE.md 里那个常驻加载的块。agent 读到「见 docs/agents/issue-tracker.md」这句指针，才会去打开那份文档。

这正是 writing-for-agents 里「上下文指针」的做法：常驻的只有一行，正文放在指针后面，需要时才加载。

## 第三份文档：领域文档的消费规则

`docs/agents/domain.md` 规定其他 skill 探索代码之前要做的事，它本身也体现了几条设计取舍：

- **文件不存在时静默继续。** 原文是「不要标记它们的缺失；不要预先建议创建」。GLOSSARY 和 ADR 由 domain-modeling 在术语或决策真正敲定时才惰性创建，避免出现一份空壳词汇表。
- **产出必须用词汇表的词。** issue 标题、测试名、重构提案都要用 GLOSSARY.md 里定义的术语，不漂移到 `_Avoid_` 列出的同义词。
- **与 ADR 冲突要明说。** 文档给了固定句式：「与 ADR-0007（事件溯源订单）矛盾，但值得重启讨论，因为……」，禁止静默覆盖。

> [!PITFALL] 代价：契约是隐式的。全靠 CLAUDE.md 那个块被加载。块缺失或被人精简掉时，其他 skill 只能从「没有提供」这个模糊状态退回去，要求你重跑 setup。orchestra-auto 因此另写了 `init-check.py`，在派活前显式检查目标仓库「含 `## Agent skills`、两份文件非空」。

## 两个已经被核实的不一致

- **wayfinder 的兜底和别人不同。** 其他 skill 发现没有 tracker 时让你运行 setup，wayfinder 却写着「如果没有提供 tracker，默认用本地 markdown tracker」。
- **本地 Status 行身兼两职。** 普通 issue 的 `Status:` 行记的是 triage 角色（`ready-for-agent` 等），wayfinder 票的 `Status:` 行记的是 `claimed` 或 `resolved`，to-tickets 的本地票模板又把 `Status:` 写成加粗。三种写法共用一个字段名。

## 来源

1. [eng/setup-snow-skills/SKILL.md：流程与写入规则](eng/setup-snow-skills/SKILL.md)
2. [eng/setup-snow-skills/issue-tracker-local.md](eng/setup-snow-skills/issue-tracker-local.md)
3. [eng/setup-snow-skills/domain.md](eng/setup-snow-skills/domain.md)
4. [eng/to-tickets/SKILL.md 第 11 行、eng/wayfinder/SKILL.md 第 25 行：消费方的原话](eng/to-tickets/SKILL.md)
5. [oa/references/routing-and-chains.md：init-check.py 检查的内容](oa/references/routing-and-chains.md)
