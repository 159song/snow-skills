---
part: 总览与速查
title: 新增一个 skill 并发布：要改的地方，和每一步背后的原因
lede: 加一个 skill 通常要动 4 到 6 个文件。其中有测试守着的只有一部分，其余靠你自己记得。这一页按操作顺序列出每一步，并说明它为什么存在、漏了会怎样。
---

> [!KEY] 目录与 SKILL.md、agents/openai.yaml、Claude 清单里登记、两份清单同步升版本号、README 的收录表。漏了清单登记，Claude Code 里看不到这个 skill；漏了升版本号，已安装的用户可能拿不到更新。

## 步骤

1. **开分支，不要直接在 main 上改。** main 每来一次提交就自动镜像到公开仓库。见 [8](0008-release-mirror.html)。
2. **选位置。** 工程流程放 `skills/engineering/`，个人效率类放 `skills/productivity/`，独立的知识包放 `skills/<名字>/`，书籍规则放 `skills/books/`。
3. **先决定调用方式。** agent 必须自己找到它，或者别的 skill 要调用它，就做成模型调用；只会被你手动触发，就做成用户调用。这决定了 frontmatter 和 openai.yaml 怎么写。见 [9](0009-skill-anatomy.html)。
4. **写 SKILL.md。** `name` 必须等于目录名。写之前先读 writing-for-agents，见 [10](0010-writing-for-agents.html)；写的时候可以直接调用 `/snow-skills:writing-for-agents`。入口保持短，细节放到旁边的文件里。
5. **写 `agents/openai.yaml`。** 放 `display_name` 和 `short_description`；用户调用的 skill 再加 `policy: allow_implicit_invocation: false`。
6. **在 `.claude-plugin/plugin.json` 的 skills 数组里加一行**，形如 `"./skills/<路径>"`。Codex 不用改清单，它按目录发现。为什么两边不一样，见 [5](0005-two-hosts.html)。
7. **升版本号。** 两份 plugin.json 改成同一个新版本。两端的安装缓存都以版本号为目录名，不升版本，宿主可能继续用旧缓存。
8. **更新 README。** 在「收录内容」表里加一行；内容来自上游的，在「来源与致谢」和 LICENSE 里写上出处。工程流程类的 skill 还要在 ask-snow 的路由图里加一句，否则没人知道什么时候用它。
9. **本地试用。** 在仓库根目录运行 `claude --plugin-dir .`，加载的是工作区当前的文件。Codex 要先提交，再按 README 用 `git archive` 导出后安装。
10. **跑测试。** `python3 -m unittest discover -s tests`，Python 3.10 以上，不需要安装任何东西。
11. **开 PR，合并。** CI 在 Linux 和 macOS 上跑测试；合进 main 后自动镜像到公开仓库。
12. **用户侧更新。** `claude plugin marketplace update snow-skills`，然后更新插件。

## 每一步谁在守

| 约束 | 有没有测试 |
|---|---|
| Claude 清单和磁盘上的 SKILL.md 一一对应，没有重复 | 有 |
| `name` 等于目录名 | 有 |
| 两份清单版本号相同，格式是 x.y.z | 有 |
| 版本号在该升的时候升了 | 没有 |
| 两端的调用策略一致 | 没有 |
| README、ask-snow 提到了新 skill | 没有 |
| 新 skill 里的相对链接有效 | 只有 orchestra-auto 有 |
| frontmatter 只用规定的键、description 足够长、入口不超过 180 行 | 只有 orchestra-auto 有 |

测试的细节见 [7](0007-contract-tests.html)。

## 一份现成的样例

提交 `aac4c51` 收录了 learn-socratic 和 i-have-adhd，改动正好是一份最小的清单：

```text
.claude-plugin/plugin.json                               +2
LICENSE                                                  +2
README.md                                                修改
skills/productivity/i-have-adhd/SKILL.md                 新增
skills/productivity/i-have-adhd/agents/openai.yaml       新增
skills/productivity/learn-socratic/SKILL.md              新增
skills/productivity/learn-socratic/agents/openai.yaml    新增
```

可以运行 `git show --stat aac4c51` 对照着看。那次提交没有升版本号，版本是之后发布 0.3.0 时统一升的。

## 两个容易忽略的检查点

- **公开。** 不要把私有内容合进 main：内部地址、客户名称、这个学习工作区。`learning/` 目前没有写进 .gitignore。镜像推送从不强制，公开仓库如果多出了这边没有的提交，镜像任务会失败，需要人来处理。
- **description 的写法。** 模型调用的 skill，description 是常驻上下文的触发指针：把引导词放在最前面，每个分支一个触发词。orchestra-auto 的 description 带有「必须重新进入路由门禁」这样的强措辞，是因为它要拦住所有写操作；普通的 skill 不要照抄。

## 来源

1. [.claude-plugin/plugin.json](.claude-plugin/plugin.json)
2. [tests/test_plugin_integration.py](tests/test_plugin_integration.py)
3. [.github/workflows/tests.yml 与 mirror.yml](.github/workflows/tests.yml)
4. [README.md：安装、Codex CLI、发布](README.md)
5. [prod/writing-for-agents/SKILL-MECHANICS.md](prod/writing-for-agents/SKILL-MECHANICS.md)
