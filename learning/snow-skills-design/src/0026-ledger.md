---
part: orchestra-auto · 后半
title: 台账：仓库外的一行一条 JSON，只追加，按记录号去重
lede: 台账是整套设计的记录层。它的每一项存储规定都对应一种具体的坏法：断电、进程被杀、同一条记录写了两遍、两个协调者同时写、文件被放进仓库里。
---

> [!KEY] 台账是一个索引，不是权威。它让崩溃窗口变得可见、让对账可以执行，但从不替代 Orca、git 和 tracker。对账永远先读权威，再和台账比较。

## 存放的位置和方式

- **仓库之外。** 默认在 `~/.orca/ledger`，可用 `ORCA_LEDGER_HOME` 改。每个 Run 一个文件：`runs/<run_id>/ledger.jsonl`。脚本拒绝符号链接，拒绝落在任何 git 仓库里或仓库的上级目录里。
- **一行一条记录。** 每条是一行规范化的 JSON，键按字母排序，以换行结束。下面是一条真实的意图记录：

```json
{"action":"worker-start","actor":"coordinator","detail":{"command":["orchestration","worker-start","--task","task_a","--retry-request","1111111a-2222-4333-8444-000000000001","--json"],"expected_effect":"one Dispatch for task_a"},"evidence_ref":"","idempotency":"joinable","kind":"intent","observed_at":"2026-12-02T08:00:00Z","record_id":"cb333397-7066-4ef9-bf7a-89cf8cfa30e0","request_id":"1111111a-2222-4333-8444-000000000001","run_id":"run_demo1","schema_version":1,"state":"intent","subject":{"task_id":"task_a"}}
```

- **每把锁的范围是一个 Run。** 目录里还有一个 `ledger.lock`，追加时对它加排他锁，把「读、改、写」串起来，长记录之间不会交错。持有锁的时候绝不调用 Orca 这类外部权威。
- **每条都落盘。** 写完一条就对文件做 fsync；文件第一次创建时，对父目录也做 fsync。这样断电之后，要么整条都在，要么整条都不在。

## 十种记录

| kind | 记的是什么 |
|---|---|
| intent | 打算做一个有副作用的动作 |
| result | 这个动作的回执 |
| observation | 观测到的事实，比如读回了 PR 的状态 |
| decision | 一次决策，包括 worker 的问和你的答 |
| pending | 一件悬而未决的事，比如等人合并 |
| gap | 一处记录缺口，比如看板没写进去 |
| health | 一次健康评估的结果 |
| preflight | 一次派前预检的回执 |
| acceptance | 一次验收，带四级证据 |
| closeout | 一次收尾对账 |

每条记录的主体字段都一样：run_id、subject（task、dispatch、attempt、PR、票）、action、request_id、幂等类别、状态、证据引用、时间、操作者。各类专属的内容放在 detail 里。

## 记录号的三条规则

`record_id` 是幂等的关键。我实际试了三种情况：

| 操作 | 结果 |
|---|---|
| 追加一条记录 | `appended: true` |
| 再追加一模一样的一条 | `appended: false`，文件没有多出任何一行 |
| 用同一个 record_id，但内容不同 | 退出码 1，报错「record_id already recorded with a different payload」，什么都没写入 |

也就是说，崩溃之后重放同一条记录是安全的，而同一条记录被写成两个版本会被当成一致性错误拦下来。有些记录的号是算出来的 uuid5，比如验收记录，所以同一次验收重录会落到同一个号上，结果一样。

## 读取时对坏文件的容忍

读的时候有两条规定：末尾不完整的半行直接丢弃；完整但损坏的行保留下来，并按行号报告，绝不悄悄删掉。我往一个台账文件末尾手工接了半条 JSON，再运行 `ledger.py status`，结果仍然正常，记录数不变，损坏行数是 0。

`status` 的输出把一个 Run 的全貌放在一起：

```json
{"history": {"state": "ok", "reason": ""}, "flow": null, "health": null, "open_intents": [], "unresolved_pending": [], "acceptance": [], "closeout": null, "workers": [], "corrupt_lines": 0, "total_records": 1}
```

其中 flow 一项就是第 22 页讲的流程记录，台账的状态命令会顺便去读它。

## 保留策略

默认保留 30 天，或者每个 Run 10 MB，两个条件任何一个超出，最早的完整记录就移到 `archive/ledger-<时间戳>-<序号>.jsonl` 里；损坏的片段移到 `archive/corrupt-…`。归档之前先对归档文件做 fsync，再替换活动文件。归档出去的记录号仍然留在索引里，所以迟到的重放照样会被去重。没有归档的记录永远不会被删除。

> [!NOTE] 取舍：只有协调者能写台账，worker 不能。验收记录也由协调者写。worker 自己报上来的内容只能算自报，永远不作为验收证据。这是 I7「证据门槛」的一部分，代价是协调者必须自己读文档、读 diff 去核对 worker 的说法。

## 来源

1. [oa/scripts/ledger.py：文件头](oa/scripts/ledger.py)
2. [docs/orchestra-auto/design/ledger-internals.md](docs/orchestra-auto/design/ledger-internals.md)
3. [docs/orchestra-auto/design/orchestration-stability.md：5.2 持久回执与对账](docs/orchestra-auto/design/orchestration-stability.md)
4. [oa/references/ledger-and-dashboard.md](oa/references/ledger-and-dashboard.md)
