---
part: 流程 skill 的系统设计
title: 前沿：同一个调度思路，用在问题、决策和票三个尺度上
lede: grilling 一轮问哪些问题、implement-spec 接下来派哪张票、wayfinder 这个会话解决哪张决策票，用的是同一条规则。看懂一次，三个 skill 就都看懂了。
---

> [!KEY] 前沿（frontier）是「前置条件已经全部满足、现在就能动手」的那一组节点。每一轮把整个前沿处理完，处理结果会让新的节点进入前沿，直到前沿为空。

## 尺度一：grilling 里的问题

grilling 把一次访谈映射成一棵**设计树**：每个决策都会分支出依赖它的其他决策。它不是想到什么问什么，而是按轮推进：

```text
❓ Q1 - 限流维度：按 IP、按账号，还是两者都限？
➡️ 两者都限：IP 防撞库，账号防定向爆破
---
❓ Q2 - 超限响应：返回 429 加 Retry-After？
➡️ 是
```

- **一轮问完整个前沿。** 前沿是所有前置条件都已敲定的决策。只有 Q1 敲定之后，「计数器存在哪里」才进入前沿，所以它属于第二轮。
- **每个问题附推荐答案**，措辞让你回一个「是」就能接受。
- **事实归 agent。** 前沿上的问题如果需要环境里的事实（部署了几个副本、某个接口现在返回什么），派一个全新上下文的子代理去查，不问你，也不因此卡住其他问题。决策才留给你。
- **完成判据**有两条：前沿为空，并且你确认已经达成共同理解。在那之前不据此动手。

## 尺度二：to-tickets 和 implement-spec 里的票

to-tickets 把 spec 拆成一组 ticket，每张票声明**被谁阻塞**。于是票构成一张有向图，前沿是「阻塞方全部完成的票」。

implement-spec 就是围绕这张图调度的：

1. 读 spec 和票图，算出前沿。
2. 前沿上的每张票派一个 implementer 子代理，各自在自己的 worktree 和分支上，后台运行。
3. 一张票完成，由 merger 子代理合入集成分支。
4. 合并可能改变前沿（新票的阻塞方都完成了），回到第 2 步。
5. 所有票完成后，在集成分支上跑一次 code-review。

拆票时有一条专门的考问：「阻塞边对不对：每个 ticket 是否只依赖真正卡住它的 ticket？」多写一条阻塞边，就少一分并行；少写一条，两个 implementer 就会撞车。

> [!NOTE] 例外：宽重构。重命名一个全库都在用的符号，没有任何垂直切片能保持测试绿着落地。to-tickets 规定这种改动按扩张、收缩来排：先在旧形态旁边加新形态（一张票），再按目录分批迁移调用点（每批一张票，都被扩张票阻塞），最后删掉旧形态（被所有迁移票阻塞）。

## 尺度三：wayfinder 里的决策票

工作大到一个会话装不下时，wayfinder 在 issue tracker 上画一张地图：一个带 `wayfinder:map` 标签的 issue，它的子 issue 是一张张决策票。这里的规则最完整，因为要跨多个会话、还可能有多个会话并行：

- **前沿**是「未关闭、未阻塞、未被认领的子 issue」。
- **认领就是并发锁。** 认领的方式是把票分配给自己，而且必须是这个会话的第一个写操作。并发的会话看到票已有受理人，就会跳过。
- **阻塞用 tracker 原生的依赖关系**，为的是让人不打开地图也能在 tracker 界面里看见哪些票可拿。
- **每个会话最多解决一张非 research 票。** research 票由后台子代理并行解决。
- **建票分两遍。** 先把所有票建出来，第二遍再连阻塞边，因为 issue 要先有真实 id 才能互相引用；如果先写占位的 `#<n>`，tracker 会把它自动链接到一个不相干的 issue。

地图刻意不完整。看不清的部分叫**战争之雾**，记在地图的 Not yet specified 小节里。该开票还是该记成雾，判据是「现在能不能把问题陈述得足够精确」，而不是「现在能不能回答它」：问题已经锐利就该开票，哪怕它还被阻塞；还说不锐利的不要预先切成票。

## 为什么是同一个词

writing-for-agents 把这类词叫**引导词**：它已经活在模型的预训练里，作为一个 token 被反复使用，逐渐积累出一个分布式的定义，用最少的 token 锚定一整片行为。原文举的例子就是 lesson、fog of war、tracer bullets。

我的推断：把「只处理依赖已满足的节点，并行处理完整个就绪集合」这一套拓扑调度，原样用在问题、决策和构建三个层面，学一次就够，三个 skill 的行为也因此彼此一致。

> [!PITFALL] 已核实的缺陷：中文票的阻塞关系 orchestra-auto 认不出。to-tickets 的本地票模板把阻塞方写成 `**被谁阻塞：**`，把「无」写成 `无（可立即开工）`，用的是全角括号。而 orchestra-auto 的 chain.py 里，`BLOCKED_BY` 这个正则只认 `blocked by`、`阻塞于`、`依赖` 三种写法，`NO_BLOCKERS` 只认半角括号。我实际跑过：模板里的两种写法都匹配不上。后果是自阻塞、未知的阻塞方、阻塞成环这三项检查，在按中文模板写的本地票上不会报任何错。

## 来源

1. [prod/grilling/SKILL.md](prod/grilling/SKILL.md)
2. [eng/to-tickets/SKILL.md：垂直切片、宽重构、考问用户](eng/to-tickets/SKILL.md)
3. [eng/implement-spec/SKILL.md：九个步骤](eng/implement-spec/SKILL.md)
4. [eng/wayfinder/SKILL.md：地图、Ticket 类型、战争之雾、调用](eng/wayfinder/SKILL.md)
5. [prod/writing-for-agents/SKILL.md：引导词一节](prod/writing-for-agents/SKILL.md)
6. [oa/scripts/chain.py 第 183–195 行：BLOCKED_BY 与 NO_BLOCKERS](oa/scripts/chain.py)
