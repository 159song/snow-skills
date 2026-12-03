---
part: 流程 skill 的系统设计
title: 走查：给登录接口加限流，从 setup 到 retro 留下了哪些文件
lede: 用一个具体的需求把前面的设计串一遍。假设仓库是 GitHub 上的 acme/api，已有 CLAUDE.md，装了 triage，不是 monorepo。每一步给出它实际写下的东西，后写的文件都只引用先写的，不重复。
---

> [!KEY] 八个步骤，每一步只读上一步的工件，写下自己的工件。这就是「阶段之间靠耐久工件交接」在真实文件上的样子。

## 1 setup-snow-skills

探索之后三节都有推荐答案，你逐个接受。它更新 CLAUDE.md，并写出 `docs/agents/` 下的三份文件，同时执行 `gh label create` 建好五个 triage 标签。

```markdown
## Agent skills

### Issue tracker

Issue 存放在 GitHub Issues（acme/api），用 gh。见 `docs/agents/issue-tracker.md`。

### Triage labels

沿用五个默认角色标签。见 `docs/agents/triage-labels.md`。

### Domain docs

single-context。见 `docs/agents/domain.md`。
```

## 2 grill-with-docs

它只做一件事：加载 grilling 和 domain-modeling。agent 先派子代理查明「服务部署了 3 个副本」，然后发出第一轮问题：

```text
❓ Q1 - 限流维度：按 IP、按账号，还是两者都限？
➡️ 两者都限：IP 防撞库，账号防定向爆破
---
❓ Q2 - 超限响应：返回 429 加 Retry-After？
➡️ 是
```

Q1 敲定后，「计数器存在哪里」才进入前沿。因为有 3 个副本，进程内计数不成立，答案是 Redis。访谈过程中顺手写下两样东西：

- **词汇表的新词条**。`**Login Attempt**: 一次提交凭据的登录请求，无论成败。_Avoid_: 请求、尝试次数。`
- **一条 ADR**。Redis 计数器难以逆转、没有上下文的读者会惊讶、并且确实有进程内方案这个备选，三条都满足，所以写 `docs/adr/0003-redis-login-rate-limit.md`，正文只有标题加一段。

## 3 to-spec

在同一个窗口里运行。它读对话、词汇表和 ADR-0003，提出唯一的接缝「HTTP 层的 POST /login」，你确认，然后发布 issue #120 并打上 `ready-for-agent`：

```markdown
## 问题陈述
撞库导致账号被盗。
## 用户故事
1. 作为账号持有人，我希望同一账号连续失败 5 次后被暂时限流，以便……
## 实现决策
新增 Login Attempt 限流模块，计数存于 Redis（ADR-0003）。
## 测试决策
只在 POST /login 这个接缝上测外部行为；先例：现有的 auth 集成测试。
## 范围外
验证码、全站 API 限流。
```

注意实现决策里没有任何文件路径。

## 4 to-tickets

它读 #120 的正文和评论，把拆分方案列给你看：粒度对不对，阻塞边对不对。你认可后按依赖顺序发布，阻塞方先拿到真实编号：

| 票 | 要构建什么 | 被谁阻塞 |
|---|---|---|
| #121 | 同一 IP 每分钟超过 20 个 Login Attempt 时返回 429 加 Retry-After | 无 |
| #122 | 同一账号连续失败 5 次后暂时限流 | #121 |
| #123 | 超限时写审计日志 | #121 |

## 5 implement-spec

按 `docs/agents/issue-tracker.md` 里的命令读出子 issue 和它们的阻塞关系，建集成分支 `feat/login-rate-limit`。此时前沿只有 #121，派一个 implementer，在它自己的 worktree 里用 tdd 写下第一个红测试「第 21 次登录返回 429」，期望值是字面量。Redis 是系统边界，按 mocking.md 的规则用测试实例或内存 adapter；生产 adapter 加测试 adapter，两个 adapter 说明这确实是一个真 seam。

merger 合入 #121 之后开 draft PR，正文带 `Closes #120 #121 #122 #123`。前沿变成 #122 和 #123，并行派两个 implementer。全部完成后在集成分支上跑 code-review，再派一个新的 implementer 一次修完所有问题，把 PR 标记为可 review，清理 worktree。

## 6 code-review

固定点是 main。它从 commit message 里的 `Closes #122` 找到 spec，规范来源是 `CODING_STANDARDS.md` 加坏味道基线，然后派两个子代理：

```text
## Standards
- （判断题）Primitive Obsession：限流键是用裸字符串拼出来的 "ip:"+ip → 给 RateLimitKey 一个小类型

## Spec
- （缺失）#122 要求「账号限流与 IP 限流独立计数」，diff 里两者共用了一个计数器
```

两条轴分开报告，不合并排名。第二条正是「代码很整洁但做错了」的例子。

## 7 pr

写 PR 正文时自动加载。它用词汇表里的词：

```markdown
## Summary
在 POST /login 的处理流程里，验证凭据之前先调用 checkLoginAttemptLimit(ip, account)，超限返回 429。

## Evidence
- **Before:** 第 21 次 Login Attempt 返回 401
  **After:** 返回 429，Retry-After: 60

## Merge Danger
**Door:** two-way。没有数据迁移，可以回滚。
**Blast Radius:** 登录
```

## 8 retro

在同一个会话里、清空之前运行。它读会话日志、`package.json` 和 CI 配置，按严重程度给出候选：

1. implementer 在 handler 里直接创建了 Redis 客户端。这是机械性错误，建议加一条 lint 规则禁止在 handler 中实例化客户端。
2. 「限流键必须用类型包装」是判断题，写进 `CODING_STANDARDS.md`，下一次 code-review 的 Standards 轴就会检查它。

## 读写关系一览

| 步骤 | 读 | 写 |
|---|---|---|
| setup | 仓库现状 | CLAUDE.md 的块，指向 `docs/agents/*` |
| grill | 代码库、CLAUDE.md | GLOSSARY.md、ADR |
| to-spec | 对话、GLOSSARY、ADR | #120 |
| to-tickets | #120 | #121 到 #123，以及阻塞边 |
| implement-spec | issue-tracker.md、#120 到 #123、GLOSSARY | 代码、PR |
| code-review | commit message 里的 issue 号、CODING_STANDARDS.md | 两轴报告 |
| pr | GLOSSARY、diff、测试输出 | PR 正文 |
| retro | 会话日志 | 自动检查、CODING_STANDARDS.md |

> [!NOTE] 这个走查是按各个 skill 的模板推演出来的，文件名、issue 编号和具体内容都是示例，不是一次真实的运行。各步的格式来自对应的 SKILL.md。

## 来源

1. [eng/setup-snow-skills/SKILL.md](eng/setup-snow-skills/SKILL.md)
2. [eng/domain-modeling/ADR-FORMAT.md 与 GLOSSARY-FORMAT.md](eng/domain-modeling/ADR-FORMAT.md)
3. [eng/to-spec/SKILL.md](eng/to-spec/SKILL.md)
4. [eng/to-tickets/SKILL.md](eng/to-tickets/SKILL.md)
5. [eng/implement-spec/SKILL.md](eng/implement-spec/SKILL.md)
6. [eng/code-review/SKILL.md](eng/code-review/SKILL.md)
7. [eng/pr/SKILL.md](eng/pr/SKILL.md)
8. [eng/retro/SKILL.md](eng/retro/SKILL.md)
