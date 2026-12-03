---
part: 总览与速查
title: 何时让 orchestra-auto 接管，接管之后会发生什么
lede: orchestra-auto 的 description 写得很强：只要本机能找到 Orca，几乎所有要落盘的任务都会先经过它的路由。所以实际要回答的是三个问题：它在什么条件下接管，接管后按什么顺序走，哪些任务值得交给它。
---

> [!KEY] 本机能找到 Orca，它就接管任何要写文件的任务；找不到，它只说一句「未检测到 Orca，本次不走编排」然后退出，你照常手动使用 skill。纯问答走 R0，不建 Run，也不派 worker。

## 接管的前提

1. **装了 Orca。** 低于 1.4.277 时提醒一次，然后继续。本机是 1.4.262，属于这一档；个别较新的命令可能失败。
2. **目标仓库登记在 Orca 里**，`orca repo add --path <路径>`。否则派不出 worker。
3. **目标仓库里运行过一次 `/snow-skills:setup-snow-skills`。** 派活前有一道初始化检查，见 [20](0020-orchestra-split.html)。
4. **定好 worker 用哪个 agent。** 优先级是：这次请求里点名，环境变量 `ORCHESTRA_AGENT_PLAN` 和 `ORCHESTRA_AGENT_IMPL`，每个 Run 问一次。本机两个环境变量都没设，所以每次编排开始前会先问你。

想在这个会话里不走编排，在请求里直接说。SKILL.md 没有写显式的关闭开关；按入口检查的逻辑推断，把 `ORCA_CLI_COMMAND` 指向一个不存在的命令，它会判定为没有 Orca。这一条是推断，没有规则保证。

## 接管后的四个阶段

| 阶段 | 协调者做什么 | 设计见 |
|---|---|---|
| 1 路由 | 把请求归到唯一一条分支，并在做任何动作之前宣告；意图不清时列出 2 到 4 个候选让你选。初始化流程记录，打开进度看板 | [21](0021-routing-gate.html) [22](0022-flow-record.html) |
| 2 预检 | 为这张票写 spec，运行预检，结果先写进台账；不通过就不派 | [23](0023-preflight.html) |
| 3 派发 | 先写意图，再启动 worker，再写结果，然后结束当前这一轮，等 Orca 唤醒。worker 在独立的 worktree 里加载对应的流程 skill | [24](0024-dispatch-comms.html) |
| 4 验收 | 核对门禁产物：实施票要有红变绿的实测和两条轴的审查。你授权过且门禁全绿才合并；只说了开 PR，就停在开着的 PR | [29](0029-acceptance-closeout.html) |

协调者自己不改任何受控产物：源码、ADR、词汇表、spec、issue 都由 worker 写。台账、流程记录和看板文件都在仓库之外。

worker 的问题通过 Orca 的消息通道转回来。决策类的问题，比如产品行为、架构取舍、范围增减，原样交给你定；细节类的问题协调者直接答。每一问一答都记一条审计记录。

## 值不值得交给它

| 适合交给它 | 不划算 |
|---|---|
| 多步任务：访谈、写规格、拆票、实施 | 一行修改，改个配置 |
| 想让另一个 agent 来做，比如让 Codex 实施 | 边看代码边探索、反复试错 |
| 想要隔离的 worktree，主工作区保持干净 | 只是问问题，反正会走 R0 |
| 想要硬性的验收：测试红变绿、双轴审查、合并前留证据 | Orca 不可用，或者仓库还没登记 |
| 长时间运行，或者多张票并行 | 在修改 orchestra-auto 自己，这种情况它不启动 Run |

## 用之前要知道的几处不可靠

这些都核实过，细节在各页和 [38](0038-defects.html)：

- 中文票模板里的阻塞关系，它的检查脚本认不出。
- 流程记录的状态没有明确的写入者，续跑时有重复派活的风险。
- 健康检查有一条文档命令跑不通：`health.py collect` 没有 `--evaluate` 选项。
- 预检里有五项只要有备注就通过。
- 在 Linux 上没有终端句柄时，脚本找的是 `orca-ide` 而不是 `orca`。

## 来源

1. [oa/SKILL.md](oa/SKILL.md)
2. [oa/references/routing-and-chains.md](oa/references/routing-and-chains.md)
3. [README.md：首次使用](README.md)
