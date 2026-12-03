# 资料

本主题的一手来源就是仓库本身。讲解页链接到公开镜像 159song/snow-skills 的 main。

- [README.md](https://github.com/159song/snow-skills/blob/main/README.md)：三层结构、安装、首次使用、发布流程。讲全局时先看它。
- [.claude-plugin/plugin.json](https://github.com/159song/snow-skills/blob/main/.claude-plugin/plugin.json) 与 [marketplace.json](https://github.com/159song/snow-skills/blob/main/.claude-plugin/marketplace.json)：Claude Code 端清单，skill 要在这里逐个登记。
- [.codex-plugin/plugin.json](https://github.com/159song/snow-skills/blob/main/.codex-plugin/plugin.json)：Codex 端清单，按目录发现 skill，带 SessionStart 钩子。
- [tests/test_plugin_integration.py](https://github.com/159song/snow-skills/blob/main/tests/test_plugin_integration.py)：清单与磁盘一致、name 与目录同名、双端版本一致等硬约束。
- [skills/productivity/writing-for-agents/SKILL-MECHANICS.md](https://github.com/159song/snow-skills/blob/main/skills/productivity/writing-for-agents/SKILL-MECHANICS.md)：模型调用和用户调用两种方式怎么选。写新 skill 时看。
- [skills/engineering/ask-snow/SKILL.md](https://github.com/159song/snow-skills/blob/main/skills/engineering/ask-snow/SKILL.md)：所有流程 skill 的路由图。日常选 skill 时看。
- [skills/orchestra-auto/SKILL.md](https://github.com/159song/snow-skills/blob/main/skills/orchestra-auto/SKILL.md)：编排入口、R0–R16 路由、四阶段闭环。判断要不要编排时看。
- [.github/workflows/mirror.yml](https://github.com/159song/snow-skills/blob/main/.github/workflows/mirror.yml)：main 镜像到公开仓库。
- 提交 aac4c51（收录 learn-socratic 与 i-have-adhd）：新增 skill 时实际要改哪些文件的样例。
- [Claude Code 插件文档](https://code.claude.com/docs/en/plugins)：插件、marketplace、skill 的宿主侧规则。
