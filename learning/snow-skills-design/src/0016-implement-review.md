---
part: 流程 skill 的系统设计
title: 实现与审查为什么分开：tdd 的接缝、code-review 的两条轴、retro 的闭环
lede: 写代码的 agent 和挑毛病的 agent 被刻意安排在不同的上下文里，各有各的规则。把这三个 skill 放在一起看，才能看出它们为什么长成这样。
---

> [!KEY] 实现 agent 的上下文压力最大，审查 agent 的压力最小。所以规范由审查者执行；审查发现的教训再由 retro 变成自动检查或规范条文，下一轮审查就会用到。

## 起点：retro 里的那段论证

retro 是对一次编码会话的复盘，改进的对象是 agent 的**环境**而不是代码。它的参考部分有一节「实现与审查」，是理解这三个 skill 的钥匙：

> 记住所有工作都经过两个阶段：实现和审查。实现 agent 的上下文压力最大。它负责探索、写代码和调试失败。审查 agent 的上下文压力最小：它拿到的是 diff，无需探索，通常也不需要写代码或调试。这意味着应该由审查 agent 而不是实现 agent 负责强制执行编码规范。

tdd 顺着这个分工做了一件事：把重构移出红绿循环，「它属于审查阶段（见 code-review skill），不属于红到绿的实现循环」。implement 则只做四件事：在约定的接缝上跑 tdd，定期跑类型检查和单个测试文件，最后跑一次完整测试，然后调用 code-review，提交。

## tdd：只在约定好的接缝上测试

tdd 不是一套要执行的步骤，而是一份「每一轮都适用」的参考。它管三件事。

**什么算好测试。** 测试通过公共接口验证行为，读起来像规格说明，代码彻底重写后测试仍然成立。

**在哪里测。** 接缝是不伸进内部就能观察行为的公共边界。规矩很硬：「只在预先约定好的接缝上测试」「未确认的接缝上一个测试都不写」。写测试之前要先写下打算测哪些接缝，给每个接缝加一行说明：它能抓住什么、抓不住什么，然后与你确认。

**三个反模式。**

| 反模式 | 表现 | 病根 |
|---|---|---|
| 耦合实现 | mock 内部协作对象、测私有方法、绕过接口去查数据库 | 行为没变，重构后测试却挂了 |
| 同义反复 | 期望值是用和代码相同的方式算出来的 | 测试构造上就会通过，永远不会与代码不一致 |
| 横向切片 | 先写完全部测试，再写全部实现 | 测的是想象中的行为，还没理解实现就锁死了测试结构 |

同义反复的例子最能说明问题：

```typescript
// 坏：期望值用实现的方式重新算了一遍
const expected = items.reduce((sum, i) => sum + i.price, 0);
expect(calculateTotal(items)).toBe(expected);

// 好：期望值是一个独立的、已知的字面量
expect(calculateTotal([{ price: 10 }, { price: 5 }])).toBe(15);
```

解药是期望值必须来自独立的真相来源：一个已知正确的字面量、一个算出来的例子、规格。mock 同理，只在系统边界上用（外部 API、数据库、时间与随机性、文件系统），你自己控制得了的东西一律不 mock。

## code-review：两条轴，各开一个全新的窗口

流程有五步，每一步都在防一种浪费：

1. **钉住固定点。** 用 `git diff <固定点>...HEAD`，三个点表示和 merge-base 比较。固定点解析不了或 diff 为空，要在这里就失败，「而不是在两个并行子代理里面」。
2. **找 spec 来源。** 四级回退：commit message 里的 issue 引用、你传入的路径、`docs/` 或 `.scratch/` 下与分支名匹配的文件、问你。都没有就跳过 Spec 轴并注明。
3. **找规范来源。** 仓库里所有记录了代码该怎么写的文件；有 `CODING_STANDARDS.md` 或 `CONTRIBUTING.md` 时必须在清单上。在这之上，Standards 轴永远带一组固定的**坏味道基线**，即 Fowler《重构》第 3 章的 12 个坏味道，哪怕仓库什么都没记录也适用。
4. **并行派两个子代理。** Standards 那个拿到 diff 命令、commit 列表、规范文件清单，外加坏味道基线的全文（它没有别的途径拿到）。Spec 那个拿到 diff 命令和 spec。各限 400 词，每条发现引用规范原文或 spec 原句。
5. **汇总。** 两份报告分别放在 `## Standards` 和 `## Spec` 标题下，不合并、不重新排名，也不跨轴选总冠军。

坏味道基线有两条约束：**仓库优先**，已记录的仓库规范永远赢；**永远是判断题**，每个坏味道只是带标签的启发式（「可能是 Feature Envy」），而且工具已经强制的东西一律跳过。

> [!NOTE] 为什么是两条轴：一个变更可以通过一条轴而挂在另一条上。代码符合每条规范但实现了错误的东西，是 Standards 过、Spec 挂；精确做了 issue 要求的事却破坏了项目惯例，是 Spec 过、Standards 挂。分开报告是为了防止一条轴掩盖另一条。

## retro：把教训写回环境

retro 先加载 writing-for-agents 拿到写作标准，然后读会话的一手日志（不读摘要），在七类候选里找改进点：导航指针、自动化检查、编码规范、全局 AGENTS.md 瘦身、工具开销、空转指令、信息获取面。

其中最关键的一条分流规则：**机械性违规直接配确定性检查，没有商量**，在仓库自己的 linter 里写规则、加 pre-commit 钩子或加 CI job，哪个成本最低选哪个；只有真正的判断题才写进 `CODING_STANDARDS.md`。原文还说：「一个不做 lint 的仓库是长期坐失的机会，不是中性默认」。

闭环就在这里：code-review 第 3 步规定规范清单必须包含 `CODING_STANDARDS.md`，所以 retro 写进去的判断题，下一次审查就会被检查。

## 把三者串起来的一条线：接缝

- to-spec 在写规格时就和你确认测试接缝，写进 spec 的「测试决策」一节。
- implement 要求「在事先约定的接缝处」运行 tdd。
- tdd 拒绝在未确认的接缝上写测试。
- diagnosing-bugs 发现找不到能复现 bug 的正确接缝时，明确说「这本身就是发现」，转给架构改进。

我的推断：这条线存在的原因是 implement-spec 的 implementer 跑在后台，没法当场问你。把接缝的确认提前到 to-spec，后台的 tdd 才有「已约定」的接缝可用。

> [!PITFALL] 两个已核实的缺口。第一，tdd 说重构属于审查阶段，但 code-review 只出报告不改代码，而 implement 跑完 review 就直接提交，正文里没有「处理审查发现」这一步；只有 implement-spec 第 7 步有修复环节。第二，tdd 的文字要求「与用户确认」接缝，没有写明「spec 里已经约定过」也算数，所以它和后台 implementer 的配合靠的是上面的推断，而不是明文规则。

## 交付时的一个判断：单向门还是双向门

pr 这个 skill 给 PR 正文规定了三节：Summary（能让要点清楚的最小视图）、Evidence（before 与 after）、Merge Danger。Merge Danger 里要判断合并是**单向门**还是**双向门**：能不能轻易撤回。这个判断不只是写给人看的，orchestra-auto 在验收时会对照 diff 重新核对它，单向门的 PR 会停在开着的状态等人合并。

## 来源

1. [eng/retro/SKILL.md：七类候选与「实现与审查」](eng/retro/SKILL.md)
2. [eng/tdd/SKILL.md](eng/tdd/SKILL.md)
3. [eng/tdd/tests.md：同义反复的例子](eng/tdd/tests.md)
4. [eng/tdd/mocking.md](eng/tdd/mocking.md)
5. [eng/code-review/SKILL.md](eng/code-review/SKILL.md)
6. [eng/implement/SKILL.md](eng/implement/SKILL.md)
7. [eng/pr/SKILL.md：Merge Danger](eng/pr/SKILL.md)
