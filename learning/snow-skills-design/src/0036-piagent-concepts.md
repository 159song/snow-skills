---
part: dg-piagent
title: dg-piagent 教的几件事：两层事件、必改的三项、一个 reload 陷阱、一张接入核对表
lede: 这个 skill 把自己踩过的坑写成了几条规则。它们的共同点是：出了问题不会报错，程序照常运行，只是你想要的事情静默地没有发生。
---

> [!KEY] pi-agent 的事件分两层，其中有几个事件只有扩展层的 pi.on 收得到。用 session.subscribe 去监听它们，处理函数会被调用，但里面判断事件类型的分支永远命中不了，也没有任何报错。

## 心智模型

```text
createAgentSession()        组装入口：Provider、工具、资源
  ├─ session.prompt(text)   驱动 agent 的主循环
  ├─ session.subscribe(fn)  外部订阅层：只读
  └─ 扩展 pi.on(...)         内部扩展层：可以拦截和修改
```

最简的用法只有几行：

```typescript
import { createAgentSession } from "@earendil-works/pi-coding-agent";

const { session } = await createAgentSession();
session.subscribe((event) => {
  if (event.type === "message_update" && event.assistantMessageEvent.type === "text_delta") {
    process.stdout.write(event.assistantMessageEvent.delta);
  }
});
try {
  await session.prompt("What files are in the current directory?");
} finally {
  session.dispose();
}
```

## 两层事件的分派表

| 事件 | 扩展层 pi.on | 外部层 session.subscribe |
|---|---|---|
| context、tool_call、tool_result、before_agent_start、input、model_select、thinking_level_select | 有 | 没有 |
| agent_start、agent_end、agent_settled、message_*、turn_*、tool_execution_*、session_info_changed | 有 | 有，个别字段有差异 |
| queue_update、compaction_*、auto_retry_*、thinking_level_changed 等 | 没有 | 有 |

中间那一行是两层共有的，payload 基本一致。上下两行各自独有。

我的推断是，只有扩展层才有的那几个事件都是拦截点：tool_call 可以返回 block，context 可以替换消息，before_agent_start 可以换系统提示词，input 可以做变换。拦截需要一个会等待处理函数并收集返回值的派发者，而外部层的订阅是只读的，承担不了。文档自己只给了这张分类表，没有解释原因；thinking_level_select 不能修改却也只在扩展层，算是例外。

## 两层各自的两个坑

- **扩展层的处理函数会被等待。** SKILL.md 的警告是：派发方会 await 你的处理函数，所以在里面做落库这类慢 I/O 必须改成发后不管，推进队列让后台去写，否则会阻塞 agent 的循环。
- **外部层的处理函数不被等待**，可以直接 await 写库。但 04-events.md 指出它没有任何 try/catch，监听器抛出的异步错误会变成未处理的拒绝。

所以选择哪一层的依据很实际：只需要共有的事件，比如把工具执行记录落库，用外部层；需要拦截或独有的事件，写成扩展，并且把慢操作挪出处理函数。

## agent_end 不等于结束

坑 1 的标题是「agent_end 不可靠」：它可能根本不触发，外层 `await session.prompt()` 于是不返回，SSE 连接一直挂着；重试时它又会触发多次。v0.83.0 起应该订阅 **agent_settled**：每次 prompt 只触发一次，在重试、压缩、队列都处理完之后才发出，两层都能收到。扩展层收到的 agent_end 里还被去掉了 willRetry 字段，看不到重试。

## 必改的三项默认值

入口里的「二开起步检查清单」说，这些默认值是 pi 编码助手的产品烙印：

| 项 | 默认值 | 为什么要改 |
|---|---|---|
| 系统提示词 | 硬编码的 pi 人设 | 不覆盖，agent 会自称在 pi 里工作的编码助手 |
| 可用工具 | read、bash、edit、write | 做垂直业务的 agent 要换成业务工具；多用户场景下 bash 是一个安全口子 |
| 会话存储 | 落盘到 `~/.pi/agent/sessions/` | 这是给单用户的命令行工具设计的；Web 多用户要用 `SessionManager.inMemory()`，再自己落库 |

## reload 的时序

`DefaultResourceLoader` 的构造函数只保存参数，什么都不加载，真正加载资源的是 `reload()`。

- 不给 `createAgentSession` 传 resourceLoader 时，SDK 内部会自己创建一个并调用 reload，所以不用管。
- 一旦自己传了，就必须自己 `await loader.reload()`。否则扩展的 factory 不会执行，在扩展里注册的 provider 也选不到。症状同样是静默的。

## 企业内网接口能不能接

场景 H07 回答的是「能不能接」「怎么配」。它给自己的定位很清楚：不代测，因为 agent 一般访问不到内网；也不是最终判定，因为「文档说支持不等于真的支持」。它产出两样东西：一份评估，和一份 models.json 的初稿。

三条硬性要求，任何一条不满足就接不了，或者需要在前面加一层转换：

1. 接口是 `POST {baseUrl}/chat/completions`，带 OpenAI 风格的 messages 数组。
2. 支持 SSE 流式。pi 永远发送 `stream: true`，没有非流式模式。
3. 鉴权是标准的 Bearer。其他鉴权方式用 headers 字段配置。

其余的差异逐项映射到 models.json 里的兼容字段，比如 token 上限的参数名、流式响应里是否真的返回用量、是否支持工具定义。原则是「多数情况先别填，先跑通，报什么错再对号入座」。实测由你来做，它负责解读你贴回来的响应和报错。

> [!PITFALL] 一处已核实的数字不一致：SKILL.md 说扩展独有的事件是 6 个，04-events.md 说 7 个，多出来的那个是 thinking_level_select。

## 来源

1. [skills/dg-piagent/SKILL.md](skills/dg-piagent/SKILL.md)
2. [skills/dg-piagent/references/sdk_doc/04-events.md](skills/dg-piagent/references/sdk_doc/04-events.md)
3. [skills/dg-piagent/references/scenarios/A06-load-extensions.md](skills/dg-piagent/references/scenarios/A06-load-extensions.md)
4. [skills/dg-piagent/references/scenarios/H07-enterprise-interface.md](skills/dg-piagent/references/scenarios/H07-enterprise-interface.md)
5. [skills/dg-piagent/references/scenarios/F01-session-persistence.md](skills/dg-piagent/references/scenarios/F01-session-persistence.md)
