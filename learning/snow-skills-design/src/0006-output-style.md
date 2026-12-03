---
part: 插件骨架
title: 输出风格 ste-80：同一份正文，两条注入路径，其中一条还没被验证过
lede: 这个插件不只是提供 skill，它还会改变 agent 说话的方式。同一份风格正文，在 Claude Code 里靠插件自带的输出风格机制，在 Codex 里靠一条启动钩子，而钩子里有一个变量名很可能写错了。
---

> [!KEY] 风格正文只有一份，是 output-styles/ste-80.md。Claude Code 按约定目录自动发现它并强制启用；Codex 没有输出风格这个概念，所以在会话启动时用 sed 把同一份文件的正文打印进上下文。

## 文件本身

```markdown
---
name: ste-80
description: 中文工程沟通，评估时结论前置，创意探索时先展开不同方向。
keep-coding-instructions: true
force-for-plugin: true
---

默认用中文回答，遵循用户指定的语言和详略要求。……
```

frontmatter 只有四个字段，后两个决定了它的作用范围：

- `force-for-plugin: true`：启用插件后，它覆盖你当前选择的输出风格。
- `keep-coding-instructions: true`：保留原有的工程指令。README 对效果的描述是「覆盖当前选择的输出风格……原有的 Claude Code 工程指令继续生效」。

正文一共 12 行，逐条规定不同场合的写法：默认中文、简单问题直接回答；评估类问题结论先行；头脑风暴先展开不同方向；审查按严重程度列问题；排障区分观察到的现象和推测的原因；汇报写明验证结果和未决问题；要求详解时展开例子和取舍。

## 路径一：Claude Code 按目录自动发现

plugin.json 里没有声明输出风格，但 `claude plugin validate .` 的输出里列出了 `outputStyles: snow-skills:ste-80`。也就是说 Claude Code 按 `output-styles/` 这个约定目录自动发现它，不需要登记。这一点和 skill 正好相反：skill 嵌套在子目录里就必须显式登记。

## 路径二：Codex 用一条钩子读同一个文件

`.codex-plugin/plugin.json` 里注册了一个 SessionStart 钩子，命令是：

```bash
sed '1,/^---$/d' "${PLUGIN_ROOT}/output-styles/ste-80.md"
```

这条 sed 用了一个 POSIX 的细节：地址 `1,/^---$/` 的第二个地址从第 2 行开始匹配。文件第 1 行是 `---`，第 6 行也是 `---`，所以它删掉的正好是前 6 行的 frontmatter，只输出正文。我在本机把 `PLUGIN_ROOT` 设成仓库路径跑过这条命令：输入 18 行，输出 12 行，第一行就是「默认用中文回答」。

钩子的标准输出会成为新会话的上下文，于是 Codex 里的 agent 也按这份风格说话。README 写明了这样做的理由：「该钩子通过 sed 读取插件内的同一份风格正文」。这是单一事实来源：风格改一处，两端同时生效。本机的 Codex 二进制里搜不到 `output-styles` 这个字符串，可以认为它确实没有输出风格机制，只能借钩子。

> [!NOTE] 取舍：两端不对称。Claude 端是强制的；Codex 端要你先在 `/hooks` 里信任这个钩子才生效，而且钩子输出的是一份「读到的指令」，不像输出风格那样由宿主保证。换来的是不必维护两份风格文件。

> [!PITFALL] 需要你验证的问题：钩子用的变量是 `${PLUGIN_ROOT}`，但本机 codex-cli 0.145.0 的二进制里只找到 `CLAUDE_PLUGIN_ROOT` 这一个含 PLUGIN_ROOT 的名字，没有单独的 `PLUGIN_ROOT`。如果 Codex 不导出 `PLUGIN_ROOT`，sed 会去读 `/output-styles/ste-80.md`，命令直接失败，风格也就不会生效。仓库里没有任何测试或 CI 执行这条钩子。我也没有在真实的 Codex 会话里跑过它。验证方法：新开一个 Codex 会话，看第一句回答是不是中文、是不是结论先行；或者用 `codex debug prompt-input` 看启动时注入了什么。如果确实没生效，把变量换成 `${CLAUDE_PLUGIN_ROOT}` 再试。

## 来源

1. [output-styles/ste-80.md](output-styles/ste-80.md)
2. [.codex-plugin/plugin.json：SessionStart 钩子](.codex-plugin/plugin.json)
3. [README.md：默认输出风格、Codex 一节](README.md)
