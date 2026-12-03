---
part: orchestra-auto · 前半
title: 派前预检：一张检查单、一份先落盘的回执，和一次只读的数据库探测
lede: 派 worker 之前有一道检查。它的要点不在检查了什么，而在于检查结果必须先写进台账、写不进去就不许派，以及最关键的一项不靠自述，靠脚本自己去读 Orca 的设置库。
---

> [!KEY] 预检的每一条结果都写成台账里的一条记录，而且发生在派发之前。任何一条阻塞项失败，派发就被拒绝；回执写不进台账，派发同样被拒绝。这条命令永远不会执行 worker-start。

## 为什么要有一张回执

稳定性设计文档记录了改造前的状况：派发前的 12 项检查里只有 3 项有机械判据，其余全靠协调者自述；检查结果不落盘，事后无法审计这次 Run 的健康状况。

所以预检被设计成一张**回执**。preflight.py 的文件头写着：它是派发检查单的机器可读形式，「the receipt cannot silently drop one」，每一项都必须出现在回执里。

## 12 行检查单，加 2 个独立的阻塞项

检查单有 12 行，按类别分：

| 类别 | 行 | 判定方式 |
|---|---|---|
| 机械 | CLI 活着（拆成应用在线、命令面可用两项）、本轮取过指南、基线数字对着基线提交核实过 | 运行命令，读结果 |
| 判断 | 通道已定、票型已定、spec 五要素齐全、worktree 参数正确、长程地图确实就绪、主干硬规则的自检确实跑过、票的权威副本已定位、门禁已命名且可判定、防格式化重排的措施已写进 spec | 协调者的判断结果 |

在这 12 行之外，还有两个独立的阻塞项，在检查单之前运行，因为选哪个 agent 依赖于它们：`live-settings` 和 `message-capability`。

传入 `--spec` 时，脚本会读 spec 的文本，从里面机械地推出四项：五要素、票型、门禁可判定、防格式化重排，并检查 spec 里每一处「文件位置」在磁盘上都读得到。这四项名义上属于判断类，实际上不再靠自述。

## 豁免的规则

失败的分阻塞项可以用豁免放过，但豁免必须完整：哪一项、谁批的、为什么，三者缺一不可。唯一的例外是 `message-capability`，代码里写死了一句 `"message capability cannot be waived"`：协调者和 worker 之间的问答通道不通，派出去的 worker 就没人能回答它的问题。

回执以 `kind: preflight` 的记录追加进台账，失败的那次也落盘，状态记为 `failed`。

## live-settings：一次防御性的只读探测

预检需要知道两件事：Orca 的默认 agent 是什么，哪些 agent 被禁用了。这件事的难处写在 preflight-internals.md 里：在 Orca 1.4.277 上，`orca agent hooks status --json` 给出的 profile 目录里同时存在好几个 SQLite 文件和备份，比如一个 GitHub 缓存库和一个空的 state.db。文件名和文件数量都认不出哪一个是现行的设置库。

稳定性设计的事故编号 F15 就是这个：profile 目录里有多个 .db 备份时，按文件名通配读到了过期的设置，结果用错了 agent。

探测的步骤：

1. 运行 `orca agent hooks status --json`，取 `result.settingsPath`。
2. 列出它所在目录下所有以 `.db` 结尾、且名字里不含 `.backup.` 的文件。
3. 逐个以只读模式打开，执行一条写死的 SQL：`SELECT payload FROM profile_state_documents WHERE domain = ?`，参数是 `settings`。
4. 可用的库必须恰好一个。零个或多个都判失败，并列出每个候选被拒绝的原因。绝不回退去读 orca-data.json 或任何备份。

这是 I4「缺席不是失败」在代码里最直接的体现：宁可失败并说清楚，也不猜一个。

> [!NOTE] 代价：这条 SQL 和 Orca 内部的表结构绑在一起。代码里的 `LIVE_SETTINGS_VERIFICATION` 记着上一次核对是在哪个版本、哪个系统上做的；Orca 一升级，这一项就可能需要重新核对。

## 点了名就不看默认值

传了 `--agent` 之后，规则有两处变化，preflight-internals.md 写得很明确：

- `defaultTuiAgent` 可以为空。设置库只要有 `disabledTuiAgents` 这个字符串数组就可用。
- 点名的 agent 如果在 `disabledTuiAgents` 里，这一项失败。agent 被如实报告，不替换成别的。

不传 `--agent` 时规则不变：没有设置默认 agent 的主机会阻塞派发。提交 `6b8e571` 的说明记录了这条规则的来历：一台真实的机器上没有默认 agent，那里的每一次派活都要记一条豁免，尽管请求里已经点名了。

## 实际跑出来的结果

下面是在临时目录里用一个假的 Orca CLI 跑的。假的 profile 里 `defaultTuiAgent` 是空字符串，`disabledTuiAgents` 是 `["codex"]`，并且故意放了一个无关的缓存库和一个 `.backup.` 文件：

| 调用 | 退出码 | 要点 |
|---|---|---|
| 不传 `--agent` | 1 | `found 0 among 2 non-backup candidates`，并逐个说明：缓存库里没有那张表，state.db 的 defaultTuiAgent 不是非空字符串，且写明不使用任何回退来源 |
| `--agent claude` | 0 | 允许派发，两条 skill 路径都存在 |
| `--agent codex` | 1 | 「the named agent 'codex' is in disabledTuiAgents; it is reported, not replaced」 |
| 没有确认唤醒方式，并尝试豁免 message-capability | 1 | 豁免记录里的错误是「message capability cannot be waived」 |

假 CLI 的调用日志里只有读命令：版本、`agent hooks status`、几条 `--help`、`worker-list --limit 1`、`skills get`、`status`，没有产生任何写操作。台账里留下了 4 条 preflight 记录。

> [!PITFALL] 仍然靠自述的部分。通道、worktree 参数、长程地图、主干规则自检、票的权威副本这 5 项，只要传入对应的 `--…-note` 参数且内容非空就记为通过，实测传 `--channel-note B` 即可通过。「本轮取过指南」一项标为机械，但它只比较调用方传入的时间戳，实测把一个 spec 文件当作指南传进去也能通过。「基线已核实」一项在没有提供基线时直接通过。

## 来源

1. [oa/scripts/preflight.py：文件头与检查单定义](oa/scripts/preflight.py)
2. [docs/orchestra-auto/design/preflight-internals.md](docs/orchestra-auto/design/preflight-internals.md)
3. [docs/orchestra-auto/design/orchestration-stability.md：5.3 派发前检查、事故 F15](docs/orchestra-auto/design/orchestration-stability.md)
4. [oa/references/preflight-and-spec.md](oa/references/preflight-and-spec.md)
5. 提交 `6b8e571`，见 `git log`
