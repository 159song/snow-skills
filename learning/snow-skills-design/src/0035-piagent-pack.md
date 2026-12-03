---
part: dg-piagent
title: dg-piagent 作为一个知识包：锁死版本、按意图索引、查不到就翻源码
lede: 给一个变化很快的 SDK 写参考材料，最大的敌人是过期。这个 skill 的设计几乎都在对付这一件事，同时它也是插件里失效链接最多的一个目录。
---

> [!KEY] 这个 skill 不追求把 SDK 的文档搬全。它把自己定位成一层薄的、核对过版本的索引：先按意图找到场景，再按模块查 API，都查不到就按固定的优先级去读 node_modules 里的源码。

## 要解决的问题

用 pi-agent（npm 包 `@earendil-works/pi-coding-agent`，TypeScript）做二次开发的人会遇到两类麻烦。一是 SDK 变化快，凭记忆写的 API 描述很快就不准；二是它有不少不报错、静默失效的坑，默认值还带着编码助手产品的痕迹。

它的来源是 buchidonggua/dg-ai-notes，现在独立演进。入口的 description 是英文和中文混写的，触发关键词直接列出了 SDK 的符号名，比如 createAgentSession、pi.on、session.subscribe、defineTool。

## 版本基线协议

SKILL.md 顶部写着基线版本：v0.83.0。涉及安装或升级时走三步：

1. **默认对齐。** 安装一律用基线版本，`npm install @earendil-works/pi-coding-agent@0.83.0`，不装 latest。理由写得很直白：skill 里的 API 描述是精确核对到这个版本的，装 latest 会立即漂移。
2. **升级前评估。** 先用 `npm view` 拿最新版本号，和基线比较；不同就去读那个版本的 CHANGELOG，从二次开发的角度评估新功能和破坏性变更，给你一段简短的建议，由你决定升不升。
3. **升级即更新 skill。** 你同意升级之后，对照新版的类型声明和 CHANGELOG 审查 skill 的差异，列出更新清单，经你确认再改，并同步更新顶部的基线版本号。

这里有一个被特意写出来的时序陷阱：升级之前，node_modules 里还是旧版，那里的 CHANGELOG 看不到新版的内容，所以第 2 步必须去 GitHub 上读；升级之后才轮到本地的 CHANGELOG。

## 三层资料，两种索引

| 层 | 位置 | 数量 | 按什么组织 |
|---|---|---|---|
| 入口 | SKILL.md | 1 份 | 心智模型、起步检查清单、两张索引表 |
| 场景 | `references/scenarios/` | 42 篇 | 按「我想做什么」。编号 A 到 I 留在文件名里：A 启动组装、B 认证设置、C 上下文文件、D 工具、E 扩展与事件、F 会话、G 上下文与记忆、H provider 与多 agent、I 打包分发 |
| API 文档 | `references/sdk_doc/` | 18 篇 | 按模块：createAgentSession、AgentSession、事件、工具、ExtensionAPI、ResourceLoader、SessionManager 等 |

入口里的两张表是同一批知识的两种切法。一张是意图总表，行是「写一个完整的扩展」「持久化会话、断点续聊」，右列指向场景文件；另一张是 SDK API 索引，按包和模块指向 API 文档。

还有一层：`references/python-book/`，10 章，是把一套 TypeScript 的原理教程改写成等价 Python 代码的版本，让只懂 Python 的读者看懂每一处代码在做什么。它的 README 特意澄清，这不是用 Python 调用 pi 的指南。

## 源码兜底

场景和 API 文档都答不了时，规则是「不要凭空推断」，去读包本身的内容。pi-agent 的 npm 包自带示例、文档和类型，所以任何装了 SDK 的项目都自动拥有它们。查找顺序按信息密度从高到低：

1. `pi-coding-agent/examples/sdk/` 下的示例：回答「怎么做 X」。
2. `pi-coding-agent/docs/` 下的文档：回答「X 是什么、有哪些能力」。
3. 各包的 `dist/**/*.d.ts`：回答「X 有哪些字段和方法」。
4. 各包的 `dist/**/*.js`：回答「X 为什么这样表现」。

source-fallback.md 解释了这样排序的原因：示例和文档是作者挑选过的教学版本，比让模型自己读源码推断省力，也更少出错。它还记了一个不对称的事实：三个包里只有 coding-agent 同时带文档和示例。

查到答案之后，它不会就此结束：如果这个问题任何用 pi-agent 的项目都可能遇到，它会问一句「值得补进 skill 吗」，由你决定。

> [!NOTE] 取舍：不把整个 SDK 文档搬进来。搬进来体积大，过期也快。source-fallback.md 把自己这一层叫作「长尾覆盖层」，覆盖的是那部分没被场景和文档写到的问题。

> [!PITFALL] 已核实的几个问题。
>
> 1. **维护闭环缺了说明书。** 上一段那个「补进 skill」的流程，指向 `references/skill-maintenance.md` 里的六条原则，并要求记进 CHANGELOG.md。这两个文件都不在仓库里，所以流程的后半段无处可查。
> 2. **失效链接。** 我用脚本扫了这个目录下的 74 个 Markdown 文件，去掉代码块后共有 885 个相对链接，其中 66 个指向不存在的目标，约 50 个不同的路径。25 处是 python-book 的插图，那个 assets 目录没有收录进来；27 处指向没有收录的 SDK 源码文件；6 处指向上面那两个缺失的文件；还有几处是写错的文件名，比如 `A06-xxx.md`。
> 3. **python-book 没有入口。** SKILL.md 和其他任何参考文件都没有链接到它，10 章内容不会被任何路径到达。
> 4. **自检路径过期。** source-fallback.md 里给出的检查路径是 `~/.claude/skills/pi-agent/`，和现在插件里的名字、位置都对不上。

## 来源

1. [skills/dg-piagent/SKILL.md](skills/dg-piagent/SKILL.md)
2. [skills/dg-piagent/references/source-fallback.md](skills/dg-piagent/references/source-fallback.md)
3. [skills/dg-piagent/references/python-book/README.md](skills/dg-piagent/references/python-book/README.md)
4. [README.md：来源与致谢](README.md)
