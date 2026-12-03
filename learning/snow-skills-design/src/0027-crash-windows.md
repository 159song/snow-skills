---
part: orchestra-auto · 后半
title: 崩溃窗口与对账：动到一半崩了，恢复时怎么知道该不该重做
lede: 每个有副作用的动作都可能在中途崩溃。设计把崩溃的位置分成三种窗口，给每一类动作规定了恢复办法，再用一个对账程序把它们落地。下面是在临时目录里实际跑出来的一次对账。
---

> [!KEY] 两个硬规则：动作之前先写意图，结果不确定时先读权威再决定。请求「查不到」不等于「没发生」，只有权威给出正面的缺席证据，才能判定一个动作没有执行。

## 三个窗口

| 窗口 | 崩溃时的状态 | 恢复规则 |
|---|---|---|
| W1 动作前 | 意图已经写下，动作还没执行 | 查请求状态是 absent，并且权威里没有效果，才能执行或放弃 |
| W2 动作后 | 动作已经生效，结果还没记下 | 权威里能看到效果，补记结果，绝不重复执行 |
| W3 两者都不确定 | 可能生效，也可能没有 | 先读权威；有效果就采纳，有正面的缺席证据就视为没执行；权威读不到就标 unknown 并上报，绝不重试 |

F4 和 F5 两起事故就是这三个窗口的来历：中断的动作分不清是已生效还是没跑；应用重启时命令返回不可用，但动作可能已经生效。

## 每类动作的幂等性质

不是所有动作都能安全重做，所以先给每类动作归类：

| 动作 | 类别 | 动作前的键 | 动作后读什么 | 不确定时 |
|---|---|---|---|---|
| 派发 worker | joinable | request_id | 回执的状态、turnStart、dispatch 号 | 查请求；已完成读回执，等待中用同一个键重放，查不到先盘点 |
| 发消息、回复 | joinable | request_id | 消息 id | 同上；绝不因为「没回复」就自动重发 |
| 确认收到 | 可重放 | request_id | 确认的回执 | 用同一个键重放 |
| 释放 worker | 结算后可重放 | request_id | 回执加 worker 详情 | 结果不明先查 worker；没结算绝不释放 |
| 合并 PR | 只读回 | 无 | PR 主机的 MERGED、合并 SHA、祖先关系 | 只读回，永不自动重放 |
| 创建 PR | 先查再建 | head 分支 | PR 号 | 先按 head 分支查，查到就采纳 |
| 关闭票 | 只读回 | 无 | tracker 的读回 | 只读回 |
| 写看板 | 可重放 | event_id | 快照 | 用同一个 id 重试；失败记缺口，不阻断 |

重放只限三类动作：幂等且可验证的，或者已经授权的。合并和关闭票没有幂等键，做两遍就是两遍，所以永远只读回。

## 对账程序做什么

1. 读台账，找出所有还没有对应结果的意图。
2. 对每条意图查请求状态：已完成就读回执、补一条结果；等待中，且动作是 joinable，用同一个键重放；查不到，再去读权威，看有没有效果。
3. 扫描权威这一侧：worker 列表、task 列表、PR 主机、tracker，和台账做左连接。
4. 分成五类：matched（对得上）、orphan_intent（有意图没效果）、orphan_effect（有效果没意图，补一条迟到的结果）、divergent（字段冲突）、unknown（权威读不到）。
5. 自动修复只限三种：补迟到的结果或观测、补缺口、按权威更新投影并标记冲突。重试、释放、合并、关票一律走决策边界。

## 实际跑一遍：三条意图，三个窗口

我先往台账里写了三条派发的意图，然后让假的 Orca 处在三种状态：

- task_a：动作已经执行，但协调者在写结果之前「崩溃」了。这是 W2。
- task_b：只写了意图，动作没有执行。请求查不到，worker 列表里也没有它。这是 W1。
- task_c：查询请求时 Orca 返回不可用。这是 W3。

运行 `ledger.py reconcile --run-id run_demo1 --human`，输出是：

```text
Sources: git=unknown, orca=ok, pr_host=unknown, tracker=unknown
Counts: matched=1, orphan_intent=1, orphan_effect=0, divergent=0, unknown=4
- matched worker-start [W2]
    evidence: ledger ledger:run_demo1:cb333397-… (intent)
    evidence: orca.request-show orca:request-show:1111111a-…-000000000001 (completed)
    evidence: orca.worker-list orca:worker-list:task_a (present)
    repairs: late_result
- orphan_intent worker-start [W1]
    evidence: orca.request-show orca:request-show:1111111a-…-000000000002 (absent)
    evidence: orca.worker-list orca:worker-list:task_b (absent)
    decision: orphan_intent — the intent has no authority effect; execute or abandon is a decision
- unknown worker-start [W3]
    evidence: orca.request-show orca:request-show:1111111a-…-000000000003 (unknown)
    decision: unreadable_authority — request-show is unreadable; no judgment is possible without authority
```

三行输出正好对应三个窗口，三种处理各不相同：

- **W2 被自动修好。** 对账发现 Orca 那边已经有 task_a 的 worker，于是补了一条 result 记录。假 Orca 的写操作日志里自始至终只有一次 worker-start，没有重派。
- **W1 变成一条待办。** 对账追加了一条 pending 记录，决定权留给人或协调者：执行还是放弃。
- **W3 只被标记。** 同样是一条 pending，类别是「权威不可读」，不下任何判断。

还有四条 unknown 来自我没有提供适配器的四个来源：PR 主机、tracker、git，以及读不到的那一次请求查询。每一处都追加了一条 gap 记录。读不到的来源在报告里叫 `unreadable`，用 unknown 表示，而不是当成空的成功。

对账本身也写一条 closeout 记录，并把完整报告存成 `runs/<run_id>/reports/reconcile-<id>.json`。紧接着再运行一次对账，台账的行数保持在 11 行没有变，说明对账是幂等的。

## 来源

1. [docs/orchestra-auto/design/orchestration-stability.md：4 崩溃窗口与证据源、5.2 对账程序](docs/orchestra-auto/design/orchestration-stability.md)
2. [docs/orchestra-auto/design/ledger-internals.md：对账报告的结构](docs/orchestra-auto/design/ledger-internals.md)
3. [oa/scripts/ledger.py：reconcile](oa/scripts/ledger.py)
