---
part: 流程 skill 的系统设计
title: 这 27 个流程 skill 是一个系统：它要解决哪四种失败
lede: 把 engineering 和 productivity 下的 skill 当成 27 个互不相干的工具来记，是记不住的。它们是对 coding agent 四种典型失败方式的一套回答。
---

> [!KEY] 一次构建被切成几个阶段，阶段之间只靠耐久工件（词汇表、ADR、spec、票图、diff、PR 正文）交接；需要干净脑子的活派给全新上下文的子代理；决策留给人，事实交给 agent；最后由 retro 把教训写回环境。

## 要解决的四种失败

这组 skill 源自 mattpocock/skills，首版提交 `aa503fe` 从英文翻译进来，之后的 `9ea3a0b` 只做了改名：路由器改名为 ask-snow，初始化 skill 改名为 setup-snow-skills。流程的语义从翻译至今没有动过，所以下面的设计都是上游的原设计。

1. **做错东西。** 需求里的分歧没被问出来，agent 替人做了决定。
2. **上下文腐烂。** 长会话越过 smart zone（约 150k token）之后推理变钝；压缩又会丢掉「为什么」。
3. **跨会话失忆、术语漂移。** 今天说的 account 和明天说的不是一回事。
4. **环境不进化。** 同一个错误每次都要靠人指出来。

## 总体回答：一条主流程，每一步留下一件工件

| 步骤 | skill | 读什么 | 写下什么工件 |
|---|---|---|---|
| 1 敲定决策 | grill-with-docs | 代码库事实、你的回答 | GLOSSARY.md、docs/adr/*.md |
| 2 写规格 | to-spec | 当前对话、词汇表、ADR | spec issue |
| 3 拆票 | to-tickets | spec issue | 一组 ticket，每个声明被谁阻塞 |
| 4 构建 | implement 或 implement-spec | ticket、测试接缝 | 代码、分支、PR |
| 5 审查 | code-review | diff、CODING_STANDARDS.md、原始 spec | 两轴报告 |
| 6 交付 | pr | diff、测试输出、词汇表 | PR 正文 |
| 7 复盘 | retro | 这次会话的日志、仓库的检查配置 | 自动检查、编码规范、导航指针 |

每一行的「写下什么工件」就是下一行的「读什么」。后面的页面逐个讲这些工件是怎么设计的，这里先记住三件事：

- **工件比对话可靠。** 对话会被清空、被压缩；写进 issue 或文件的规格不会。
- **每个阶段用的上下文是新的。** implement-spec 的每张票、code-review 的两条轴，都是全新窗口的子代理。它们能工作，是因为需要的东西都在工件里。
- **系统有一份自己的写作规范。** `writing-for-agents` 规定了这些 skill 和工件该怎么写，后面反复会引用它。

## 这一组内部怎么分层

| 层 | skill | 作用 |
|---|---|---|
| 路由器 | ask-snow、PHASE-BOUNDARIES.md | 告诉人当前处境该用哪个 skill，阶段之间该怎么处理上下文 |
| 配置 | setup-snow-skills | 每个仓库运行一次，写出 tracker、标签、领域文档三份配置 |
| 原语 | grilling、domain-modeling、codebase-design、tdd | 被其他 skill 调用的方法，不单独成流程 |
| 阶段入口 | grill-with-docs、to-spec、to-tickets、implement、implement-spec、triage、wayfinder、retro | 人手动调用，每个对应一个阶段 |
| 辅助 | research、prototype、wizard、handoff、to-questionnaire、wait-what | 在特定缺口出现时才用 |

## 来源

1. [eng/ask-snow/SKILL.md：主流程、入口匝道、独立 skill](eng/ask-snow/SKILL.md)
2. [eng/ask-snow/PHASE-BOUNDARIES.md：一手来源与二手来源](eng/ask-snow/PHASE-BOUNDARIES.md)
3. 提交 `aa503fe`（首版翻译）与 `9ea3a0b`（改名），见 `git log --oneline -- skills/engineering`
