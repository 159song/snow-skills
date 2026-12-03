---
part: orchestra-auto · 前半
title: 派发与通信：固定的动作顺序、worker 拿到的 spec、问题和答案怎么来回
lede: 预检通过之后才真正派活。派活这一个动作被拆成固定顺序的六步，worker 拿到的是一份格式固定的 spec，之后的所有问答都走 Orca 的消息通道，而「worker 已经开工」必须拿到正面证据才算数。
---

> [!KEY] 派发的顺序是写死的：预检回执，写意图，带幂等键执行 worker-start，写结果，尽力写看板，派后观测。worker 的提问一律走 orchestration ask，决策类的问题原样转给你，启动的证据只认 turnStart。

## 六步固定顺序

dispatch-and-comms.md 里的原话是「固定派发顺序」：

1. 预检回执。
2. 在台账里写 `intent`，带上 `request_id`。
3. 执行 `worker-start --retry-request <request_id>`。
4. 在台账里写 `result`，保留原始回执 `detail.raw_receipt`。
5. 尽力写看板。
6. 派活后的观测。

这个顺序对应稳定性设计的两条硬规则：动作前先写意图，不确定时先读权威。如果第 3 步执行到一半协调者崩溃，恢复时可以从台账里找到那条 intent，再拿同一个 request_id 去 Orca 查这个请求到底执行了没有。这些规则在后面台账那几页细讲。

worker-start 的参数也是固定的：

```bash
orca orchestration worker-start --environment local --spec-file /tmp/spec.md \
  --worktree new-top-level --name <slug> --setup run --agent <agent> --retry-request <id> --json
```

`_common.py` 里有一个专门的小函数 `with_local_environment`：当环境里设了 `ORCA_ENVIRONMENT` 或 `ORCA_PAIRING_CODE` 时，它会自动给命令补上 `--environment local`，防止一个派往本地的 worker 被环境变量改派到远端。版本查询、帮助和 `agent hooks` 这几条不受影响的命令除外。

目标仓库没有在 Orca 里登记时，worker-start 返回 `repo_not_found`。这种结果按「没派成」处理，不算一次失败的派活。

## worker 拿到的东西：一份 spec

协调者与 worker 之间的契约就是 spec 文件。它不是随意写的，模板是固定的：

```text
【BEHAVIOR RULE（原样遵守，不得删减）】
1. 提问：一律用 orchestration ask；开放决策问回来，不替人拍板。
2. 范围与收尾顺序：只改 Ownership 内的文件。处理完已送达的追问，写 Answer 与实测证据，
   提交、推送并创建或更新 PR，然后交付。
3. 升级门禁：凡涉及人类决策、凭证、第三方账号、付费服务、人工审批或不可逆的线上数据操作，立即升级，不得代办。
4. 术语：描述架构和设计时用 deep-module 的词汇；源码、测试与报告沿用仓库术语。
5. 边界：越出 Ownership 或授权范围必须升级。
6. 红绿与格式安全：在隔离副本里取红证据；还原或格式化前备份未提交的工作；交付前核查 git status 和 git diff --numstat。

前置 skill：
- 名称：implement
- 文件位置：<本插件内的绝对路径>/skills/engineering/implement/SKILL.md
票型：impl
门禁：G-impl, G-merge
测试档：窄（写明为何影响面可圈定，以及可直接跑的测试选择器）
Target：<文件或模块>
Change：<具体交付结果>
Constraints：<不许逾越的边界>
Ownership：<可编辑范围>
Observable acceptance：<可核实的测试命令与红变绿的证据；实施票必须逐字包含 code-review>
```

第 2 条行为规则的原文长得多，这里有节略，其余各条接近原文。几处设计意图：

- **前置 skill 的路径写死在 spec 里。** 路径一律取本插件自带的 `skills/engineering/<名称>/SKILL.md`，不用 `~/.claude/skills` 或 `~/.agents/skills` 里的同名 skill，因为两处的内容可能不同。预检还会检查这个路径在磁盘上确实存在。插件清单因此成了 orchestra-auto 的依赖声明，测试要求路由表里每个路由点名的 skill 都在插件里。
- **五要素把任务说完整。** Target、Change、Constraints、Ownership、Observable acceptance。Ownership 划定可编辑范围，第 5 条行为规则再兜一次底。
- **票型、门禁、测试档各占一行。** 预检从 spec 文本里机械地读这三行。
- **提问通道写明。** worker 端禁用 AskUserQuestion，因为那样问的问题到不了协调者的台账。

## 问题怎么回来

协调者派完活就结束当前这一轮，等 Orca 唤醒它。这里有几条用事故换来的规则：

- **禁止后台轮询，也禁止启动旧的收件器。** `scripts/inbox-loop.py` 现在只剩一个桩，运行它只会打印「Retired」并以退出码 2 结束。旧收件器的问题是它会抢邮件并压掉唤醒。只读巡检只允许单次的 `check --peek`。
- **唤醒是至少一次送达。** 所以每一批都要完整处理，并且按消息 ID 去重；重做任何有副作用的动作之前先对账权威状态。
- **核对会话身份。** 结构化会话要核对 `orcaSessionId`，终端形态要核对终端句柄确实属于 agent 所在的面板。
- **问题分两类。** 决策类，包括产品外形、架构分叉、范围增减，以及五类必须升级的事项（凭证、第三方、付费、人工审批、不可逆的线上数据），原样呈给你定夺，协调者可以附上自己的倾向和其他方案的代价，但不能替你答。细节类的问题协调者直接回答。两类都通过 `reply --id <消息 id>` 回复，并记成一条「问、答、是人定的还是代答的、理由」的审计记录。
- **启动证据只认正面的。** `state: ready` 不算 worker 已经开工，要以 `turnStart: observed`、产物或状态投影为准。worker_done 只说明 worker 结算完毕，不等于验收通过。补发一个空的回车最多一次，而且前提是看清完整的开场内容确实停在了输入框里。

## 三个检查点

预检只是三个检查点里的第一个，preflight-and-spec.md 把它们的分工写得很清楚：

| 检查点 | 时机 | 能做什么 |
|---|---|---|
| 派前 | worker-start 之前 | 唯一能阻止派活的检查点 |
| 派后 | 派发之后 | 阻止盲等，撤销临时的豁免 |
| 收尾 | 收到 worker_done 之后 | 卡住过关，核对产物 |

> [!PITFALL] 已核实的文档问题：SKILL.md 里派活后那一步写的是 `preflight.py post-dispatch --compact`，但没有附带 context，实际运行会报错 `context.dashboard must be an object` 并以退出码 1 结束，必须另外提供 `--context` 文件。preflight.py 的文件头说检查单的事实来源是 `references/dispatch-preflight.md`，这个文件和设计文档里提到的 `dispatch-loop.md`、`inbox-and-waiting.md` 都不在包里，是上游留下的引用。

## 来源

1. [oa/references/dispatch-and-comms.md](oa/references/dispatch-and-comms.md)
2. [oa/references/preflight-and-spec.md：Worker Spec 模板、三个检查点](oa/references/preflight-and-spec.md)
3. [oa/scripts/_common.py：with_local_environment](oa/scripts/_common.py)
4. [oa/scripts/inbox-loop.py](oa/scripts/inbox-loop.py)
5. [oa/SKILL.md：阶段 3](oa/SKILL.md)
6. [tests/test_plugin_integration.py：路由点名的 skill 都在插件里](tests/test_plugin_integration.py)
