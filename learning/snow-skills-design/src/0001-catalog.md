---
part: 总览与速查
title: 目录：46 个 skill 和 38 页讲解
lede: 这一页回答「有什么、在哪讲」。每个 skill 一行：它做什么、怎么触发、哪几页讲它的设计。「自动」表示模型调用的 skill，agent 判断场景合适时会自己用；「手动」表示用户调用的 skill，必须你输入 /snow-skills:<名字>。
---

> [!KEY] 数量：编排入口 1 个，engineering 20 个，productivity 8 个，知识包 16 个（books 14 本、rag-lifecycle、dg-piagent），explain 1 个。合计 46 个，与 Claude 清单里的数组一致。讲解共 38 页，按文件名顺序读就是建议的顺序。

## 怎么读这 38 页

| 页码 | 内容 | 适合什么时候看 |
|---|---|---|
| 0001–0004 | 目录、日常怎么选 skill、何时交给 orchestra-auto、怎么加 skill | 随时查 |
| 0005–0008 | 插件骨架：清单、输出风格、契约测试、发布 | 改清单、发版本、排查两端不一致 |
| 0009–0010 | skill 的解剖，以及 writing-for-agents 这份写法规范 | 要写或改 skill 之前 |
| 0011–0019 | 流程 skill 作为一个系统是怎么设计的 | 想理解 grill、spec、票、tdd、review 为什么长这样 |
| 0020–0024 | orchestra-auto 前半：分工、路由、流程记录、预检、派发 | 用编排之前，或者排障 |
| 0025–0030 | orchestra-auto 后半：故障语料、台账、对账、健康、验收、看板 | 想知道它为什么可靠，或者哪里不可靠 |
| 0031–0032 | learn-socratic 与 explain | 改这两个 skill 时 |
| 0033–0034 | rag-lifecycle | 做 RAG，或者改这三个工具 |
| 0035–0036 | dg-piagent | 用 pi-agent 做二次开发 |
| 0037 | books | 想知道这 14 本怎么触发、怎么选 |
| 0038 | 已知问题清单 | 维护这个仓库时 |

## 编排入口

| skill | 一句话 | 详见 |
|---|---|---|
| orchestra-auto，自动 | 有 Orca 时接管要落盘的任务：路由到 R0 到 R16，派 worker，验收 | [20](0020-orchestra-split.html) [21](0021-routing-gate.html) [22](0022-flow-record.html) [23](0023-preflight.html) [24](0024-dispatch-comms.html) [25](0025-failure-corpus.html) 到 [30](0030-dashboard.html) |

## 规划：把想法磨清楚

| skill | 一句话 | 详见 |
|---|---|---|
| grilling，自动 | 访谈原语：设计树、前沿、一轮问完、每题附推荐答案 | [13](0013-frontier.html) |
| grill-me，手动 | 不在仓库里时用，正文只有一句「调用 grilling」 | [9](0009-skill-anatomy.html) |
| grill-with-docs，手动 | 在仓库里用，留下 GLOSSARY 和 ADR | [13](0013-frontier.html) [14](0014-durable-artifacts.html) |
| domain-modeling，自动 | 主动打磨领域语言，写词汇表和 ADR | [14](0014-durable-artifacts.html) |
| wayfinder，手动 | 大到一个会话装不下的工作：在 tracker 上画决策地图 | [13](0013-frontier.html) |
| research，自动 | 后台 agent 查一手资料，写成带出处的 Markdown | [11](0011-flow-system-overview.html) |
| prototype，自动 | 一次性代码回答一个设计问题 | [18](0018-design-skills-wizard.html) |
| to-questionnaire，手动 | 缺的信息在别人手里，写一份问卷 | [2](0002-daily-choice.html) |

## 规格与实施

| skill | 一句话 | 详见 |
|---|---|---|
| to-spec，手动 | 把讨论综合成 spec，发到 tracker | [14](0014-durable-artifacts.html) |
| to-tickets，手动 | 把 spec 拆成带阻塞边的垂直切片票 | [13](0013-frontier.html) [14](0014-durable-artifacts.html) |
| implement，手动 | 做一张票：tdd 驱动，code-review 收尾 | [16](0016-implement-review.html) |
| implement-spec，手动 | 整张票图并行跑完，落在一条集成分支上 | [15](0015-context-economy.html) |
| tdd，自动 | 红绿循环，只在约定的接缝上测试 | [16](0016-implement-review.html) |
| code-review，自动 | 两条轴并行审查：Standards 与 Spec | [16](0016-implement-review.html) |
| pr，自动 | PR 正文三节：Summary、Evidence、Merge Danger | [16](0016-implement-review.html) |

## 排障与维护

| skill | 一句话 | 详见 |
|---|---|---|
| diagnosing-bugs，自动 | 先搭一条能变红的反馈回路，再提假设 | [17](0017-diagnose-triage.html) |
| triage，手动 | 外部 issue 和 PR 过一台标签状态机 | [17](0017-diagnose-triage.html) |
| codebase-design，自动 | 深模块词汇：module、interface、depth、seam | [18](0018-design-skills-wizard.html) |
| improve-codebase-architecture，手动 | 找出可以深化的模块，出 HTML 报告，选中再 grill | [18](0018-design-skills-wizard.html) |
| retro，手动 | 复盘会话，改进 agent 的环境 | [16](0016-implement-review.html) |
| wizard，自动 | 为只有人能做的步骤生成交互式 bash 向导 | [18](0018-design-skills-wizard.html) |

## 辅助与配置

| skill | 一句话 | 详见 |
|---|---|---|
| setup-snow-skills，手动 | 每个仓库一次：配置 tracker、triage 标签、领域文档 | [12](0012-config-contract.html) |
| ask-snow，手动 | 路由器：我现在该用哪个 skill | [15](0015-context-economy.html) |
| handoff，手动 | 把对话压成交接文档，存到临时目录 | [15](0015-context-economy.html) |
| wait-what，手动 | 上一条没看懂，要求重讲 | [2](0002-daily-choice.html) |
| i-have-adhd，手动 | 切换输出规则：第一行给下一步，编号，重述状态 | [2](0002-daily-choice.html) |
| writing-for-agents，自动 | 写 skill 和 AGENTS.md 的写作参考 | [10](0010-writing-for-agents.html) |
| explain，手动 | 先在 L1 到 L4 四种形式里选一个，再讲 | [32](0032-explain.html) |
| learn-socratic，自动 | 把一个主题教到掌握；说「完整」时建学习工作区 | [31](0031-learn-socratic.html) |

## 知识包

| skill | 一句话 | 详见 |
|---|---|---|
| rag-lifecycle，自动 | RAG 从设计到运维：3 个工具、43 篇指南、检查清单 | [33](0033-rag-routing.html) [34](0034-rag-tools.html) |
| dg-piagent，自动 | pi-agent SDK 开发与企业接口接入评估 | [35](0035-piagent-pack.html) [36](0036-piagent-concepts.html) |
| books，14 本，自动 | 经典书的规则集，mini、nano、full 三档 | [37](0037-books.html) |

## 不是 skill 但每个会话都在用的

- **输出风格 ste-80**，见 [6](0006-output-style.html)。
- **插件清单与镜像发布**，见 [5](0005-two-hosts.html) 和 [8](0008-release-mirror.html)。

## 来源

1. [.claude-plugin/plugin.json](.claude-plugin/plugin.json)
2. [README.md：收录内容](README.md)
3. [eng/ask-snow/SKILL.md](eng/ask-snow/SKILL.md)
