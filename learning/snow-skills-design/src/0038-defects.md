---
part: 总览与速查
title: 已知问题清单：这次通读里核实到的 37 处
lede: 讲解各部分的页面里，问题都写在各自的上下文里。这一页把它们集中起来，按维护时的优先级排列，方便你决定先处理哪些。每一条都注明了是我自己复现或读代码确认的，还是调研报告的结论、我没有复核。
---

> [!KEY] 最值得先看的七处：Codex 启动钩子里的变量名、中文票的阻塞关系 orchestra-auto 认不出、流程记录的状态没有写入者、RAG 评测器评不了你自己的检索器、dg-piagent 的维护说明文件缺失、learn-socratic 的 check 不拒绝拼错的字段名、健康检查的一条文档命令跑不通。

标记说明：**复现** 表示我自己运行过或读过对应的代码确认；**报告** 表示调研时核实过、我没有再复核一遍。

## 建议优先处理

| # | 位置 | 问题 | 影响 | 核实 |
|---|---|---|---|---|
| 1 | `.codex-plugin/plugin.json` | 启动钩子用的变量是 `${PLUGIN_ROOT}`；本机 Codex 0.145.0 的二进制里只有 `CLAUDE_PLUGIN_ROOT` | 如果 Codex 不认这个变量，钩子失败，ste-80 风格在 Codex 里不生效。没有测试执行这条钩子 | 二进制里查过；真实会话未验证 |
| 2 | to-tickets 与 chain.py | 中文票模板写的是「被谁阻塞：」和全角括号的「无（可立即开工）」，chain.py 的两个正则都认不出 | 对这类票，自阻塞、未知阻塞方、阻塞成环三项检查静默失效 | 复现 |
| 3 | flow.py 与各文档 | 没有任何地方说明何时追加 in_progress、waiting_user、accepted；acceptance.py 不写 flow；而 flow 存在时 resume 完全不看台账 | 有 flow 的 Run 可能被重复派活 | 报告 |
| 4 | rag-lifecycle 的评测器 | 只给自带的 TF-IDF 打分；余弦只在共有的词上算；分词不认中文；precision@k 的分母是实际召回数 | 入口里的验证循环无论怎么改都得到同一组数字；排序失真；中文查询零结果 | 复现 |
| 5 | dg-piagent | `references/skill-maintenance.md` 和 `CHANGELOG.md` 不存在；共 66 处失效链接；python-book 没有任何入口 | 「升级即更新 skill」的后半段无从执行；三层资料有一层到不了 | 复现 |
| 6 | learn-socratic 的 check | 不拒绝不认识的键。把 subskills 拼错，里面写等级 9，check 仍然报 ok | 手写 state.js 时拼错字段会静默丢失进度 | 复现 |
| 7 | SKILL.md 与 recovery-and-health.md | 写的健康检查命令是 `health.py collect … --evaluate`，这个子命令没有该选项 | 照文档排障会直接失败，退出码 2 | 复现 |

## 其余问题

### 插件骨架与发布

| # | 问题 | 核实 |
|---|---|---|
| 8 | 17 对调用策略分写在两个文件里，没有测试比对 | 复现 |
| 9 | 测试只要求两端版本号相等。删除 teach 的破坏性变更提交时版本仍是 0.2.0 | 复现 |
| 10 | 镜像工作流不等测试，main 上的测试变红也会发布 | 复现 |
| 11 | 敏感内容扫描有意做得很窄，只覆盖 orchestra-auto 相关目录；文档提到的 PRIVATE_IDENTIFIERS 在 README 里没有说明 | 复现 |
| 12 | 本地安装源只导出 6 个路径，正式安装带整个仓库 | 复现 |
| 13 | `learning/` 没有进 .gitignore，误提交会被镜像公开 | 复现 |

### 流程 skill

| # | 问题 | 核实 |
|---|---|---|
| 14 | to-spec 给父 spec 打的也是 ready-for-agent，它会被当成一张可领的票 | 复现 |
| 15 | implement 跑完 code-review 就提交，没有处理审查发现的步骤 | 复现 |
| 16 | tdd 要求当场和你确认接缝，没写明 spec 里约定过也算数 | 复现 |
| 17 | diagnosing-bugs 里「阶段」被误写成「镇」，三处 | 复现 |
| 18 | 中文版的 wait-what 仍要求用简化技术英语重述 | 复现 |
| 19 | 多上下文的词汇表规则只写在三处，tdd、diagnosing-bugs、pr、triage 写死读根目录的 GLOSSARY.md | 报告 |
| 20 | 本地 tracker 的 Status 一行有三种写法、两种含义 | 复现 |
| 21 | 没有 tracker 时，wayfinder 默认用本地文件，其他 skill 让你运行 setup | 复现 |

### orchestra-auto

| # | 问题 | 核实 |
|---|---|---|
| 22 | 规格文档说「工作阶段不再机械对应一个新 worker」，发布的 SKILL.md 把所有工作都交给 worker，规格自己标注为未实施 | 复现 |
| 23 | 一个 Run 只能有一份流程记录，换阶段实际上要换 Run | 复现 |
| 24 | 节点失效后换一个 task 重做，计划卡在 uncertain | 复现 |
| 25 | 预检里通道、worktree、长程、主干规则、权威副本五项只要有备注就通过；指南新鲜度只比时间戳；没有基线时基线项直接通过 | 报告 |
| 26 | 脚本在 Linux 上没有终端句柄时解析成 `orca-ide`，SKILL.md 说默认是 `orca` | 复现 |
| 27 | init-check 传入仓库的子目录时，会把探测出错汇总成「未初始化」 | 报告 |
| 28 | SKILL.md 里的 `post-dispatch --compact` 没带 context 会报错；文档引用的 dispatch-preflight.md 等三个文件不在包里 | 报告；缺失文件已复现 |
| 29 | full-chain 预设在拆票之后接的是 implement，路由表规定多票图走 implement-spec | 复现 |
| 30 | 看板命令降级时只在带 `--json` 的情况下返回 0，设计文档写的是降级也返回 0 | 复现 |

### 其余 skill

| # | 问题 | 核实 |
|---|---|---|
| 31 | learn-socratic 的 `.server.json` 放在被服务的目录里，token 对能访问端口的人公开；设计上它不是秘密 | 报告 |
| 32 | 分块优化器的策略名不带参数，12 个配置只剩 4 个结果；样本块用的是默认参数；句子和边界规则只认英文标点 | 前两项复现 |
| 33 | 管线设计器的 query_patterns 必填但从不读取；预算不构成约束；embedding 费用按月重复计入全量入库成本 | 前两项复现 |
| 34 | dg-piagent 里 SKILL.md 说扩展独有事件 6 个，事件文档说 7 个 | 复现 |
| 35 | dg-piagent 的源码兜底说明里，自检路径写的是 `~/.claude/skills/pi-agent/` | 复现 |
| 36 | books 的 AGENTS.md 写「370KB+」，实测 full 一档约 277 KB；「冻结副本」与「已独立演进」说法不一 | 复现 |
| 37 | 本机 Orca 是 1.4.262，低于 skill 核对过的 1.4.277 | 复现 |

## 需要你自己验证的一件事

第 1 条我只能做到查二进制。验证的办法：新开一个 Codex 会话，看第一句回答是不是中文、是不是结论先行；或者用 `codex debug prompt-input` 看启动时注入了什么。如果确实没生效，把钩子里的变量换成 `${CLAUDE_PLUGIN_ROOT}` 再试一次。

## 来源

1. 各部分的讲解页，每一条在对应的页面里都有上下文和出处
2. [tests/test_package_content.py](tests/test_package_content.py)
3. [.codex-plugin/plugin.json](.codex-plugin/plugin.json)
