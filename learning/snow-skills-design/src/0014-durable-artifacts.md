---
part: 流程 skill 的系统设计
title: 五种耐久工件：词汇表、ADR、spec、票、agent 简报各自怎么写、为什么这么写
lede: 阶段之间靠文件交接，所以这些文件的格式就是系统接口的定义。它们的共同原则只有一条：宁可写得粗一点，也要几个星期后仍然成立。
---

> [!KEY] 工件写行为、写契约、写决策，不写文件路径、行号和实现步骤。因为一份 issue 可能在队列里躺几周，其间代码会变，而拿到它的 agent 无论如何都会重新探索一遍代码库。

## 词汇表 GLOSSARY.md：有主见的术语表

```markdown
# {Context Name}

{一两句话：这个上下文是什么、为什么存在。}

## Language

**Order**:
{一两句话描述这个术语}
_Avoid_: Purchase, transaction

**Invoice**:
A request for payment sent to a customer after delivery.
_Avoid_: Bill, payment request
```

四条规则，每条都对应一种常见的词汇表失败方式：

- **要有主见。** 同一个概念有多个说法时，挑出最好的一个，其余全部列进 `_Avoid_`。一份列出所有同义词的词汇表，等于没有统一语言。
- **定义要紧。** 最多一两句，定义它*是*什么，不是它*做*什么。
- **只收本上下文特有的术语。** 超时、错误类型这类通用编程概念不收，哪怕项目里到处在用。
- **文件惰性创建。** 第一个术语敲定时才建文件，所以不会出现空壳。

domain-modeling 是维护它的 skill，而且只负责改、不负责读：原文特意区分「读 GLOSSARY 取词是任何 skill 都能做的一行习惯」，它管的是你要改模型的时刻。它做四件事：你的用词和词汇表冲突时当场指出；把模糊的词磨尖；编一个具体场景来压测定义；和代码交叉核对。

## ADR：三条都满足才写

ADR 的模板只有一个标题加一到三句话。原文说：「价值在于记录做出了一个决策以及为什么，不在于填满小节」。Status、备选方案、后果这些小节都是可选的，大多数 ADR 用不上。

什么时候写？三个条件必须同时为真：

1. **难以逆转**：之后改主意的成本可观。
2. **没有上下文会让人惊讶**：未来的读者会看着代码问「他们到底为什么这么做」。
3. **真实权衡的结果**：存在真实的备选，你出于具体理由选了其中一个。

容易逆转的，跳过，到时逆转就是了；没人会问为什么的，不用写；没有真实备选的，除了「做了显然的事」没什么可记。

什么算数，文件列了七类：架构形状、上下文之间的集成模式、带锁定的技术选型（换掉要花一个季度的那种，不是每个库）、边界与范围决策、对显然路径的刻意偏离、代码里看不见的约束、否决理由不显而易见的落选备选。倒数第二类的价值在于防止下一个人去「修」一个刻意为之的东西。

## spec：七节模板，唯一的人工确认点是接缝

to-spec 把当前对话综合成一份 spec，发布到 tracker。它明说「不要访谈用户；只综合你已经知道的东西」，前提是 grill 已经在同一个窗口里做完。模板有七节：

| 节 | 内容 |
|---|---|
| 问题陈述 | 用户面临的问题，从用户视角写 |
| 方案 | 解法，同样从用户视角写 |
| 用户故事 | 「极为详尽」的编号列表，格式是「作为、我希望、以便」 |
| 实现决策 | 要改的模块和接口、技术澄清、schema 变更、API 契约 |
| 测试决策 | 什么算好测试、哪些模块要测、代码库里类似测试的先例 |
| 范围外 | 明确不做的事 |
| 补充说明 | 其他 |

它写了三处取舍：

- **不写文件路径和代码片段**，「它们很快就会过时」。唯一的例外是原型产出的、比文字更精确地编码了一个决策的片段，比如状态机或 schema，可以裁剪后内联进相关决策。
- **只在一个地方停下来问你**：测试接缝。「尽量用最高的接缝」，「代码库上跨的接缝越少越好，理想的数量是一」。
- **发布就打 `ready-for-agent` 标签**，不经过 triage，因为它是 agent 按规格产出的。

## 票和 agent 简报：讲行为，不讲步骤

to-tickets 的本地票只有三样东西：

```markdown
# <NN>: <Ticket 标题>

**要构建什么：** 这个 ticket 让什么端到端行为跑起来，从用户视角描述，不是逐层实现的清单。

**被谁阻塞：** 卡住这个 ticket 的那些 ticket 的编号/标题，或"无（可立即开工）"。

**Status:** ready-for-agent

- [ ] 验收标准 1
- [ ] 验收标准 2
```

每张票是一个**曳光弹式的垂直切片**：穿透 schema、API、UI、测试各层的一条窄路径，能独立演示，并且装得进一个全新的上下文窗口。预先重构排在最前面，口号是「先把改动变容易，再做那个容易的改动」。

triage 产出的 agent 简报把同一套原则写得最清楚，它的第一节标题就是「耐久优先于精确」：

| 写法 | 好 | 坏 |
|---|---|---|
| 指明要改的东西 | `SkillConfig` 类型应接受一个可选的 `schedule` 字段 | 打开 src/types/skill.ts，在第 42 行加一个字段 |
| 描述行为 | 运行 `/triage` 不带参数时，应看到需要关注的 issue 摘要 | 在主处理函数里加一个 switch 语句 |
| 验收标准 | `gh issue list --label needs-triage` 返回已完成初始分类的 issue | triage 应该正常工作 |

简报还有两节固定内容：**范围外**（防止 agent 镀金或顺手改了相邻特性）和**当前行为与期望行为**（对 bug 是现状，对 PR 是这份 diff 还剩什么要做）。

> [!NOTE] 代价：每个拿到工件的 agent 都要重新探索代码。implement-spec 为此提供了一个可选的缓解办法：先用一个探索子代理把相关代码和外部文档读一遍，笔记存到仓库外的一个目录，后面的 implementer 共用。

## 已核实的两个问题

- **父 spec 也会进 AFK 队列。** to-spec 给 spec issue 打 `ready-for-agent`，to-tickets 给每张子票打的也是这个标签，而这个标签的含义是「规格完整，可交给 AFK agent」。于是父 spec 自己看起来也像一张可以领的票。orchestra-auto 只好额外加一条守卫，要求派发的对象「属于单张原子票而非多票父特征图」。
- **中文票模板和本地 tracker 自己的约定不一致。** `issue-tracker-local.md` 规定阻塞关系写成 `Blocked by: NN` 行，to-tickets 的模板却用中文标签「被谁阻塞」。

## 来源

1. [eng/domain-modeling/GLOSSARY-FORMAT.md](eng/domain-modeling/GLOSSARY-FORMAT.md)
2. [eng/domain-modeling/ADR-FORMAT.md：模板、何时提议 ADR、什么算数](eng/domain-modeling/ADR-FORMAT.md)
3. [eng/domain-modeling/SKILL.md](eng/domain-modeling/SKILL.md)
4. [eng/to-spec/SKILL.md：流程与模板](eng/to-spec/SKILL.md)
5. [eng/to-tickets/SKILL.md：垂直切片规则与本地票模板](eng/to-tickets/SKILL.md)
6. [eng/triage/AGENT-BRIEF.md](eng/triage/AGENT-BRIEF.md)
7. [eng/implement-spec/SKILL.md 第 2 步：探索子代理](eng/implement-spec/SKILL.md)
