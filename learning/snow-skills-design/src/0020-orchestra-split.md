---
part: orchestra-auto · 前半
title: 协调者为什么不动手：分工、入口检查和选哪个 agent
lede: orchestra-auto 把一次任务拆成两个角色：和你对话的协调者，和在隔离 worktree 里干活的 worker。这个分工不是风格偏好，它决定了后面所有的证据、门禁和恢复规则长什么样。
---

> [!KEY] 协调者只做三件事：路由、派活与中转、验收与收尾。源码、ADR、词汇表、spec、issue 这些受控产物，协调者一个字都不能写，全部由 worker 在独立的顶层 worktree 里完成。

## 它从哪来，要解决什么

这个 skill 来自上游 whutlichao/orchestra-auto 的中文包，提交 `065f08c` 收录时脚本与上游逐字节相同，之后只有三个提交改过它：接入插件、写明 agent 的优先顺序、具名 agent 的预检。

它的规格文档列出了旧版的五个问题：直接实施的入口过宽、部分 skill 只有名称没有执行分支、跨 worker 丢失原始决定、wayfinder 的验收阶段混淆、脚本与上游产物不兼容。文档还写了两条要求：「用户不应通过反复提醒才遇到 grill，也不应为了小任务被强制制作整套 spec 和票图」。

## 决策一：协调者和 worker 分开

SKILL.md 的第一条铁律把禁令写得很宽：协调者不能创建或修改任何受控产物，不仅是源码和测试，还包括 `docs/adr/*.md`、`GLOSSARY.md`、spec、票据文件，以及分拣和拆票阶段的 `gh issue create`、`edit`、`close`。协调者也不进入 worker 的 worktree。

worker 的派发参数是固定的两条：`--worktree new-top-level` 和显式的 `--agent`。禁止用 `current` 或嵌套的子 worktree，也禁止用发消息给 bot 的方式代替 worker-start。

- **验收不能变成自己验自己。** 协调者不写产物，所以它核对门禁时核对的是别人的产出。
- **主干保持干净。** worker 运行期间主工作区不被触碰。long-horizon.md 的规则是「未清理嵌套 worktree 或污染 main，保留现场直接打回」。
- 我的推断：失败的派活可以整个丢弃，不需要在主工作区里回滚。

> [!NOTE] 一处已核实的不一致：规格文档写的是「优先在同一规划上下文完成 grill、spec 和拆票……工作阶段不再机械对应一个新 worker」，而且规格自己标注为「待审阅，尚未开始本规格的实施」。发布的 SKILL.md 却要求 R1 到 R16 的所有实质工作都交给 worker。实际生效的是后者，代价是小任务也要付建 worktree 和一问一答往返的开销。

## 决策二：入口检查放在路由之前，三种结果三种处理

每次触发 orchestra-auto，先做两步检查，都在路由之前：

- **找 Orca。** 命令不存在时只说一句「未检测到 Orca，本次不走编排」，然后退出这个 skill，用插件自带的流程 skill 直接完成任务。本次会话不再重复这句。提交 `9ea3a0b` 的说明解释了原因：「Orca 只是编排入口的前置条件，engineering skill 必须在没有 Orca 时也能用」。测试固定了这句话和它的位置。
- **查版本。** 低于 1.4.277 时提醒一次，然后继续编排。

**本机的情况**：Orca 是 1.4.262，属于「提醒后继续」。

> [!PITFALL] 已核实的小偏差：SKILL.md 写的是「未设置时用 orca」，但脚本里 `resolve_orca_cli` 的实际顺序是四步：设了环境变量 `ORCA_CLI_COMMAND` 就用它；设了 `ORCA_DEV_REPO_ROOT` 就用 `orca-dev`；在 Linux 上，且环境里既没有 `ORCA_TERMINAL_HANDLE` 也没有 `ORCA_AGENT_SESSION_ID` 时用 `orca-ide`；最后才是 `orca`。所以同一份脚本，在 Orca 的终端里和在非交互的调用下，找的可能不是同一个命令。

## 决策三：仓库初始化门禁把 unknown 当成一等状态

路由到任何 worker 分支之前，先运行 `init-check.py check --repo <目标仓库>`。它做四项检查，退出码有三种：

| 退出码 | 含义 | 协调者接下来做什么 |
|---|---|---|
| 0 | 已初始化 | 继续 |
| 1 | 未初始化 | 与你确认后，派 worker 运行 setup-snow-skills |
| 2 | 探测本身出错 | 报告错误并核实，不当作未初始化 |

四项检查是：repository、agent-skills（CLAUDE.md 或 AGENTS.md 里有 `## Agent skills` 标题）、docs-agents（`docs/agents/issue-tracker.md` 和 `domain.md` 存在且非空，装了 triage 时还包括 `triage-labels.md`）、tracker（托管仓库能被 `gh repo view` 或 `glab repo view` 读到）。汇总时 fail 优先于 unknown，unknown 优先于 pass。

为什么要分成三种：模块的 docstring 写着，「把探测出错压成未初始化，正是这个模块要防止的错误」。退出码 1 会引导协调者去派一个会写文件的 worker，一旦误判就多出一次不该有的写操作。

第 12 页讲过，流程 skill 的配置契约是隐式的；这个门禁就是 orchestra-auto 给那份契约补上的显式检查。

## 决策四：worker 用哪个 agent，三级优先

| 优先级 | 来源 | 说明 |
|---|---|---|
| 1 | 你在这次请求里点名 | 「用 codex 跑：给登录接口加限流」，只对这一次有效 |
| 2 | 环境变量 | 规划类票读 `ORCHESTRA_AGENT_PLAN`，实施票读 `ORCHESTRA_AGENT_IMPL` |
| 3 | 问一次 | 每个 Run 的首次派活前问你，本 Run 内沿用 |

选定的 agent 同时传给预检和 worker-start。只有在你明确要求不要提问、且三级都没有时，才退回 Orca 的默认 agent。

这条规则来自两次修正。`e963ff4` 补上了「前两者同时存在时听谁的」，对应的测试注释是：「People switch agents per task; a shell default must not pin every run to one agent」。`6b8e571` 来自一次真实验收：在一台没有设置默认 agent 的机器上，即使请求已经点名了 agent，每次派活也要记一条豁免才能通过。修复后，点了名就不再要求 Orca 设有默认 agent。

没有单独的审查 agent 变量，因为 code-review 是实施 worker 自己完成的。

**本机的情况**：两个环境变量都没设，所以每次编排开始前它会先问你。

## 来源

1. [oa/SKILL.md：核心铁律、入口检查](oa/SKILL.md)
2. [oa/scripts/init-check.py](oa/scripts/init-check.py)
3. [oa/scripts/_common.py：resolve_orca_cli](oa/scripts/_common.py)
4. [oa/references/routing-and-chains.md：仓库初始化门禁](oa/references/routing-and-chains.md)
5. [oa/references/preflight-and-spec.md：agent-choice](oa/references/preflight-and-spec.md)
6. [docs/orchestra-auto/design/skill-workflow-spec.md](docs/orchestra-auto/design/skill-workflow-spec.md)
7. 提交 `9ea3a0b`、`e963ff4`、`6b8e571`，见 `git log`
