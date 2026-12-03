---
part: skill 的结构与写法
title: skill 的解剖：一个目录里有什么，谁能调用谁
lede: 46 个 skill 的目录结构几乎一样，但「谁能调用谁」有一条贯穿全局、却没有写在任何一处的规则。看懂这条规则，就知道为什么有的 skill 正文只有一句话。
---

> [!KEY] 凡是被别的 skill 用「调用 Skill 工具运行 X」点名的 X，都是模型调用的 skill。用户调用的 skill 别的 skill 调不到，所以需要被共享的方法必须做成模型调用，再给它们套一个用户调用的薄包装当入口。

## 一个 skill 由什么组成

```text
skills/engineering/tdd/
  SKILL.md            入口：frontmatter 加正文
  tests.md            细节放在旁边的文件里，正文用链接指过去
  mocking.md
  agents/openai.yaml  Codex 界面用的显示名和简介
```

frontmatter 里出现的键：

| 键 | 多少个 skill 在用 | 作用 |
|---|---|---|
| `name` | 全部 | 必须等于目录名。Claude Code 里的命令名是 `snow-skills:<name>` |
| `description` | 全部 | 模型调用的 skill：写给模型看的触发条件。用户调用的 skill：写给人看的一行摘要 |
| `disable-model-invocation: true` | 17 个 | 只允许人手动调用 |
| `license` | 15 个 | books 的 14 本和 i-have-adhd，都来自 MIT 许可的上游 |
| `argument-hint` | 3 个 | explain、handoff、learn-socratic，在命令行里提示参数 |
| `metadata` | 2 个 | pr 记录出处（来自 Humanlayer 的 show-me），i-have-adhd 记录标签 |

SKILL.md 是入口而不是完整规程。tdd 的 SKILL.md 只有 38 行，示例和 mock 指南分别在 tests.md 和 mocking.md 里。这条原则来自 writing-for-agents 的信息层级，下一页细讲。

## 两种调用方式，两种代价

| | 模型调用 | 用户调用 |
|---|---|---|
| 做法 | 不写 `disable-model-invocation`；openai.yaml 不写 policy | frontmatter 写 `disable-model-invocation: true`；openai.yaml 写 `allow_implicit_invocation: false` |
| 谁能触发 | 模型自己判断场景触发，其他 skill 也能加载它；你当然也可以手动输入 | 只有你手动输入命令 |
| description 写给谁 | 模型：带上触发分支和适用场景 | 人：一行摘要，不带触发词 |
| 付的是哪种代价 | 上下文负载：description 每一轮都占 token 和注意力 | 认知负载：你得记得它存在 |

选择规则只有一句，出自 SKILL-MECHANICS.md：「只有当 agent 必须能自主触达这个 skill，或其他 skill 必须触达它时，才选模型调用。如果它只会被手动触发，就做成用户调用，不付上下文负载。」

engineering 和 productivity 里共 26 个流程 skill，按这条规则划分的结果：

- **模型调用（11 个）**：grilling、domain-modeling、codebase-design、tdd、code-review、research、prototype、pr、wizard、diagnosing-bugs、writing-for-agents。全是原语或参考。
- **用户调用（15 个）**：ask-snow、setup-snow-skills、grill-with-docs、grill-me、to-spec、to-tickets、implement、implement-spec、triage、wayfinder、improve-codebase-architecture、retro、handoff、to-questionnaire、wait-what。全是阶段入口或带副作用的动作。

全仓库带 `disable-model-invocation: true` 的是 17 个，在上面 15 个之外还有 explain 和 i-have-adhd。

用户调用的 skill 一多就记不住，这份认知负载由**路由式 skill** 收回：ask-snow 把其他 skill 各是什么、何时用哪个列成一张图。但它只能提示，不能触发，因为它自己就是用户调用的，没有 description，除了人以外谁也触达不了它。

## 没有写出来的那条规则

我核对了每一个「调用 Skill 工具运行 X」的地方，被点名的 X 全是模型调用的 skill：

| 调用方 | 它加载的原语 |
|---|---|
| grill-with-docs | grilling、domain-modeling |
| grill-me | grilling |
| triage | grilling、domain-modeling |
| wayfinder | grilling、domain-modeling、research、prototype |
| improve-codebase-architecture | codebase-design、grilling、domain-modeling |
| implement | tdd、code-review |
| implement-spec | tdd、code-review |
| tdd | codebase-design，只当参考查阅 |
| retro | writing-for-agents |

这不是巧合，而是调用方式的必然结果：一个用户调用的 skill，别的 skill 根本加载不了。

最说明问题的细节是：implement-spec 的 implementer 直接调用 tdd，而不是 `/implement`。implement 的正文才 17 行，本来很适合被复用，但它是用户调用的，所以 implement-spec 只能把 implement 里那句「调用 tdd」自己再写一遍。

## 薄包装：正文只有一句话的 skill

```markdown
---
name: grill-with-docs
description: 一场无情的访谈，用来打磨计划或设计，并在此过程中同步创建文档（ADR 和词汇表）。
disable-model-invocation: true
---

调用 Skill 工具两次，分别是 "grilling" 和 "domain-modeling"。
```

grill-me、wait-what 的正文同样只有一句。按整个文件的行数算，research 是 12 行，implement 是 17 行。它们薄是有意的：

- 访谈的方法只写在 grilling 一处，grill-me、grill-with-docs、triage、wayfinder 用的是同一份。如果把规则复制进各个入口，四处的规则迟早会分叉，这违反单一事实来源。
- 「有状态」和「无状态」的区别只在于有没有同时加载 domain-modeling，也就是会不会就地写词汇表和 ADR。
- 包装器给了人一个好记的命令名，而它自己的 description 不常驻上下文，不付上下文负载。

## 什么时候该把一个 skill 拆出来

SKILL-MECHANICS.md 给的条件是：当某一段内容有一个你确实会在提示里用到的独立引导词，或者另一个 skill 必须触达它时，拆出一个模型调用的 skill。代价是新的 description 会常驻上下文，所以这份独立触达必须物有所值。

> [!PITFALL] 一个已核实的维护缺口：调用策略在两端各写了一份，17 对 `disable-model-invocation` 和 `allow_implicit_invocation` 现在完全一致，但没有测试比对它们。另外 SKILL-MECHANICS.md 只讲了 Claude Code 的字段，Codex 那一半的规则只写在 skills/explain/AGENTS.md 里。

## 来源

1. [prod/writing-for-agents/SKILL-MECHANICS.md](prod/writing-for-agents/SKILL-MECHANICS.md)
2. [eng/ask-snow/SKILL.md：路由器](eng/ask-snow/SKILL.md)
3. [eng/grill-with-docs/SKILL.md](eng/grill-with-docs/SKILL.md)
4. [eng/implement/SKILL.md 与 eng/implement-spec/SKILL.md](eng/implement/SKILL.md)
5. [skills/explain/AGENTS.md](skills/explain/AGENTS.md)
6. [tests/test_plugin_integration.py：name 等于目录名](tests/test_plugin_integration.py)
