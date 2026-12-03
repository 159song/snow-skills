---
part: 总览与速查
title: 日常开发：按处境选 skill
lede: 先看本机有没有 Orca，这决定了你有两种工作方式。然后问自己处在哪个阶段：想法没定、方案定了要写、在写代码、出了问题，还是写完了要收尾。阶段定了，skill 也就定了。
---

> [!KEY] 没有 Orca，或者你明确要自己一步步走：按下面的表手动调用。装了 Orca：直接描述任务，orchestra-auto 会先宣告进了哪条分支再派 worker。拿不准用哪个时，运行 /snow-skills:ask-snow。

## 两种工作方式

| | 手动走流程 | 交给编排 |
|---|---|---|
| 什么时候 | 本机没有 Orca，或者任务很小、你想自己控制每一步 | 装了 Orca，并且任务有多步、需要隔离或需要留证据 |
| 怎么开始 | 你输入 `/snow-skills:<名字>` | 你用自然语言描述任务 |
| 谁干活 | 当前会话里的 agent | 隔离 worktree 里的 worker，当前会话只负责路由、转达提问和验收 |
| 第几页 | 本页 | [3](0003-orchestra-takeover.html) |

## 主流程：从想法到交付

大多数工作走一条线：grill-with-docs，然后视情况绕道原型，再到 to-spec、to-tickets、implement 或 implement-spec，代码靠 tdd 构建并用 code-review 收尾，最后是 pr 和 retro。每一步的设计见 [11](0011-flow-system-overview.html)，一个完整的走查见 [19](0019-walkthrough.html)。

一条上下文规则：grill-with-docs、to-spec、to-tickets 尽量在同一个窗口里做完，中途不要清空；之后每张票从新的窗口开始。为什么这样规定，见 [15](0015-context-economy.html)。

## 处境与 skill

| 处境 | 用 | 怎么触发 | 设计见 |
|---|---|---|---|
| 新仓库第一次用工程类 skill | setup-snow-skills | 手动，每个仓库一次 | [12](0012-config-contract.html) |
| 在仓库里，有个想法或技术选型没定 | grill-with-docs | 手动 | [13](0013-frontier.html) |
| 不在任何仓库里，只想打磨一个计划 | grill-me | 手动 | [13](0013-frontier.html) |
| 状态模型或界面要亲眼看了才能定 | prototype | 自动或手动 | [18](0018-design-skills-wizard.html) |
| 决策依赖外部的事实、文档、API | research | 自动或手动 | [11](0011-flow-system-overview.html) |
| 项目大到一个会话装不下，路径不清 | wayfinder | 手动 | [13](0013-frontier.html) |
| 方案定了，要做好几个会话 | to-spec，然后 to-tickets | 手动 | [14](0014-durable-artifacts.html) |
| 边界清晰的一个改动，或一张票 | implement | 手动 | [16](0016-implement-review.html) |
| 整张票图一次跑完 | implement-spec | 手动 | [15](0015-context-economy.html) |
| 只想测试先行地写一个行为 | tdd | 自动或手动 | [16](0016-implement-review.html) |
| 根因不明的 bug、偶发失败、回归 | diagnosing-bugs | 自动或手动 | [17](0017-diagnose-triage.html) |
| 外部提来的 issue 堆着没人看 | triage | 手动 | [17](0017-diagnose-triage.html) |
| 要 review 一个分支或 PR | code-review | 自动或手动 | [16](0016-implement-review.html) |
| 写 PR 正文 | pr | 自动 | [16](0016-implement-review.html) |
| 只有你能做的操作：控制台、密钥、一次性迁移 | wizard | 自动或手动 | [18](0018-design-skills-wizard.html) |
| 缺的信息在同事或别的团队手里 | to-questionnaire | 手动 | 本页 |
| 换目录、换工具，或者交给同事接着做 | handoff | 手动 | [15](0015-context-economy.html) |
| agent 刚说的话没看懂 | wait-what | 手动 | 本页 |
| 一次构建跑偏了，想改进 agent 的工作环境 | retro | 手动 | [16](0016-implement-review.html) |
| 代码难测、接缝别扭，有空时整理 | improve-codebase-architecture | 手动 | [18](0018-design-skills-wizard.html) |
| 想弄懂一个问题 | explain | 手动，先选 L1 到 L4 | [32](0032-explain.html) |
| 想系统学会一个主题 | learn-socratic | 说「教我」「考考我」 | [31](0031-learn-socratic.html) |
| 回答太长、抓不住下一步 | i-have-adhd | 手动，说 stop adhd mode 退出 | 本页 |
| 做 RAG、选向量库或分块策略 | rag-lifecycle | 自动 | [33](0033-rag-routing.html) |
| 用 pi-agent SDK 做二次开发 | dg-piagent | 自动 | [36](0036-piagent-concepts.html) |
| 命名、依赖方向、重试、复制、重构手法这一类判断 | books 里对应的那本 | 自动 | [37](0037-books.html) |

## 四个容易走错的地方

- **不要分拣 to-tickets 产出的票。** 它们本来就是 agent 可做的，triage 只处理不是你创建的 issue。
- **在协调者的聊天里问过几轮，不等于做过 grill。** 装了 Orca 时，写 ADR、to-spec、to-tickets 之前必须由 worker 走完访谈的分支，除非你明确说跳过。见 [21](0021-routing-gate.html)。
- **wayfinder 不要用在范围清楚的功能上。** 它最慢，是给一个会话装不下的项目准备的。
- **books 的触发词很宽。** 「重构」「重试」「可读性」都会命中，一个任务可能同时加载好几本。觉得上下文被占得太多，就在请求里点名要用哪一本。

## 几个只在本页出现的 skill

- **to-questionnaire** 只问你两件事：发给谁，你需要拿回什么。然后针对对方知道、你不知道的那部分写问卷，存成 `to-questionnaire-<主题>.md`。问题按重要性排序，每题只问一件事。
- **wait-what** 的正文只有一句：要求 agent 补上背景，换一种讲法。中文版仍写着用简化技术英语重述，这是翻译留下的一个问题，见 [38](0038-defects.html)。
- **i-have-adhd** 是一套临时的输出规则，第一行给下一步动作，多步工作编号，每轮重述状态，压住题外话。它和插件自带的 ste-80 风格是两回事，前者要你手动开启。

## 来源

1. [eng/ask-snow/SKILL.md](eng/ask-snow/SKILL.md)
2. [README.md：首次使用](README.md)
3. [eng/setup-snow-skills/SKILL.md](eng/setup-snow-skills/SKILL.md)
