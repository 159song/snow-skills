---
part: 插件骨架
title: 一份内容，两个宿主：清单为什么一个逐条列、一个只给目录
lede: Claude Code 和 Codex 用不同的方式找 skill，而插件又想按主题分组嵌套。两个约束一叠加，就得出了现在这份「一边 46 行、一边 1 行」的清单。
---

> [!KEY] Claude Code 只加载 .claude-plugin/plugin.json 里逐个列出的 skill，因为它自动发现只往目录下看一层；Codex 直接扫描 skills/ 目录。所以分组嵌套的目录结构在 Claude 端必须手工登记，这份清单也就成了目录结构的一份副本。

## 约束

- README 第一句就是设计目标：「仓库根目录是一个名为 snow-skills 的插件，Claude Code 和 Codex 共用 skills/ 中的全部技能」。提交 `5b2f951` 的标题是「整合 Claude Code 与 Codex 双端技能集」，同一个提交新增了 `.codex-plugin/plugin.json`。
- skill 按主题分组嵌套：`skills/engineering/tdd`、`skills/books/clean-code`，而不是平铺的 46 个目录。

## 决策一：Claude 清单逐条列出，Codex 只给目录

两份清单对 skill 的写法：

```json
// .claude-plugin/plugin.json
{ "version": "0.3.1", "skills": ["./skills/orchestra-auto", "./skills/rag-lifecycle", "./skills/engineering/tdd", "... 共 46 项"] }

// .codex-plugin/plugin.json
{ "version": "0.3.1", "skills": "./skills/", "hooks": { "...": "..." } }
```

测试里的注释写明了原因：「Codex discovers skills by directory; Claude Code needs each one listed.」

这一点被实际验证过：把仓库导出到一个临时目录，删掉 `skills` 字段后运行 `claude plugin validate .`，它只识别出 4 个 skill：dg-piagent、explain、orchestra-auto、rag-lifecycle，全部在 `skills/` 的顶层。也就是说 Claude Code 的自动发现只往下看一层，嵌套一层的 42 个 skill 它看不见。

> [!NOTE] 取舍：可以把目录拍平成 `skills/<name>`，两端都靠自动发现。代价是失去分组。现在的做法保住了分组，但清单成了目录结构的一份缓存。writing-for-agents 里有一句话正好对应：「复述环境的文档是一份缓存」，而缓存需要一致性检查，这个检查就是后面讲的契约测试。

## 决策二：一个 marketplace 两端共用，仓库根目录就是插件

`.claude-plugin/marketplace.json` 里插件自己的 `source` 写的是 `"./"`。Claude Code 读这个文件；本机的 Codex 二进制里也能找到 `.claude-plugin/marketplace.json` 这个字符串，说明它同样认这个位置。README 的目录说明写的是「共享 marketplace 和 Claude Code 清单」。

两端的安装缓存都按版本号分目录：`~/.claude/plugins/cache/snow-skills/snow-skills/` 下有 0.3.0 和 0.3.1，`~/.codex/plugins/cache/snow-skills/snow-skills/` 下有 0.3.1。

> [!PITFALL] 代价：`source: "./"` 意味着装进缓存的是整个仓库，包括 tests/、docs/、.github/ 和仓库根目录那份 594 KB 的 PDF，两端的缓存目录里都能看到它们。

## 决策三：调用策略每个 skill 写两份

一个 skill 能不能被模型自己触发，在两端是用不同的字段表达的，所以每个 skill 要写两处：

| | Claude Code | Codex |
|---|---|---|
| 只允许用户手动调用 | SKILL.md 的 frontmatter 写 `disable-model-invocation: true` | `agents/openai.yaml` 写 `policy: allow_implicit_invocation: false` |
| 允许模型自动触发 | 不写这个字段 | 不写 policy |

目前 17 个 SKILL.md 写了 `disable-model-invocation: true`，恰好是这 17 个 skill 的 openai.yaml 写了 `allow_implicit_invocation: false`，两个集合逐个比对完全相同。另外 17 个 skill 没有 openai.yaml：books 的 14 本，加上 orchestra-auto、rag-lifecycle、dg-piagent，它们在 Codex 里走默认策略。

openai.yaml 里还放 Codex 界面要用的字段，比如 `display_name` 和 `short_description`。

> [!PITFALL] 代价：同一个意思写在两个文件里，而且没有测试守着。tests/ 目录里没有任何一处提到 openai.yaml。哪一天改了一处忘了另一处，CI 不会报错。

## 仓库根目录各文件归谁读

| 文件 | 谁读 | 放什么 |
|---|---|---|
| `.claude-plugin/marketplace.json` | Claude Code、Codex | marketplace 的定义，插件 `source` 是 `./` |
| `.claude-plugin/plugin.json` | Claude Code | 版本号，46 个 skill 的路径 |
| `.codex-plugin/plugin.json` | Codex | 版本号，`"skills": "./skills/"`，SessionStart 钩子 |
| `output-styles/ste-80.md` | Claude Code 自动发现；Codex 经钩子读取 | 输出风格，两端共用一份正文 |
| `skills/**/SKILL.md` | 两端 | skill 的入口 |
| `skills/**/agents/openai.yaml` | Codex | 显示名、简介、是否允许隐式调用 |

## 走查：从安装到输入 /snow-skills:tdd

1. `claude plugin marketplace add 159song/snow-skills`。Claude Code 读 `.claude-plugin/marketplace.json`，找到名为 snow-skills 的插件，它的源是仓库根本身。
2. `claude plugin install snow-skills@snow-skills`。整个仓库被复制到 `cache/snow-skills/snow-skills/0.3.1/`，目录名取自 plugin.json 的 version。上一版 0.3.0 的目录还在，里面多了一个 `.orphaned_at` 标记。
3. Claude Code 读 plugin.json 的 skills 数组，逐个路径加载 SKILL.md。命令名带插件的命名空间：`snow-skills:<frontmatter 里的 name>`，比如 `snow-skills:tdd`。name 必须等于目录名，这一点由测试保证。
4. 自动发现 `output-styles/ste-80.md`，下一页讲它怎么生效。
5. 你输入 `/snow-skills:tdd`，加载的是 `skills/engineering/tdd/SKILL.md`。tdd 没有设 `disable-model-invocation`，所以它的 description 常驻在上下文里，模型也可以自己触发它。

开发时不用走缓存：在仓库根目录运行 `claude --plugin-dir .`，读的是工作区当前的文件。

Codex 这边的对应过程是：`codex plugin add snow-skills@snow-skills` 读 `.codex-plugin/plugin.json`，扫描 `./skills/` 发现全部 skill，再按各 skill 的 openai.yaml 决定能不能隐式调用。这一段是宿主的行为，我没有在真实的 Codex 会话里验证过。

## 来源

1. [.claude-plugin/plugin.json](.claude-plugin/plugin.json)
2. [.codex-plugin/plugin.json](.codex-plugin/plugin.json)
3. [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json)
4. [tests/test_plugin_integration.py：ManifestTests](tests/test_plugin_integration.py)
5. [README.md：安装](README.md)
6. [prod/writing-for-agents/SKILL.md：修剪一节](prod/writing-for-agents/SKILL.md)
7. [skills/explain/AGENTS.md：双端调用方式的说明](skills/explain/AGENTS.md)
