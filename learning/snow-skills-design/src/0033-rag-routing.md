---
part: rag-lifecycle
title: rag-lifecycle 的设计：先判断阶段，再用四条硬规则约束住一个容易过时的话题
lede: RAG 的资料多、变化快，模型名和价格几个月就过期一次。这个 skill 的入口不教你选哪个向量库，它做的是另一件事：把你归到一个阶段，再用几条不会过时的规则框住接下来的讨论。
---

> [!KEY] 第 0 步永远是判断阶段：设计、构建、生产，或者只是评测。阶段决定用哪个工具、查哪一章、以什么收尾。完成判据是一句话：你能说出用户处在哪个阶段、下一步打开哪一章。

## 要解决的问题

RAG 的工作横跨三个性质很不一样的阶段，资料量又大：43 篇指南，15 章的生产检查清单，外加三个工具。如果 agent 一上来就翻资料，要么在错误的阶段给出建议，要么把大量无关内容读进上下文。

这个 skill 由两部分合并而来：rag-architect 和 rag-skills 的指南（翻译收录），加上《生产级 RAG 系统》的 15 章生命周期，后者成了组织前者的骨架。仓库根目录那份 PDF 就是它的源材料。

## 阶段路由

| 你的处境 | 阶段 | 动作 |
|---|---|---|
| 还没有系统，或者要推翻重来 | 设计时 | 走工具链：语料分析、管线设计、检索评测 |
| 架构已定，在实现某个环节 | 构建期 | 按章节地图打开对应那一章的指南 |
| 已上线或准备上线 | 生产期 | 按检查清单过相关的章 |
| 任何阶段对质量有疑问 | 评测 | 用评测器拿到数字，定位到章再改 |

判断不出阶段时，先问需求八问，见第 01 章的指南。

## 目录为什么按 15 章编号

guides 下的子目录是 `01-requirements` 到 `15-deployment`，编号对应 PDF 的章：需求、数据模型、摄取、分块、embedding、索引、检索、重排、上下文构建、生成、引用、评测、安全、可观测、部署。查一个具体环节时，编号本身就是索引。

有两章没有单独的目录：第 05 章 embedding 的内容就是入口里的那张档位表，基准方法论放在 references 里；第 10 章生成的内容分散在第 09、11、12 章的指南和检查清单里。

同一个阶段的问题还分两类，放在不同的位置：指南讲怎么做，`references/production_checklist.md` 是上线和重大变更时逐项勾选的清单。

## 四条硬规则

这四条是入口里标成「硬规则」的部分，也是这个 skill 里最不容易过时的内容。

1. **不把模型名和厂商价格当作现行事实。** 入口只给档位表：快速自托管、均衡开源、质量 API、代码专用，每档点一个当前世代的例子，并要求去供应商页面核实。成本模型用占位表，列出「模型、每百万 token 的价格（待核实）、维度、截至日期」，让用户填实时数字。选型标准是耐用的，美元数字不是。
2. **每个设计以一次评测收尾。** 没跑过评测的 RAG 设计只是假设，不是交付物。
3. **分块由语料决定。** 选策略之前先在真实文档上跑分块优化器。
4. **权限与版本只存在事实层。** 多租户或访问控制的需求一出现，权限数据就放进事实层，检索时过滤；向量索引是可以整体重建的派生物，永远不当权限的事实来源。

第一条的理由写在 references 里：embedding 模型和向量库的报价几个月就过期。基准方法那份文件的开头自带一条时效警告，注明它是哪一年的快照。

## 两层架构图

`references/architecture.md` 用一张 Mermaid 图画了两层，上层是这个 skill 自己怎么路由，下层是一个真实 RAG 系统的 15 章生命周期。读图的要点有三条：

- **两个唯一入口。** skill 这一侧一切都从阶段路由进；系统那一侧，权限和版本的唯一事实来源是事实层（System of Record，比如 Postgres）。
- **单向派生。** 向量索引只从事实层派生出来。在线管线取内容走索引，验权限必须回到事实层，图上画的是一条「引用重新授权」的虚线。
- **横切的两块。** 安全横切整条在线管线，访问控制的过滤做在检索入口，不是事后补丁；评测的回归门禁卡住部署，部署时的 Shadow 和 Canary 对比结果进入可观测。

工具链上画了一个自环，代表下一页讲的验证循环。

## 与其他部分的关系

它是纯知识包，不在编排流程里。orchestra-auto 的路由表没有指向它的分支。它是模型调用的 skill，description 里列的触发场景是：设计 RAG 管线、选分块、embedding 或向量库、搭企业级 RAG、RAG 上生产或上线后的安全、可观测、评测、排障、降本。

## 来源

1. [skills/rag-lifecycle/SKILL.md](skills/rag-lifecycle/SKILL.md)
2. [skills/rag-lifecycle/references/architecture.md](skills/rag-lifecycle/references/architecture.md)
3. [skills/rag-lifecycle/references/production_checklist.md](skills/rag-lifecycle/references/production_checklist.md)
4. [skills/rag-lifecycle/references/embedding_model_benchmark.md](skills/rag-lifecycle/references/embedding_model_benchmark.md)
5. [README.md：来源与致谢](README.md)
