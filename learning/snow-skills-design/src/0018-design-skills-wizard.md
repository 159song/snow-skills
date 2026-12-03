---
part: 流程 skill 的系统设计
title: 设计类 skill 与 wizard：一套词汇、一次勘察、一个一次性原型、一段冻结的库
lede: codebase-design、improve-codebase-architecture、prototype、wizard 四个 skill 各自有一个很具体的内部设计，它们也是整套插件里「把方法固化成结构」最明显的例子。
---

> [!KEY] codebase-design 提供词汇，improve-codebase-architecture 用这套词汇做勘察，prototype 用一次性代码回答一个设计问题，wizard 把「只有人能做的步骤」固化成一段带进度和确认的 bash 脚本。

## codebase-design：先统一词，再谈设计

它的第一条规矩是「精确使用这些术语，不要换成 component、service、API 或 boundary。语言一致就是全部意义所在」。

| 术语 | 含义 | 不要说 |
|---|---|---|
| Module | 任何有 interface 和实现的东西，刻意不限定规模 | unit、component、service |
| Interface | 调用方要正确使用模块必须知道的**一切**：签名，加上不变量、顺序约束、错误模式、必需配置、性能特征 | API、signature |
| Depth | interface 处的 leverage：每学一个单位的 interface 能驱动多少行为 | 实现行数之比 |
| Seam | 无需原地编辑就能改变行为的位置，也就是 interface 所在的地方 | boundary |
| Adapter | 在 seam 处满足 interface 的具体事物，描述角色而不是实体 | |
| Leverage | 调用方从深度得到的东西 | |
| Locality | 维护者从深度得到的东西：变更、bug、知识和验证集中在一处 | |

深模块是小 interface 加大实现；浅模块反过来。它专门列了一节「被否决的框架」，解释为什么不采用几种常见说法：

- **不把深度定义为实现行数与 interface 行数之比**，因为那「会奖励给实现注水」。
- **不把 interface 等同于 TypeScript 的 interface 关键字或类的公开方法**，太窄。
- **不说 boundary**，因为它和 DDD 的 bounded context 撞义。

三条原则，每条都配了一个可操作的检验：

1. **删除测试。** 想象删掉这个模块。复杂度消失了，它就是透传层；复杂度在 N 个调用方那里重新出现，它就在挣自己的饭钱。
2. **interface 就是测试面。** 调用方和测试穿过同一个 seam；想测到 interface 之内，说明模块的形状大概率不对。
3. **一个 adapter 意味着假想的 seam，两个才是真 seam。** 除非真有东西跨它变化，否则不要引入 seam。单 adapter 的 seam 只是间接层。

DEEPENING.md 把依赖分成四类，类别决定深化后的模块怎么测：进程内的依赖永远可深化，不需要 adapter；本地可替换的（用 PGLite 替 Postgres）用测试替身；远程但自有的服务在 seam 处定义 port，生产用 HTTP adapter，测试用内存 adapter；真外部的第三方用 mock adapter。深化之后，浅模块上的旧单元测试要**删掉**，而不是叠在新测试上面。

DESIGN-IT-TWICE.md 是探索备选 interface 的办法：并行开 3 个以上子代理，每个拿不同的设计约束（最小化 interface、最大化灵活性、为常见调用方优化、按 ports & adapters 设计），各自产出一个截然不同的 interface，然后按深度、局部性和 seam 位置比较，最后「要有主见」地给出推荐，「用户要的是一个鲜明的判断，不是一份菜单」。

## improve-codebase-architecture：先定去哪看，再看

它要找出**深化机会**，也就是把浅模块变深的重构候选。流程有三步。

1. **探索。** 扫描之前先定范围，理由是 YAGNI：深化一个模块的回报在于让它未来的变更更容易，所以近期改动多的地方回报最高。你点名了方向就照办；否则回看一大段 `git log` 找反复出现的文件和区域。然后派一个全新上下文的子代理「有机地」走代码库，记下感到摩擦的地方：哪里要在许多小模块间跳来跳去，哪里 interface 几乎和实现一样复杂，哪里纯函数只是为了可测试才被提取出来、而真正的 bug 藏在它们怎么被调用里。对怀疑是浅的东西做删除测试。
2. **HTML 报告。** 写到系统临时目录，「别让任何东西落进仓库」。每个候选一张卡片：涉及文件、问题、方案、用 locality 和 leverage 解释的收益、并排的 before 和 after 图、推荐强度（Strong、Worth exploring、Speculative）。报告阶段「先不要提出 interface」，写完只问一句「这些里面你想探索哪一个？」
3. **拷问循环。** 你选定之后才加载 grilling，一起走决策树。如果你以一个站得住的理由否决了候选，它才提议写一条 ADR，目的是「让未来的架构 review 不再重复建议它」。

> [!NOTE] 取舍：报告和拷问分成两步，是因为在你选定之前提 interface 是浪费。代价是报告只是候选清单，真正的设计工作发生在第三步，或者转交给 codebase-design 的 design-it-twice。

## prototype：问题决定形态

原型是「用来回答一个问题的一次性代码」，所以第一步是判断要回答哪个问题：

| 问题 | 分支 | 产物 |
|---|---|---|
| 这个逻辑或状态模型对不对 | LOGIC.md | 一个可分享的单文件 HTML，有自由操作的按钮和分步走查 |
| 这东西应该长什么样 | UI.md | 同一条路由上的多个截然不同的变体，用 `?variant=` 切换 |

**逻辑原型有一条不显眼但关键的设计**：把回答问题的那部分逻辑写成一个纯模块，不碰 DOM，页面调用它、没有反向数据流。形态按问题选：离散事件用 reducer，合法动作本身是问题的一部分就用状态机。周围的页面是一次性的，这个模块不是，问题有了答案之后它可以整块搬进真实代码库。

**UI 原型优先挂在现有页面上。** 原文说「UI 原型在顶着真实应用环境时远比孤立时好判断」，而孤立的一次性路由是个真空，每个变体单独看都不错；「空路由会藏住有内容的路由本会暴露的设计问题」。变体默认 3 个，最多 5 个，而且必须在结构上不同。

两个分支共用的规则：一眼看得出是原型、一条命令能启动、默认不持久化、不写测试、每次操作后把状态亮出来。完成后把结论折进真实代码，原型本身归档到 main 之外的一次性分支，并在实现 issue 上留指针。理由是留在 main 上的变体组件和切换器「烂得很快，还会迷惑下一个读者」。

## wizard：一段冻结的库加一段现写的流程

wizard 生成交互式 bash 脚本，带人走完只有人能做的手动步骤。它的模板 `template.sh` 从上到下分成两截，用一行 `STAGES` 标记隔开。

**标记以上是库，绝不手改。** 它提供这些函数，每个都处理了一个实际问题：

- `_existing`：读出 `.env` 里某个键现有的值。`ask` 和 `ask_secret` 用它把已有值作为默认值，重跑时按回车就保留，所以脚本可以断点续跑。遇到含转义或 `$` 的值它拒绝解码，宁可再问一次。
- `write_env`：幂等地更新 `.env` 里的一行，新文件以 0600 权限创建，已有的文件保留原权限。
- `set_secret`：`gh` 不可用或未登录时不报错退出，而是把这一项记进「仍需手动完成」的清单，收尾时统一提醒。

**标记以下是作者写的部分。** 每个阶段一个 `stage`，一屏只留当前步骤。

所有阶段都包在 `run_wizard` 这个函数里，最后一行才调用它。模板里的注释解释了原因：bash 会在第一次提示之前解析完整个文件，所以运行途中编辑脚本不会把它弄坏。

agent 的职责因此被限定得很窄：读仓库弄清每个手动步骤和每个要捕获的值，给你看过排好序的阶段列表，然后把阶段填进模板。它不自己端到端运行脚本（脚本会打开浏览器并阻塞在人的输入上），只做静态走查：`bash -n`，有 shellcheck 就跑一下，再逐个核对每个 `set_secret` 的名字和 CI 里 `secrets.*` 的引用是否一致。

## 来源

1. [eng/codebase-design/SKILL.md](eng/codebase-design/SKILL.md)
2. [eng/codebase-design/DEEPENING.md](eng/codebase-design/DEEPENING.md)
3. [eng/codebase-design/DESIGN-IT-TWICE.md](eng/codebase-design/DESIGN-IT-TWICE.md)
4. [eng/improve-codebase-architecture/SKILL.md](eng/improve-codebase-architecture/SKILL.md)
5. [eng/prototype/SKILL.md、LOGIC.md、UI.md](eng/prototype/SKILL.md)
6. [eng/wizard/SKILL.md](eng/wizard/SKILL.md)
7. [eng/wizard/template.sh](eng/wizard/template.sh)
