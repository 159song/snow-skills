---
part: 插件骨架
title: 用测试守住会漂移的东西：清单、版本号、CI 配置
lede: 插件清单是目录结构的一份副本，副本就会和原件不一致。这个仓库没有引入任何构建步骤去生成它，而是用一组只读文件的测试把不一致拦在合并之前。
---

> [!KEY] 清单不从磁盘生成，改成用测试比对「清单等于磁盘」。同一个思路还用在了 CI 配置本身上：新增一个测试模块却忘了写进 CI 的手写列表，测试会直接变红。

## 测试的约束：不联网、不登录、只用标准库

tests.yml 开头的注释说明了这套测试的性质：no network, no credentials, standard library only。test_plugin_integration.py 的模块说明也写着，它们只读文件，不需要 Orca、网络或登录。这意味着这些测试可以在任何机器上几秒内跑完，CI 里没有任何东西需要缓存。

运行方式：`python3 -m unittest discover -s tests`，Python 3.10 以上。

## 守住清单的四个检查

ManifestTests 这个类读入两份 plugin.json，检查四件事：

| 检查 | 防的是哪种错误 |
|---|---|
| 两端版本号相同，并且是 x.y.z 的形式 | 一端升了版本另一端没升 |
| Claude 清单里的路径集合，等于磁盘上所有 SKILL.md 所在目录的集合，且没有重复 | 新加了 skill 忘了登记，或者删了 skill 忘了取消登记 |
| 每个 SKILL.md 的 name 等于它的目录名 | 命令名和目录对不上 |
| 两个 skill 改名前的旧名字，在所有 md、json、yaml 里都已清除 | 改名改漏 |

第三项的依据是命令名的构成方式：Claude Code 里的命令是 `snow-skills:<frontmatter 的 name>`，而人找文件是按目录名找，两者不一致就没法从命令找到源码。第四项来自提交 `9ea3a0b` 的破坏性变更：路由器和初始化 skill 在那次提交里改了名，旧名字是 ask-snow 和 setup-snow-skills 的前身，具体拼写见 README 的致谢部分。README 的致谢部分是这个测试唯一的例外，因为那里需要提到旧名字。

这条测试扫描的是整个仓库里的 md、json、yaml 文件，不只是 skills 目录。所以任何新增的文档，包括仓库里其他位置的笔记和学习材料，只要原样写出旧名字，CI 就会变红。这批讲解页因此只描述改名这件事，不写出旧名字。

> [!NOTE] 为什么版本号重要：两端的安装缓存都以版本号为目录名。我的推断是，改了内容却不升版本，宿主可能继续用旧缓存里的内容，用户以为更新了其实没有。测试只保证了两端相等。

## 另一组测试：包内容的检查

`test_package_content.py` 检查的是 orchestra-auto 这一个 skill 的包是否完整，范围比名字暗示的要窄。和写 skill 关系最大的几条：

- frontmatter 只允许出现 name、description、license、allowed-tools、metadata、compatibility 这几个键。
- description 不能少于 120 个字符，理由写在断言信息里：太短的 description 没法可靠地触发这个 skill。
- frontmatter 里不能有制表符，它会破坏 YAML 的块标量。
- SKILL.md 保持在 180 行以内，超过就把细节移到 references。注释里说明了目标：入口必须保持是一份索引。
- 入口文件必须点名每一个路由族，否则只读 SKILL.md 的 agent 根本不知道有这些分支。
- 相对链接必须能解析到真实文件。

注意最后这条只覆盖 orchestra-auto 自己的文件。dg-piagent 里那几十个失效链接，CI 是看不到的。

## 连 CI 配置自己也有测试

`test_ci_config.py` 的第一句 docstring 是「Guard the CI contract, not the CI output」。它锁定的是 CI 的约定：测试发现命令、两个平台、Python 的下限 3.10、超时设置，以及一项更特别的检查：tests.yml 里 macOS 那一段手写的模块列表，必须等于 tests 目录下所有 `test_*.py` 减去 `test_progress_dashboard`。

原因是 macOS 上排除了一个模块。tests.yml 的注释解释这是「平台预算，不是平台缺陷」：那个模块要启动看板服务并等它就绪，预算是按笔记本电脑调的，在共享的 CI 机器上同一个子进程要慢得多。于是 macOS 上改为按列表逐个运行其他模块，而手写的列表就会有漏掉新模块的风险。测试的注释写的是：「A new test module must not silently never run on macOS」。

> [!NOTE] 取舍：这是一处故意留下的摩擦。每新增一个测试模块，都必须同时改 tests.yml，否则这条测试变红。换来的是不会有测试悄悄地永远不在某个平台上运行。

## 没有被守住的几件事

- **两份调用策略的一致性。** 17 对 `disable-model-invocation` 和 `allow_implicit_invocation` 现在是一致的，但 tests/ 里没有一处提到 openai.yaml。
- **版本号该升没升。** 测试只要求两端相等。提交 `4c28d36` 删除了 teach 这个 skill，是一次破坏性变更，版本号当时停在 0.2.0，一直到 `9ea3a0b` 才升到 0.3.0。我逐个提交读了版本号：`aa503fe` 是 0.1.0，`aac4c51` 到 `065f08c` 都是 0.2.0。
- **敏感内容扫描的范围小于公开的范围。** 泄漏扫描只覆盖 orchestra-auto 相关的几个目录，README、清单和其余 40 多个 skill 都不在内，而镜像发布的是整个 main。另外 test_package_content.py 的说明里写着「见 README 里的 PRIVATE_IDENTIFIERS」，README 里其实没有这个词，它是一个环境变量。
- **Codex 的启动钩子。** 没有任何测试执行它，见上一页。

## 来源

1. [tests/test_plugin_integration.py](tests/test_plugin_integration.py)
2. [tests/test_package_content.py：frontmatter 与入口文件的检查](tests/test_package_content.py)
3. [tests/test_ci_config.py](tests/test_ci_config.py)
4. [.github/workflows/tests.yml](.github/workflows/tests.yml)
5. 提交 `4c28d36`、`9ea3a0b` 的版本号，见 `git show <提交>:.claude-plugin/plugin.json`
