---
part: orchestra-auto · 后半
title: 验收与收尾：四级证据、十行清单，和释放 worker 之前必须满足的条件
lede: worker 说做完了，不等于做完了。验收被拆成四级，每一级都要带证据才能标为真；收尾是一张十行的清单，逐行回到权威那里核对；而释放 worker 的动作被卡在清单后面。
---

> [!KEY] 没有证据引用的「已合并」写不进台账。grep 出一个字符串不算测试通过。worker_done 只记结算，不记验收。单向门的 PR 停在开着的状态，但它在台账和看板上一直可见。

## 验收记录：四级，每级一个证据

一次验收对应台账里的一条 `kind: acceptance` 记录，按票和 PR 记：

```json
{
  "ticket": "T-1", "gate": ["G-impl", "G-merge"], "attempt": 1,
  "accepted_sha": "aaaa…", "pr": {"number": 12, "head_at_acceptance": "aaaa…", "base": "main"},
  "checks": [{"name": "tests", "command": "python3 -m pytest -q", "result": "pass", "evidence_ref": "logs/pytest.txt"}],
  "review": {"axis": ["standards", "spec"], "result": "pass", "evidence_ref": "review.md"},
  "levels": {
    "implemented":     {"value": true, "evidence_ref": "answer#impl"},
    "integrated":      {"value": true, "evidence_ref": "pr/12"},
    "merged":          {"value": true, "evidence_ref": "pr/12#merged", "merge_sha": "bbbb…"},
    "tracker_closed":  {"value": false}
  }
}
```

四级是 implemented、integrated、merged、tracker_closed。每级的最低证据：

| 级或项 | 最低证据 |
|---|---|
| 开工 | 观测到 turnStart，或者这一次尝试留下的产物 |
| 测试 | 命令、结果、日志引用。搜索只证明字符串存在，不证明命令跑过 |
| 审查 | 两条轴的结果加引用；要豁免，spec 和 worker 的回答里必须同时写明理由 |
| 合并 | PR 主机的 MERGED 状态、合并的 SHA，并且 `git merge-base --is-ancestor` 证明合并覆盖了验收时的那个提交 |
| 关票 | 从 tracker 读回的状态和时间 |

这个模型还容纳三种特殊情况：一张票对应多个 PR 的部分合并；永远不合并的 PR，记为 `terminal: never_merge` 并写明是人定的；被回滚或重开的票，追加一条新的观测，把对应的级改回 false，旧的历史不覆盖。

## 实际提交两条验收

先提交一条有问题的记录：把测试命令写成一条 grep，并且去掉 merged 一级的证据引用。它被拒绝，退出码 1，错误信息说明了两个原因：

```json
{"recorded": false, "gate_passed": false, "errors": [
  "checks[0].command is a grep: a grep only proves a string exists and does not prove the command ran",
  "levels.merged is claimed without evidence_ref; a level needs an evidence reference"]}
```

这两句话直接对应事故 F12：没有证据的验收声明曾经可以通过，预检里的搜索只证明字符串存在。

再提交完整的记录，并且附上一份从 PR 主机、tracker 和 git 读回来的权威数据。结果 `recorded: true, gate_passed: true`。同一条记录再提交一次，得到的是同一个记录号，不会多出一条。

## 收尾：十行清单

收尾被定义成一次对账，而不是一个声明。`closeout.py` 里的十行，每行写明事实、权威来源、能否事后重复核对：

| # | 事实 | 权威 | 能否重复 |
|---|---|---|---|
| 1 | 每个 PR 验收时的提交 | 台账里的验收记录 | 不能。只能在验收时写下，事后无法重建 |
| 2 | PR 已合并、base、合并的提交 | PR 主机 | 能 |
| 3 | 合并覆盖了验收时的提交 | git 的祖先关系 | 能 |
| 4 | main 包含这次合并 | git | 能 |
| 5 | 本地 main 已同步 | git status、upstream，只允许快进 | 能 |
| 6 | 每张票都已集成 | 集成分支的祖先关系、PR 的 Closes | 能 |
| 7 | tracker 的状态 | tracker 读回 | 能 |
| 8 | worker 的生命周期 | worker 详情、列表、释放的回执 | 能 |
| 9 | 看板投影 | progress.json | 能，但不是权威，只记缺口 |
| 10 | 单向门的待办 | 台账里的 pending | 能 |

第 1 行是整张表里唯一不可重复的事实，所以验收记录必须当场落盘。第 9 行永远只记缺口，不会让清单变红。

对我手写的一组数据运行 `closeout.py reconcile`，得到的结果：

```json
{"ready": false, "classification": "main_missing_merge", "blocking": [4, 7],
 "rows": [{"id": 1, "status": "ok"}, …, {"id": 4, "status": "blocked"}, …, {"id": 7, "status": "blocked"},
          …, {"id": 9, "status": "gap"}, {"id": 10, "status": "ok"}]}
```

这组权威数据是我手工编的，并不自洽，所以第 4 行被阻塞；tracker 里那张票还是打开的，所以第 7 行被阻塞。它恰好演示了清单的行为：任何一行阻塞，结论就是未就绪，并给出一个分类；第 9 行只是缺口。

## 单向门：停在开着的 PR

pr 这个 skill 要求判断合并是单向门还是双向门。单向门的 PR 协调者不合并，但它不能就这么被忘掉，所以写一条 pending：

```json
{"kind": "pending", "pending_type": "human_merge", "pr": 12, "accepted_sha": "…",
 "owner": "human", "condition": "PR merged", "check_after": "…", "status": "pending"}
```

人合并之后，协调者下一轮从 PR 主机读回合并的提交、确认 main 已同步、确认票已关闭。如果没有人启动协调者，这条待办在台账和看板上一直显示为「等待人工合并」，不会消失。这一条回应的是推测 P1 和事故 F14。

## 释放 worker 的门槛

释放销毁 worker 的 worktree，也就销毁了证据。所以规则是：释放之前必须确认 worker 已经结算，并且收尾记录已经落盘。成功路径至少要有验收记录和 dispatch、task、attempt、worktree 的对应关系；失败路径至少要有失败的分类和证据引用。释放的结果不明时先查 worker 详情。没结算，绝不释放。

## 回滚之后

有人回滚了一个已经合并的 PR 时，追加一条观测：

```json
{"ticket": "T-1", "pr": 12, "level": "merged", "observation": "revert", "reason": "reverted in #13", "evidence_ref": "pr/13"}
```

之后查询这张票，merged 一级的值变成 false，原先的合并记录作为历史保留。这补上了旧模型的一个缺口：四级验收原先没有回滚和重开的失效路径。

## 来源

1. [oa/scripts/acceptance.py](oa/scripts/acceptance.py)
2. [oa/scripts/closeout.py：文件头与十行清单](oa/scripts/closeout.py)
3. [docs/orchestra-auto/design/orchestration-stability.md：5.5 验收证据汇总、5.6 恢复与收尾对账](docs/orchestra-auto/design/orchestration-stability.md)
4. [oa/references/acceptance-and-closeout.md](oa/references/acceptance-and-closeout.md)
