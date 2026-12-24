# snow-skills

仓库根目录是一个名为 `snow-skills` 的插件，Claude Code 和 Codex 共用 `skills/` 中的全部技能。它分三层：

- **编排入口 `orchestra-auto`**：把一项开发任务分类到唯一的路由，把每一步派给隔离 worktree 里的 worker，自己只做路由、中转提问和验收。需要 [Orca](https://www.onorca.dev/)。
- **流程 `engineering/*` 与 `productivity/*`**：访谈、调研、原型、写规格、拆票、TDD 实施、评审、复盘。`orchestra-auto` 驱动的就是这些 skill；没有 Orca 时它们可以单独手动使用。
- **知识包**：`rag-lifecycle`、`dg-piagent`、`books/*`、`explain`、`learn-socratic`，按需使用，与编排无关。

## 安装

### Claude Code

从当前仓库根目录运行 `claude --plugin-dir .` 可直接加载工作区版本。安装已发布的版本可运行以下命令。

```bash
claude plugin marketplace add 159song/snow-skills
claude plugin install snow-skills@snow-skills
```

或在 Claude Code 内执行 `/plugin marketplace add 159song/snow-skills`。

### Codex CLI

安装 GitHub 已发布版本，然后新开 Codex 会话：

```bash
codex plugin marketplace add 159song/snow-skills
codex plugin add snow-skills@snow-skills
```

测试本地已提交版本时，从仓库根目录导出插件文件到独立目录。Codex 会将本地安装源复制到缓存；保留导出目录供后续刷新。

```bash
mkdir -p ~/.local/share/snow-skills
plugin_src=$(mktemp -d ~/.local/share/snow-skills/local.XXXXXXXX)
git archive HEAD .claude-plugin .codex-plugin skills output-styles hooks README.md LICENSE | tar -x -C "$plugin_src"
codex plugin marketplace add "$plugin_src"
codex plugin add snow-skills@snow-skills
```

输入 `$`，在技能列表中选择 snow-skills 的 explain 并输入主题。两端共用四级菜单。若当前模式无法显示四项单选框，回复 L1 到 L4 即可。

要在 Codex 自动使用 `ste-80`，通过 `/hooks` 查看并信任 snow-skills 的 SessionStart 钩子，再开启新会话。该钩子通过 `sed` 读取插件内的同一份风格正文。技能可以独立于该钩子使用。

## 首次使用

只用单个 skill 时不需要任何准备。要用 `orchestra-auto` 编排时：

1. **安装 Orca**，版本 1.4.277 或更高，并确认 `orca --version` 能运行。没有 Orca 时，`orchestra-auto` 只说一句「未检测到 Orca，本次不走编排」，然后按普通方式完成任务；版本偏低时提醒一次并继续。
2. **在目标仓库里运行一次 `/snow-skills:setup-snow-skills`**。它配置 issue tracker、triage 标签和领域文档的位置，工程类 skill 依赖这些配置。目标仓库还要登记在 Orca 里（`orca repo add --path <路径>`），否则派不出 worker。
3. **（可选）指定 worker 用哪个 agent**。有三种方式，优先级从高到低：

   - **单次指定**：在请求里直接说，例如「用 codex 跑：给登录接口加限流」。只对这一次编排生效。
   - **设默认值**：用环境变量，规划类和实施类可以分开设。

     ```bash
     export ORCHESTRA_AGENT_PLAN=claude   # 调研、设计、写规格、拆票等规划类任务
     export ORCHESTRA_AGENT_IMPL=codex    # 实施类任务
     ```

   - **都不设**：每次编排开始前问你一次，Orca 的默认 agent 排在第一个。

   取值必须是 Orca 里已启用的 agent。指定了 agent 时，Orca 不需要设置默认 agent。

之后直接描述任务即可，例如「给登录接口加限流」。`orchestra-auto` 会自动触发，先告诉你进入了哪条路由，再派 worker。不确定该用哪个 skill 时，运行 `/snow-skills:ask-snow`。

`orchestra-auto` 始终使用本插件自带的流程 skill，不使用 `~/.claude/skills` 或 `~/.agents/skills` 里的同名 skill。

## 默认输出风格

启用插件后，Claude Code 自动使用 `ste-80`，覆盖当前选择的输出风格。日常回答默认使用中文，审查和排障优先给出结论与证据。头脑风暴、产品命名和架构备选探索先展开不同方向，要求选型时再给建议。需要展开时可以直接说“详细解释”。原有的 Claude Code 工程指令继续生效。

在 Claude Code 中想理解某个问题时，输入 `/snow-skills:explain 为什么重试会导致重复下单？`。在支持的界面中先弹出单选框，选择 L1 简明文本、L2 静态图解、L3 交互 HTML 或 L4 讲解动画后再开始。

## 安全 hook

插件自带一个 `PreToolUse` hook（`hooks/hooks.json` → `hooks/guard-merge-push.sh`），只对 Claude Code 生效：

- 遇到以下命令时弹出权限确认，即使在 bypass 模式下也会弹：`gh pr merge`、`gh api …/pulls/<n>/merge`、推送到 `main`/`master`（显式写出分支、`HEAD:main`、`--all`/`--mirror`，或者当前在 main 上直接 `git push`）。
- 其他命令直接放行。推送 feature 分支不受影响。
- 依赖 `jq`。输入无法解析时选择确认而不是放行。
- 关闭方法：设置环境变量 `SNOW_GUARD_MERGE_PUSH=0`。

只写在 CLAUDE.md 里的「合并和推送先等人批准」在 bypass 模式下没有任何约束力，这个 hook 让它真正生效。

## 用 learn-socratic 学习

### 开发收尾和次日复习（0.4.0）

| 你想做什么 | Claude Code | Codex |
|---|---|---|
| 先讲一遍，不写文件 | `/snow-skills:learn-socratic 复述刚才的实现` | 输入 `$` 选 snow-skills 的 learn-socratic，输入「复述刚才的实现」 |
| 复述并保存一道题 | `/snow-skills:learn-socratic 复述刚才的修复，加入复习` | 同一技能输入「复述刚才的修复，加入复习」 |
| 开工前复习 | `/snow-skills:learn-socratic 今日复习` | 同一技能输入「今日复习」 |

收尾时用交付证据挑一个技术判断。你先讲，导师核对实现、追问一个缺口，让你重讲或换个条件验证。短练不要求 Orca，不做整课摸底，也不开网页。默认只在对话中进行。说「加入复习」并完成首次作答后，才写入个人复习目录。建议每天只选一个关键决策。

次日换个对话说「今日复习」。每次只出一题，答后核对，默认最多 3 题或 5 分钟。按时独立通过会在第 1、3、7、14、30 天复习，之后每 30 天维护。需提示或有遗漏就次日重试。首次保存、一次口头答对都不会直接判为独立掌握。手动触发，不发送定时通知。

持久复习使用 Python 3.10+ 标准库，支持 Linux、macOS 和 WSL。两端默认读写同机的 `~/snow-learning/learning/<主题>/state.js`。可选配置如下，让两个客户端继承相同设置。

```bash
export LEARN_SOCRATIC_ROOT="$HOME/snow-learning/learning"
export LEARN_SOCRATIC_TZ=Asia/Shanghai
# 需要时选入已有课程，保留原位置，答题会写回原目录
# export LEARN_SOCRATIC_EXTRA_ROOTS="$HOME/project-a/learning:$HOME/project-b/learning"
```

只有显式加入的子技能会进入日期队列。旧主题无需迁移。不同设备或独立云环境不会自动同步。目录不可写时只保留对话进度。记录中避免放私有源码和敏感信息。详见[费曼复述](skills/productivity/learn-socratic/FEYNMAN.md)和[复习命令](skills/productivity/learn-socratic/REVIEW.md)。

### 原有课程模式

说「教我 X」「考考我 X」时，`learn-socratic` 用简单模式：一次问一个问题，一切都在对话里，不创建文件。

要保存进度并在浏览器里看，用完整模式：

```
/snow-skills:learn-socratic 完整 Rust 所有权
```

说「系统地学 X」「建个学习工作区」，或者在简单模式中途说「升级为完整模式」，效果相同。完整模式在当前目录建 `learning/<主题>/`，里面有进度面板、讲解页和速查页，并启动一个网页服务。下次在同一目录说「继续学习」即可接着学。提问和回答始终在对话里，页面只读，每 2 秒自动更新。

网页服务的默认行为，使用前请了解：

- 绑定 `0.0.0.0`，端口从 8765 起取第一个空闲的。从别的网络访问时，还需要在防火墙或云安全组里放行这个端口。
- **没有登录。** 能连到这个端口的人都能读 `learning/` 下的全部文件，包括学习目的和答题记录。
- 设 `LEARN_SOCRATIC_BIND=127.0.0.1` 只允许本机访问；设 `LEARN_SOCRATIC_PORT` 指定端口。
- 服务在会话结束后继续运行。说「停止学习服务」关掉它。

完整模式需要 `python3`（3.10 或更高），不需要安装其他东西。

## 收录内容

| Skill | 来源 | 说明 |
|---|---|---|
| `orchestra-auto` | whutlichao/orchestra-auto 的中文包（已改名，独立演进） | 编排入口：17 条路由（R0–R16）、隔离 worktree 里的 worker、派前预检、验收门禁、台账与进度看板。需要 Orca |
| `explain` | 原创 | 手动调用，从四种形式中选择本次讲解的级别 |
| `rag-lifecycle` | rag-architect + rag-skills 合并重排，融入《生产级 RAG 系统》 | RAG 全生命周期：需求分析、选型设计、构建、生产化运维：3 个确定性 Python 工具 + 43 篇指南 + 15 章生产检查清单 |
| `dg-piagent` | 源自 buchidonggua/dg-ai-notes，已独立演进 | pi-agent / @earendil-works/pi-coding-agent SDK 开发：创建 agent、自定义工具、企业内网接口接入评估等 |
| `engineering/*`（20 个） | 源自 mattpocock/skills（翻译），已独立演进 | TDD、代码评审、领域建模、诊断 bug、spec/工单流等工程方法论；`ask-snow` 是路由器，`setup-snow-skills` 做仓库级配置 |
| `productivity/*`（6 个） | 源自 mattpocock/skills（翻译），已独立演进 | grilling 追问、交接、问卷、写作等生产力 skill |
| `productivity/learn-socratic` | janestreet/agent_skills 的 `socratic-tutor`（翻译收录，已改名），完整模式为原创并吸收了 mattpocock 的 `teach` | 苏格拉底式辅导：费曼复述、跨主题到期复习、摸底定级、0–5 级技能图、一次只问一个问题、间隔复习、结业考核。简单模式只在对话里进行；完整模式建工作区、进度面板和讲解页，见[上文](#用-learn-socratic-学习) |
| `productivity/i-have-adhd` | ayghri/i-have-adhd（翻译收录，只收核心 skill） | 手动开启的输出规则：第一行给下一步动作、多步编号、每轮重述状态、不跑题 |
| `books/*`（14 个） | 源自 ciembor/agent-rules-books，已独立演进 | 手动调用（`/snow-skills:<书名>`）。14 本经典软件工程书提炼的规则集（mini/nano/full 三档）：整洁代码、整洁架构、DDD 三部曲、重构、DDIA、PoEAA、发布！、程序员修炼之道等 |

## 结构

```
.claude-plugin/     # 共享 marketplace 和 Claude Code 清单
.codex-plugin/      # Codex 插件清单与启动钩子
.github/workflows/  # CI：Linux 与 macOS 上运行 tests/
docs/orchestra-auto/design/  # orchestra-auto 的设计文档
output-styles/      # 两端共用的表达规则
hooks/              # Claude Code hook：合并 PR / 推送 main 前要人确认
tests/              # orchestra-auto 脚本与 learn-socratic 完整模式的测试（只用标准库）
skills/
  orchestra-auto/   # 编排入口（SKILL.md + references/ + scripts/ + evals/）
  rag-lifecycle/    # RAG 全生命周期 skill（SKILL.md + 工具 + guides/ + 生产检查清单）
  dg-piagent/
  explain/          # 四级讲解
  engineering/      # 工程流程类（源自 mattpocock/skills）
  productivity/     # 生产力类（mattpocock、learn-socratic、i-have-adhd）
  books/            # agent-rules-books 经典书籍规则集（14 本，mini/nano/full 三档）
```

## 来源与致谢

- **rag-architect / rag-skills**：RAG 专题指南合集（MIT），其指南经翻译合并进入 `rag-lifecycle`，并按《生产级 RAG 系统——从架构到 Python 实现》的 15 章生命周期重新组织，新增数据模型、可验证引用、安全威胁模型、可观测性与生产检查清单
- **whutlichao/orchestra-auto**：`orchestra-auto` 源自其中文包 `orchestra-auto-zh`（MIT，提交 `53da6c4`），连同测试和五份设计文档；路径解析、入口检查和 agent 选择已按本插件改写
- **mattpocock/skills**：Matt Pocock 的工程方法论 skill（MIT，翻译收录稳定集）；`ask-matt`、`setup-matt-pocock-skills` 已改名为 `ask-snow`、`setup-snow-skills`；其 `teach` 已并入 `learn-socratic` 的完整模式，不再单独收录
- **buchidonggua/dg-ai-notes**：`dg-piagent` 源自其 `skills/dg-piagent`（MIT）；其 references 内含 Pi-Agent 教程的 Python 改写版与 `earendil-works/pi`（MIT）SDK 文档摘编
- **ciembor/agent-rules-books**：`books/*` 源自其 14 本书规则集（MIT，v0.6）；规则正文（mini/nano/full）保持英文原文，`SKILL.md` 入口重写为中文 description 以统一触发体验。规则为社区提炼、非原书替代品
- **janestreet/agent_skills**：`learn-socratic` 的提问与评估规则译自其 `socratic-tutor`（MIT）
- **ayghri/i-have-adhd**：`i-have-adhd` 译自其 `skills/i-have-adhd/SKILL.md`（MIT）；上游的常驻钩子、评测与多工具安装适配未收录

本仓库的全部内容从现在起独立演进，不再与任何上游同步；上面只记录出处。详见 `LICENSE` 中的版权声明。

## 发布

开发在私有仓库 `zxsong111/snow-skills` 进行。main 每次有新提交，`.github/workflows/mirror.yml` 会把它快进推送到公开仓库 `159song/snow-skills`，上面的安装命令装到的就是那里的内容。推送从不强制：公开仓库的 main 如果多出了这边没有的提交，镜像任务会失败，需要人来处理。

## License

MIT（含上游版权声明，见 `LICENSE`）。
