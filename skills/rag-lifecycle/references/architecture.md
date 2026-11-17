# rag-lifecycle 整体架构图

两层：上半 **skill 运行层**（agent 如何路由），下半 **RAG 系统层**（15 章生命周期的真实架构）；虚线为跨层驱动关系。渲染：GitHub / Typora / VS Code（Mermaid 插件）/ mermaid.live。

```mermaid
flowchart TD
    subgraph SK["skill 运行层"]
        USER(["用户请求<br/>设计 · 构建 · 运维"])
        ROUTE{"第 0 步 阶段路由<br/>SKILL.md 判断表"}
        DESIGN["设计期<br/>工具工作流 · 评测基线收尾"]
        TOOLS["确定性工具层<br/>chunking_optimizer · designer · evaluator"]
        BUILD["构建期<br/>按章节地图落地各环节"]
        PROD["生产期<br/>检查清单守门 · 变更与发布"]
        REF["参考层<br/>43 篇指南 · 15 章生产检查清单"]
    end

    subgraph SYS["RAG 系统层 · 15 章生命周期"]
        OFF["离线管线 01-06<br/>需求 · 数据模型 · 摄取 · chunking · embedding · 索引"]
        SOR[("事实层 Postgres<br/>Document · Version · ACL · lineage")]
        IDX[("派生索引<br/>向量库 · 可整体重建")]
        ON["在线管线 07-11<br/>混合检索 · 重排 · 上下文 · 生成 · 引用"]
        EVALX["12 评测<br/>分片阈值 · CI 回归门禁"]
        SEC["13 安全<br/>信任边界 · 防注入 · 投毒防线"]
        OBS["14 可观测<br/>分片面板 · 告警"]
        DEP["15 部署<br/>索引版本 · 不停机重建 · 回滚"]
    end

    USER --> ROUTE
    ROUTE -->|"还没有系统"| DESIGN
    ROUTE -->|"架构已定"| BUILD
    ROUTE -->|"已上线"| PROD
    DESIGN --> TOOLS
    TOOLS -. "验证循环 · 一次只改一个变量" .-> TOOLS
    TOOLS -. 指南兜底 .-> REF
    BUILD --> REF
    PROD --> REF

    DESIGN -. 设计产出 .-> OFF
    BUILD -. 实现 .-> OFF
    BUILD -. 实现 .-> ON
    PROD -. 上线运维 .-> DEP
    TOOLS -. 评测贯穿 .-> EVALX

    OFF --> SOR --> IDX --> ON
    ON -. 引用重新授权 .-> SOR
    SEC --- ON
    EVALX -. 回归门禁卡发布 .-> DEP
    DEP -. "Shadow · Canary 对比" .-> OBS
```

**读图要点**：

- **两个唯一入口**：skill 层一切从 `ROUTE` 进；系统层权限与版本的唯一事实来源是 `SOR`——`IDX` 只被 `SOR` 单向派生，`ON` 取内容走 `IDX`、验权限必须回 `SOR`。
- **TOOLS 自环** = SKILL.md 第 4 步验证循环；它同时连 `EVALX`，评测贯穿全阶段。
- **SEC 横切在线管线**（`---`）：ACL 强制过滤做在检索入口，不是事后补丁。
