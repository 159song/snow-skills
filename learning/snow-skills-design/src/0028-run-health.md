---
part: orchestra-auto · 后半
title: 运行健康：五个状态、十一个信号，以及「不知道」这个状态
lede: 一个 Run 现在是正常、卡住了，还是根本没人盯着？改造前，这个问题靠一个退出码回答，而且正常和致命错误返回的是同一个值。现在它是一台状态机，证据缺席本身就是一个状态。
---

> [!KEY] 健康有五种状态：健康、降级、阻塞、失联、未知。每个信号都按新鲜度评估，缺席的信号记为未知，永远不记为健康。状态本身不授权任何动作，只给出下一步该做什么。

## 五个状态和各自的下一步

| 状态 | 含义 | 下一步 |
|---|---|---|
| healthy | 所有期望的信号都在有效期内，没有需要处理的待办 | 无 |
| degraded | 非关键的信号陈旧、监视被关、看板不可用、一次空等待 | 可以继续，记录原因 |
| blocked | 在等一个人或协调者的决定：单向门、升级事项、审批、队头阻塞的消息 | 记一条待办，不自动推进 |
| lost | 有正面的证据表明 agent 已经退出而没有发出 worker_done | 是否重试，由协调者在人的边界内决定 |
| unknown | 证据缺席：从未观测到、超过有效期没有正面证据、存活无法核实 | 取证 |

代码里的状态次序是健康、降级、未知、阻塞、失联，严重程度依次上升；多个信号各自给出结论时，最严重的那个胜出。动作另有自己的一张优先表，最具体的一个胜出。

## 十一个信号

每个信号都有自己的来源和有效期，有效期都可以通过配置覆盖。默认值写在 health.py 的一张表里：

| 信号 | 看什么 | 默认窗口 |
|---|---|---|
| heartbeat | worker 的心跳 | 前奏节奏的两倍再加 60 秒宽限；节奏未知就不评估 |
| inbox、unacked、waiter_slot | 旧收件器模式下的三个信号：收件阶段、未确认的批次、等待槽 | 收件阶段 15 分钟 |
| worker_list、worker_show | Orca 报告的 worker 列表和单个 worker 的详情 | 观测 5 分钟内算新鲜 |
| turnStart | 是否观测到 worker 真正开工 | 派发后 120 秒的观测窗口，600 秒仍未证实就升级 |
| progress | 看板投影的新鲜度 | 300 秒；陈旧只记缺口，不参与评级 |
| last_effective_progress | 距上一次有效进展过了几轮。心跳不算进展 | 连续 3 轮无进展记为降级 |
| reclaimable | 可以回收的终端 | 600 秒 |
| nested_roster | 长程实施里嵌套的 implementer 名单 | 首次报告时 |

代码把这份表写得很直白：每一行都会被评估，缺席的行记为 unknown 并带上自己的证据，永远不是 healthy。native 模式下必须有 worker_list、worker_show、turnStart、last_effective_progress、reclaimable 这五个信号。

几处细节各自回应一起事故或一条推测：

- **心跳的阈值不写死。** 用 worker 实际前奏的节奏推算；前奏里没有节奏，就记 unknown，不伪造一个阈值。
- **关掉监视是允许的**，但健康会记为降级，原因是 watch_disabled，并且要求定期轮询 worker 列表作为替代。
- **心跳不等于进展。** 连续三轮只有心跳、没有产物、提交或阶段的变化，就是降级。这回应的是推测 P3。
- **字段缺失记 unknown，不记健康。**

## 状态怎么转移

| 转移 | 由谁授权 |
|---|---|
| 健康与降级之间互换 | 规则自动 |
| 任何状态到阻塞 | 有待决策的事项，记一条 decision 或 pending |
| 阻塞回到健康 | 人或协调者 |
| 任何状态到未知 | 规则自动：证据缺席、超时、无法核实 |
| 未知到失联 | 规则，但要有正面的终止证据 |
| 失联到重试 | 协调者的显式决策 |

设计文档特意注明：释放 worker 不是健康状态的转移，而是结算之后的动作。健康状态本身不授权释放。

## 实际评估两次

第一次的信号是：worker 在运行，观测到了 turnStart，但连续三轮没有有效进展，只有心跳；监视被关。评估结果：

```json
{"state": "degraded", "next_action": "poll_worker_list",
 "reasons": [{"signal": "last_effective_progress", "state": "degraded", "reason": "no_effective_progress"},
             {"signal": "watch", "state": "degraded", "reason": "watch_disabled"}]}
```

第二次只改了一处：worker 的详情显示它已经退出，而且没有 worker_done。评估结果：

```json
{"state": "lost", "next_action": "coordinator_retry_decision"}
```

第一次的结果写进了台账，是一条 `kind: health` 的记录，带一个确定的记录号；同样的记录重放不会再写一条。

> [!PITFALL] 我核实到的一处文档与命令不符：SKILL.md 和 recovery-and-health.md 都让协调者在没有进展时运行 `health.py collect --run-id <Run> --evaluate --compact`。但 collect 这个子命令没有 `--evaluate` 选项，实际运行会报「unrecognized arguments: --evaluate」并以退出码 2 结束。能跑通的写法是分两步：先 `collect --compact`，再 `evaluate --signals <文件>`。按文档照抄，这条排障命令会直接失败。

## 来源

1. [oa/scripts/health.py：信号表、状态、默认配置](oa/scripts/health.py)
2. [docs/orchestra-auto/design/orchestration-stability.md：5.4 运行健康检查](docs/orchestra-auto/design/orchestration-stability.md)
3. [oa/references/recovery-and-health.md](oa/references/recovery-and-health.md)
4. [oa/SKILL.md：阶段 3 第 4 步](oa/SKILL.md)
