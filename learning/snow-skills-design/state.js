window.LEARN_STATE = {
  "schema": 1,
  "topic": "snow-skills 插件的设计与日常使用",
  "mission": "能独立往插件里加 skill，并在日常开发中选对 skill、判断何时交给 orchestra-auto 编排。",
  "status": "learning",
  "target_level": 4,
  "updated_at": "2026-12-02T09:24:42Z",
  "focus": "overview",
  "subskills": [
    {
      "id": "overview",
      "name": "总览与速查",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "plugin-packaging",
      "name": "插件骨架与双端清单",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "skill-anatomy",
      "name": "skill 的结构与写法",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "flow-skills-design",
      "name": "流程 skill 的系统设计",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "orchestra-front",
      "name": "orchestra-auto：分工、路由与派发",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "orchestra-back",
      "name": "orchestra-auto：台账、验收与收尾",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "learn-explain-design",
      "name": "learn-socratic 与 explain 的设计",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "rag-design",
      "name": "rag-lifecycle 的设计",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "piagent-design",
      "name": "dg-piagent 的设计",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    },
    {
      "id": "books-design",
      "name": "books 的三档加载",
      "level": 0,
      "target": 4,
      "note": "未考查：用户选择只听讲解。"
    }
  ],
  "records": [
    {
      "at": "2026-12-02T08:02:16Z",
      "subskill": "plugin-packaging",
      "question": "skill 分几类，orchestra-auto 与 tdd/code-review 的关系",
      "verdict": "wrong",
      "misconception": "未作答（不知道）",
      "unprompted": true
    }
  ],
  "lessons": [
    {
      "file": "lessons/0001-catalog.html",
      "title": "目录：46 个 skill 和 38 页讲解",
      "subskill": "overview"
    },
    {
      "file": "lessons/0002-daily-choice.html",
      "title": "日常开发：按处境选 skill",
      "subskill": "overview"
    },
    {
      "file": "lessons/0003-orchestra-takeover.html",
      "title": "何时让 orchestra-auto 接管，接管之后会发生什么",
      "subskill": "overview"
    },
    {
      "file": "lessons/0004-add-a-skill.html",
      "title": "新增一个 skill 并发布：要改的地方，和每一步背后的原因",
      "subskill": "overview"
    },
    {
      "file": "lessons/0005-two-hosts.html",
      "title": "一份内容，两个宿主：清单为什么一个逐条列、一个只给目录",
      "subskill": "plugin-packaging"
    },
    {
      "file": "lessons/0006-output-style.html",
      "title": "输出风格 ste-80：同一份正文，两条注入路径，其中一条还没被验证过",
      "subskill": "plugin-packaging"
    },
    {
      "file": "lessons/0007-contract-tests.html",
      "title": "用测试守住会漂移的东西：清单、版本号、CI 配置",
      "subskill": "plugin-packaging"
    },
    {
      "file": "lessons/0008-release-mirror.html",
      "title": "发布：私有仓库开发，main 自动镜像到公开仓库",
      "subskill": "plugin-packaging"
    },
    {
      "file": "lessons/0009-skill-anatomy.html",
      "title": "skill 的解剖：一个目录里有什么，谁能调用谁",
      "subskill": "skill-anatomy"
    },
    {
      "file": "lessons/0010-writing-for-agents.html",
      "title": "writing-for-agents：这套 skill 背后的写法规范",
      "subskill": "skill-anatomy"
    },
    {
      "file": "lessons/0011-flow-system-overview.html",
      "title": "这 27 个流程 skill 是一个系统：它要解决哪四种失败",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0012-config-contract.html",
      "title": "配置只写一次：setup-snow-skills 和它身后那份看不见的契约",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0013-frontier.html",
      "title": "前沿：同一个调度思路，用在问题、决策和票三个尺度上",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0014-durable-artifacts.html",
      "title": "五种耐久工件：词汇表、ADR、spec、票、agent 简报各自怎么写、为什么这么写",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0015-context-economy.html",
      "title": "上下文经济：阶段边界的五个选项，和 implement-spec 的并发模型",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0016-implement-review.html",
      "title": "实现与审查为什么分开：tdd 的接缝、code-review 的两条轴、retro 的闭环",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0017-diagnose-triage.html",
      "title": "排障与分诊：先拿到证据，再下结论的两个状态机",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0018-design-skills-wizard.html",
      "title": "设计类 skill 与 wizard：一套词汇、一次勘察、一个一次性原型、一段冻结的库",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0019-walkthrough.html",
      "title": "走查：给登录接口加限流，从 setup 到 retro 留下了哪些文件",
      "subskill": "flow-skills-design"
    },
    {
      "file": "lessons/0020-orchestra-split.html",
      "title": "协调者为什么不动手：分工、入口检查和选哪个 agent",
      "subskill": "orchestra-front"
    },
    {
      "file": "lessons/0021-routing-gate.html",
      "title": "路由门禁：17 条互斥分支，以及一条写操作就会触发的重入规则",
      "subskill": "orchestra-front"
    },
    {
      "file": "lessons/0022-flow-record.html",
      "title": "流程记录 flow.jsonl：把「这次打算做哪几步」从台账里分出来",
      "subskill": "orchestra-front"
    },
    {
      "file": "lessons/0023-preflight.html",
      "title": "派前预检：一张检查单、一份先落盘的回执，和一次只读的数据库探测",
      "subskill": "orchestra-front"
    },
    {
      "file": "lessons/0024-dispatch-comms.html",
      "title": "派发与通信：固定的动作顺序、worker 拿到的 spec、问题和答案怎么来回",
      "subskill": "orchestra-front"
    },
    {
      "file": "lessons/0025-failure-corpus.html",
      "title": "后半段的地基：17 起真实事故，和从它们归纳出的九条不变量",
      "subskill": "orchestra-back"
    },
    {
      "file": "lessons/0026-ledger.html",
      "title": "台账：仓库外的一行一条 JSON，只追加，按记录号去重",
      "subskill": "orchestra-back"
    },
    {
      "file": "lessons/0027-crash-windows.html",
      "title": "崩溃窗口与对账：动到一半崩了，恢复时怎么知道该不该重做",
      "subskill": "orchestra-back"
    },
    {
      "file": "lessons/0028-run-health.html",
      "title": "运行健康：五个状态、十一个信号，以及「不知道」这个状态",
      "subskill": "orchestra-back"
    },
    {
      "file": "lessons/0029-acceptance-closeout.html",
      "title": "验收与收尾：四级证据、十行清单，和释放 worker 之前必须满足的条件",
      "subskill": "orchestra-back"
    },
    {
      "file": "lessons/0030-dashboard.html",
      "title": "进度看板：一个只读的单例服务，坏了也不影响任何一次派活",
      "subskill": "orchestra-back"
    },
    {
      "file": "lessons/0031-learn-socratic.html",
      "title": "learn-socratic 完整模式的设计：一个状态文件、一块只读面板、一个不验证身份的服务",
      "subskill": "learn-explain-design"
    },
    {
      "file": "lessons/0032-explain.html",
      "title": "explain 的设计：每次都先问一句，选完形式才开始讲",
      "subskill": "learn-explain-design"
    },
    {
      "file": "lessons/0033-rag-routing.html",
      "title": "rag-lifecycle 的设计：先判断阶段，再用四条硬规则约束住一个容易过时的话题",
      "subskill": "rag-design"
    },
    {
      "file": "lessons/0034-rag-tools.html",
      "title": "rag-lifecycle 的三个工具：算法、一次真实运行，和为什么验证循环跑不起来",
      "subskill": "rag-design"
    },
    {
      "file": "lessons/0035-piagent-pack.html",
      "title": "dg-piagent 作为一个知识包：锁死版本、按意图索引、查不到就翻源码",
      "subskill": "piagent-design"
    },
    {
      "file": "lessons/0036-piagent-concepts.html",
      "title": "dg-piagent 教的几件事：两层事件、必改的三项、一个 reload 陷阱、一张接入核对表",
      "subskill": "piagent-design"
    },
    {
      "file": "lessons/0037-books.html",
      "title": "books 的设计：同一份规则存三种密度，入口用中文，正文保留英文",
      "subskill": "books-design"
    },
    {
      "file": "lessons/0038-defects.html",
      "title": "已知问题清单：这次通读里核实到的 37 处",
      "subskill": "overview"
    }
  ],
  "references": [],
  "notes": [
    "用户不想被提问：只讲解，不考查。除非用户主动要求，不要再问问题。",
    "讲解页由 src/*.md 经 build.py 生成：改页改 src，再运行 python3 build.py --state。",
    "learning/ 已按用户要求推送。合进 main 会自动镜像到公开仓库，合并前要先向用户确认。"
  ]
};
