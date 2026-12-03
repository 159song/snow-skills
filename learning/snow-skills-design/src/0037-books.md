---
part: books
title: books 的设计：同一份规则存三种密度，入口用中文，正文保留英文
lede: 14 本书各成一个 skill。它们的结构完全一样，设计只有两个决定：把规则分成三档按需加载，以及只翻译入口、不翻译规则本身。
---

> [!KEY] 每本书的 SKILL.md 只有 13 行，是一份加载指引：默认读 mini，上下文预算紧张时读 nano，mini 撑不住当前的权衡时才查 full。三档的正文都是上游的英文原文。

## 要解决的问题

把经典工程书的决策规则交给 agent 用，同时不能每触发一本书就把十几 KB 塞进上下文，更不能让 14 本书同时触发时把窗口占满。

这 14 本来自 ciembor/agent-rules-books 的 v0.6，MIT 许可。它们是社区提炼的规则集，不是原书的替代品。

## 三档加载

每本书一个目录，固定四个文件：

```text
books/clean-code/
  SKILL.md            中文入口：description 加三档加载指引，本仓库重写
  clean-code.mini.md  默认档：核心决策规则
  clean-code.nano.md  精简档：上下文预算紧张时的兜底
  clean-code.md       full 档：完整参考，仅在深入权衡时查阅
```

以《代码整洁之道》为例，三档的大小分别是 3.8 KB、1.2 KB 和 13.9 KB。全部 14 本合计，nano 一档 32 KB，mini 一档 87 KB，full 一档约 277 KB。

三档的写法也不一样。nano 读起来像一张检查清单：一句「要纠正的主要偏向」，几条决策规则，几条触发规则，最后是四个问句组成的检查表。mini 开始按主题分节展开；full 的开头写着它定义的是强制性的工作规则，然后在每一节里给出正反两面的代码示例。

SKILL.md 本身只有 0.8 KB 左右，description 常驻上下文，规则正文只在触发之后才读。这是渐进披露用在「同一份知识的不同密度」上：大部分任务付 mini 的代价，只有需要深入权衡时才付 full 的代价。

> [!NOTE] 取舍：只保留一档都不合适。只留 full 太贵，只留 nano 不够用。代价是「预算紧张」没有可操作的判据，什么时候改读 nano 全凭 agent 自己判断。

## 入口用中文，正文保留英文

每本书的 SKILL.md 是这个仓库重写的：description 和触发词都是中文，为的是和其他 skill 的触发体验保持一致。三档规则正文保持上游的英文原文。

books/AGENTS.md 给的理由是：密集的规则翻译之后容易失真。不翻译还省下了维护成本，而且仓库已经声明不再和上游同步。

> [!PITFALL] 代价和两处措辞问题。
>
> - 给中文用户解释规则时，agent 得当场翻译，引用到中文回答里时术语容易前后不一致。full 档开头那句「本文件定义本仓库的强制性工作规则」，原本是写给常驻的 AGENTS.md 的，在这里被当作按需参考来加载，口吻有些错位。
> - AGENTS.md 说规则正文有「370KB+」，实测 full 一档约 277 KB，三档合计约 396 KB。
> - SKILL.md 说内容是「冻结副本」，AGENTS.md 和 README 说的是「已独立演进」。

## 什么时候会触发，以及一个使用上的提醒

14 个 description 都列了触发词：命名、小函数、可读性；依赖规则、用例边界；熔断器、舱壁、超时、重试；复制、分区、一致性……这些词很宽，一个普通的任务可能同时命中几本，各自加载一份 mini。觉得上下文被占得太多时，在请求里直接点名要用哪一本。

有三组书容易混：

- DDD 的三本：蓝皮书讲战略设计，怎么划限界上下文；红皮书讲战术实现，怎么写聚合和事件；精粹是轻量的入门版。
- refactoring 和 refactoring-guru：前者讲怎样安全地改，小步、行为不变；后者讲改什么，哪种坏味道配哪种手法。
- clean-code、code-complete、a-philosophy-of-software-design：粒度不同，分别是行、子程序、模块。前两者推崇小函数，第三本反对过浅的模块，之间有张力，按当前问题的粒度选。

## 来源

1. [books/AGENTS.md](books/AGENTS.md)
2. [books/clean-code/SKILL.md](books/clean-code/SKILL.md)
3. [books/clean-code/clean-code.nano.md、mini.md、clean-code.md](books/clean-code/clean-code.nano.md)
4. [README.md：收录内容与来源](README.md)
