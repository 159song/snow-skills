---
part: orchestra-auto · 后半
title: 进度看板：一个只读的单例服务，坏了也不影响任何一次派活
lede: 看板是最容易做错的部分，因为它有用，于是容易被当成事实的来源。这里的处理办法是把它的地位压到最低：只读、只是投影、坏了只记一个缺口。
---

> [!KEY] 每个用户只有一个看板服务，所有协调者共用它。它只绑定 127.0.0.1，只接受 GET，按 Run 隔离。它的全部状态都在文件里，所以随时可以重启；它启动失败时，派发照常进行。

## 三个需求

- **单例。** 改造前，每个协调者各起一个看板服务，无法共享。现在 `open` 是唯一会启动或接管这个服务的命令。
- **投影。** 看板读的是每个 Run 的 `progress.json`，而它从来不是权威。看板上「已合并」「票已关闭」这样的状态，只能由协调者在拿到真实证据之后写入。
- **不阻断。** 事故 F17：看板在显示进程启动失败时返回 1，在 `set -e` 下协调者在派发前就中止了。不变量 I5 规定看板失败只记缺口。

## 目录与三个接口

服务的数据在仓库外、按用户划分，默认 `~/.orca/progress`，权限 0700：

```text
$ORCA_PROGRESS_HOME
├── server.json        {pid, port, protocol_version, started_at, binary_version}
├── startup.lock       只在启动期间持有的排他锁
├── starting.json      启动崩溃窗口的标记
├── runs/
│   └── run_xxx.json   {run_id, state_path, registered_at, label}
└── archive/           只由显式的 registry prune 写入的可逆归档
```

HTTP 面只有三个只读的 GET，没有任何写接口：

| 接口 | 返回 |
|---|---|
| `/health` | 服务状态、已登记的 Run、它们的短标签和状态。只暴露 Run 的 id 和标签，绝不暴露状态文件的路径 |
| `/?run=<id>` | 那一个 Run 的页面：概览、需要注意的事项、任务、worker、交付证据、事件 |
| `/snapshot?run=<id>` | 那一个 Run 的 JSON 快照，省略私有的回执 |

跨 Run 的读取只有一处：`/health` 为了列出标签和状态，把每个已登记 Run 的状态各读一次。快照损坏或读不到返回 503 并把该 Run 标为不可用；不认识的 Run 返回 404。服务和 `open` 都不修复、不删除任何描述文件或快照。

## 启动算法

并发启动是最容易出错的地方，所以整个过程在一把排他锁下面进行，等锁最多 10 秒：

1. 读 `server.json`，用 500 毫秒的超时探测 `/health`。
2. 健康且协议版本兼容：把本 Run 登记进去，打开页面，释放锁。
3. 健康但不兼容，或者探测超时、返回 5xx：**不杀旧服务，也不删它的文件**。本 Run 回退到单独的 `serve --state`，标记为降级，台账记一个缺口。
4. 连接被拒绝，这才能确定旧服务已经死了：删除过期的 `server.json`，启动新的服务，端口由系统分配；写下 `starting.json`，最多等 5 秒直到 `/health` 可用；用临时文件、fsync、改名、再对目录 fsync 的方式写入新的 `server.json`；登记本 Run；删除 `starting.json`。
5. 并发的调用者如果看到 `starting.json`，就去探测并接管那个已经健康的服务；只有 `starting.json` 里记的进程确实已经死了，才会删除它。

第 3 步的原则和台账那边一样：分不清的时候不动。「超时」可能意味着旧服务卡住了但仍然活着，杀掉它会毁掉别的 Run 正在看的东西。

## 安全边界

这个服务的信任模型是单用户、只在本机。为此有一组硬性设置：

- 只绑定 127.0.0.1 的 IPv4 地址；非 GET 的请求返回 405。
- 请求头里的 Host 必须是 localhost 或 127.0.0.1，否则在路由之前就返回 403。这是为了防 DNS 重绑定：否则一个恶意网页可以让你的浏览器以本机身份去读这个服务。
- 每个响应都带一条严格的 Content-Security-Policy，其中 `default-src 'none'`；另外禁止缓存、禁止嗅探内容类型、禁止被嵌进框架、不带 referrer。
- 不加载任何外部字体或资源；文件名、提交号这类值一律按纯文本显示，只有不含凭据的 HTTP 链接才渲染成可点击。

## 页面的自我恢复

页面每次轮询有 8 秒的超时。超时或失败时，页面保留最后一次有效的视图，并在旁边显示出错的时间，而不是变成一片空白。页面内的刷新按钮立即重读；切回这个标签页时触发一次去抖的立即刷新。已经结束的 Run 在顶栏的下拉列表里默认折叠。

## 清理只能显式进行

自动删除仍然被禁止。唯一的清理入口是 `registry prune`，它只归档已经结束的 Run，默认归档 7 天以前的，并且无论如何保留最近 10 个。它支持 `--dry-run`，归档是先全部复制成功再删除原文件，任何一步失败就回滚；读不了的描述文件和状态永远不清理。

## 退出码的约定

目的只有一个：让调用方不必在看板的退出码上分支。reference 里规定的调用方式是一律带 `--json`，并用一段固定的包装代码接住它的输出。实际的行为是：

- 带 `--json` 时，降级也返回 0，JSON 里带 `degraded: true` 和原因。
- 不带 `--json` 时，降级返回 1，并在标准错误里打印一句以「Progress warning (continue orchestration)」开头的话。
- 调用方的输入有错或状态损坏，返回 1。这是调用方的 bug，不是派发失败。

所以协调者拿到非零的退出码，只记一个缺口然后继续；派发的控制流从不依赖看板命令的退出码。对账和补登记写入的记录带 `bookkeeping: true`，不刷新「最后观测时间」，所以一次对账不会把一个早已停摆的 worker 洗新。

> [!NOTE] 同一个仓库里的两个网页服务，信任模型正好相反。这个看板只绑本机、只读、校验 Host；而 learn-socratic 的学习面板默认绑定 0.0.0.0、没有登录，因为你要从别的网络和手机上看它。两者各自写明了适用的场景，不能互相照搬。

## 来源

1. [docs/orchestra-auto/design/dashboard-architecture.md](docs/orchestra-auto/design/dashboard-architecture.md)
2. [docs/orchestra-auto/design/orchestration-stability.md：5.1、5.7 单例进度看板](docs/orchestra-auto/design/orchestration-stability.md)
3. [oa/references/ledger-and-dashboard.md](oa/references/ledger-and-dashboard.md)
4. [oa/scripts/progress.py](oa/scripts/progress.py)
