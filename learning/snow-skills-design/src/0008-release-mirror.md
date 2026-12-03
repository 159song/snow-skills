---
part: 插件骨架
title: 发布：私有仓库开发，main 自动镜像到公开仓库
lede: 安装命令指向的是公开仓库 159song/snow-skills，而开发在私有仓库里进行。把两边连起来的是一个只有二十几行的工作流，它的每一条设置都在防一种误发布。
---

> [!KEY] main 每来一次提交，mirror.yml 就把 main 快进推送到公开仓库。推送从不强制：公开仓库如果多出了这边没有的提交，任务失败，交给人处理。

## 为什么要镜像

提交 `66453e4` 的说明是：「README 的安装命令指向公开仓库 159song/snow-skills，而开发在私有仓库 zxsong111/snow-skills 进行，公开仓库一直没有收到新内容。」用户执行 `claude plugin marketplace add 159song/snow-skills` 拿到的是公开仓库的内容，所以私有仓库的 main 必须持续地出现在那边。

## 工作流的每条设置防的是什么

| 设置 | 防的是 |
|---|---|
| 触发条件是 push 到 main，外加手动触发 | 只发布已经合并的东西 |
| `if: github.repository == 'zxsong111/snow-skills'` | 这个工作流文件自己也会被镜像过去。没有这条守卫，公开仓库里的副本会在收到推送后再跑一遍 |
| `fetch-depth: 0` | 带上完整历史。快进推送需要它 |
| `persist-credentials: false` | 不让 checkout 时写入的凭据留在 git 配置里，推送只用下面单独安装的那把密钥 |
| 写死 GitHub 的 ed25519 主机密钥，并开 `StrictHostKeyChecking=yes` | 推送不能被重定向到别的主机 |
| 推送用的是公开仓库的部署密钥，私钥存在这个仓库的 Actions secret 里 | 不需要个人账号的凭据；一把部署密钥只能写它所属的那一个仓库 |
| `git push git@github.com:159song/snow-skills.git HEAD:refs/heads/main`，没有 `--force` | 永不覆盖公开仓库的历史 |
| `concurrency` 设了组名，`cancel-in-progress: false` | 连续两次推送按顺序执行，前一次不会被后一次取消到一半 |

工作流开头两行注释概括了原则：「The push is a plain fast-forward. It is never forced: if the public main has commits this repository lacks, the job fails and a person decides what to do.」

> [!PITFALL] 已核实的缺口：镜像不等测试。mirror.yml 没有 `needs` 或 `workflow_run` 这样的依赖，tests.yml 和它是被同一次 push 各自触发的。也就是说 main 上的测试变红，镜像照常发布。合并前是否强制要求测试通过，取决于分支保护的设置，仓库文件里看不到。

## 在 Codex 里测试本地版本：只从已提交的文件导出

README 给出的做法不是把仓库目录直接加为安装源，而是先导出：

```bash
mkdir -p ~/.local/share/snow-skills
plugin_src=$(mktemp -d ~/.local/share/snow-skills/local.XXXXXXXX)
git archive HEAD .claude-plugin .codex-plugin skills output-styles README.md LICENSE | tar -x -C "$plugin_src"
codex plugin marketplace add "$plugin_src"
codex plugin add snow-skills@snow-skills
```

提交 `0652f5a` 把早先的 `codex plugin marketplace add .` 改成了这个写法，README 给的理由是：「Codex 会将本地安装源复制到缓存；保留导出目录供后续刷新」。

`git archive HEAD` 还有两个没写出来的效果（我的推断）：只导出 6 个路径，所以 tests/、docs/ 和那份 PDF 不进入安装源；而且它取的是 HEAD，工作区里未提交的改动和未跟踪的目录（比如这个学习工作区）都不会混进去。

> [!NOTE] 一处不一致：本地导出只有 6 个路径，而正式安装时 `source: "./"` 带上的是整个仓库。同一次提交在两种安装方式下装进去的内容并不相同。

## .gitignore 里一条 anchoring 的用意

`065f08c` 把忽略规则从 `evals/` 改成了 `/evals/`，提交说明是「只忽略根目录的 evals/，包内的评测用例可以入库」。根目录的 evals/ 是评测工具的产物，而 `skills/orchestra-auto/evals/` 是要随插件发布的评测用例，两者同名。前面加一个斜杠，规则就只匹配仓库根目录下的那一个。

## 走查：从分支提交到用户更新

1. 在分支上提交，开 PR。tests.yml 被 pull_request 事件触发，在 2 个操作系统乘 2 个 Python 版本的矩阵上运行测试（macOS 上少运行一个模块）。
2. 合并到 main。这一次 push 同时触发 tests.yml 和 mirror.yml，两者互不依赖。
3. mirror.yml 通过仓库守卫，检出完整历史，把部署密钥写进 `~/.ssh/mirror_key`，用写死的 known_hosts 执行推送。公开仓库的 main 是本次提交的祖先时快进成功；两边分叉时任务失败。
4. 公开仓库收到的副本里也有 mirror.yml，但守卫让它不运行。
5. 用户那边执行 `claude plugin marketplace update snow-skills`，再更新插件，拿到的就是公开仓库当前的 main。

## 来源

1. [.github/workflows/mirror.yml](.github/workflows/mirror.yml)
2. [.github/workflows/tests.yml](.github/workflows/tests.yml)
3. [README.md：安装、Codex CLI、发布](README.md)
4. 提交 `66453e4`、`0652f5a`、`065f08c`，见 `git log`
