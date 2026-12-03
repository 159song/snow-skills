---
part: orchestra-auto · 前半
title: 流程记录 flow.jsonl：把「这次打算做哪几步」从台账里分出来
lede: 台账只记录观察到过什么，回答不了「这次选了哪几个阶段、每步用哪个门禁、做到哪里算完」。flow.py 为此单独建了一份工作计划，下面是我在临时目录里实际跑出来的一串状态变化。
---

> [!KEY] 每个 Run 在仓库外有一个 flow.jsonl，只追加。它写明这次选了哪些节点、节点之间的依赖、各自的门禁和授权终点。续跑时只要这个文件存在，就只读它，台账降为「仅作索引」。

## 要解决的问题

flow.py 文件头的原话：「a resume that reads only the ledger replays a fixed chain even when the Run never chose it」。台账是只追加的观察记录，它说不出这次 Run 实际选了哪些阶段，也说不出一个节点该用哪个门禁、授权的交付终点在哪。旧的做法是从台账里的验收记录反推进度，结果是一条固定的五阶段链，不管这次 Run 有没有选它。

规格里对应的验收条件是 AC09：旧账本可读，但旧的 G-docs 不能证明当前的 grill 已经完成。

## 文件与四种记录

位置是 `$ORCA_FLOW_HOME/runs/<run_id>/flow.jsonl`，默认在 `~/.orca/flows`，在仓库之外。四类记录：

| 记录 | 作用 |
|---|---|
| `flow` | 计划本身，只能有一条 |
| `state` | 某个节点的一次状态变化 |
| `invalidate` | 一次撤销、规格变更或产物更新，使指定的节点及其全部下游失效 |
| `import` | 一个来自外部或上一个 Run 的产物，必须写明来源、版本和核验方式 |

节点有七种状态：pending、in_progress、waiting_user、accepted、not_applicable、blocked、invalidated。几条约束都指向同一个目的，不让旧的成功盖住新的失败：

- `accepted` 必须绑定 task、attempt、产物版本和验收证据，缺一项就写不进去。
- 来自别的 Run 的产物只能用 `import`，不能用 `accepted`。
- `not_applicable` 必须带上让它不适用的入口证据；`waiting_user` 明确不算失败。
- 文件只追加，顺序就是权威：靠后的状态覆盖靠前的。比节点已经见过的更旧的 attempt 或 task 的验收，不覆盖，只记为缺口。

每条记录都要有 `record_id`。我第一次追加时漏了它，返回的是 `"record_id: required"`，什么都没写入。校验不过的记录永远不会落盘。

`plan()` 把这些记录折叠成五组：ready、waiting_user、blocked、invalidated、evidence_gaps，整体状态是 continue、complete 或 uncertain 三者之一。

## 实际跑一遍

用 `init-route` 初始化一条 implement 分支的计划：

```text
$ flow.py init-route --run-id run-demo --route implement --goal "POST /login 按 IP 每分钟 5 次，超限 429"
{"appended": true, "flow_id": "flow-implement-run-demo", "nodes": ["implement", "code-review"]}
```

写进去的第一行是计划本身：

```json
{"endpoint": "merged PR & closed ticket", "flow_id": "flow-implement-run-demo", "goal": "POST /login 按 IP 每分钟 5 次，超限 429", "kind": "flow", "nodes": [{"depends_on": [], "gate": "G-impl", "id": "implement"}, {"depends_on": ["implement"], "gate": "G-merge", "id": "code-review"}], "record_id": "683dd750-…", "run_id": "run-demo", "schema_version": 1}
```

`endpoint` 是授权的交付终点。`record_id` 是由 run_id 和 flow_id 算出来的 uuid5，所以是确定的，重放会得到同一个值。

然后依次追加四条记录，每一步之后运行 `chain.py resume`，看它怎么折叠：

| 追加的记录 | resume 的结果 |
|---|---|
| implement 进入 waiting_user，原因是 worker 问「超限返回 429 还是 423」 | ready 为空；waiting_user 里是 implement；code-review 被阻塞，原因「waiting on implement」 |
| implement 被 task_A 验收，attempt 1，产物版本 abc1234 | ready 里出现 code-review，门禁 G-merge |
| invalidate：implement，原因是规格变更（你把阈值改了） | implement 和 code-review 都在 invalidated 里；implement 重新出现在 ready 中，状态是 invalidated |
| implement 被 task_B 验收 | 状态变成 uncertain，退出码 1；evidence_gaps 里写着「accepted by task 'task_B' while it is already bound to task 'task_A'」 |

每次 resume 的输出里都带着 `"ledger_mode": "index only"`。

最后一步是这套设计的选择：出现冲突时不替人选一个结果，只报告 uncertain，交给人裁决。

## 预设

`init-route` 按分支名提供预设。16 条分支各有一个单节点或两节点的预设，每个都写明自己的终点，比如 to-spec 的终点是「accepted multi-session spec artifact」，retro 的终点是「read-only retro-candidates.md outside repo awaiting human selection」。另有三个组合预设：design-only（访谈到 spec）、single-impl、full-chain（访谈、spec、拆票、实施、审查）。

## 它明确不做的事

文件头列了三件：不判断一个门禁该不该通过，不读 tracker 或 Orca，不转换旧台账。旧台账保持原义，由续跑路径标为 `legacy`。

> [!PITFALL] 三个已核实的问题。
>
> 1. **状态记录没有写入者。** SKILL.md 和各份 reference 只提到 `init-route`，从没说什么时候该追加 in_progress、waiting_user 或 accepted；`acceptance.py` 只写台账，不写 flow。而 flow 一旦存在，resume 就完全不看台账。实测中，台账里已经有通过的 G-docs 验收，resume 仍然把 grill-with-docs 列为就绪，有重复派活的风险。
> 2. **一个 Run 只能有一份计划。** 对同一个 Run 再次运行 `init-route` 会报错「a flow file carries exactly one flow record」。所以从 R2 走到 R12 实际上要换一个新 Run，预设里也没有「访谈之后直接实施」这种组合。
> 3. **节点失效后换一个 task 重做，计划会卡在 uncertain。** 上面的最后一步就是这个问题。重新派活通常会产生新的 Task，而测试只覆盖了同一个 Task 第二次尝试的情况。

## 来源

1. [oa/scripts/flow.py：文件头的契约说明](oa/scripts/flow.py)
2. [oa/scripts/chain.py：resume](oa/scripts/chain.py)
3. [oa/references/routing-and-chains.md：显式流程记录与恢复](oa/references/routing-and-chains.md)
4. [docs/orchestra-auto/design/skill-workflow-spec.md：流程记录与续跑契约、AC09、AC10](docs/orchestra-auto/design/skill-workflow-spec.md)
