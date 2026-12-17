# Agent 管理模块设计计划书（agent）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成 Agent 管理模块在 V2 RBAC 下的设计：10 个接口声明 `agent:*` 权限码、Agent 列表/创建/详情/编辑/测试/版本/监控路由声明权限、列表与详情/版本页的启停、编辑、删除、回滚按钮按权限显隐。

**Architecture:** 后端 `src/modules/agent` 保持 `api → service → repository → model` 分层；`api.py` 为 10 条路由注入 `require_permission("agent:*")`；`Agent` 与 `AgentVersion` 一对多，`agents.model_id` 可空外键关联 `models`。前端路由按 PRD FR-4.3 映射由 `RequirePermission` 包裹，页面按钮通过 `useAuth().hasPermission` 控制。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-3.2、FR-4.2~FR-4.4、§6.1、AC-B2~B4、AC-C1、AC-C3、AC-C6、AC-C10）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、5、6、7）。

## 全局约束

- Agent 接口权限码：`agent:list`、`agent:create`、`agent:update`、`agent:delete`、`agent:status`、`agent:publish`、`agent:rollback`。
- 同一类状态切换接口共用一个权限码：启动/停止共用 `agent:status`。
- 只读接口（列表、详情、版本列表、测试页、监控页）共用 `agent:list`。
- 路由权限：`/agents` → `agent:list`；`/agents/create` → `agent:create`；`/agents/:id`、`/agents/:id/test`、`/agents/:id/versions`、`/agents/:id/monitor` → `agent:list`；`/agents/:id/edit` → `agent:update`。
- 当前前端 Agent 页面未见发布入口；若实现时页面存在发布入口，按 `agent:publish` 控制显隐（PRD FR-4.4 说明）。
- 前端无权限按钮不渲染；写操作失败展示可见错误提示。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **仅有 `agent:list` 无 `agent:create`**：直接访问 `/agents/create` 显示 403 页面；列表无「新建 Agent」按钮 → Task 2、AC-C3。
2. **启停按钮权限独立**：列表行内播放/暂停图标与详情页启用/停用按钮均按 `agent:status` 显隐，不随 `agent:update` → Task 2。
3. **版本页回滚权限**：`POST /agents/{agent_id}/rollback` 需要 `agent:rollback`；行内回滚按钮按该权限显隐 → Task 2。
4. **发布权限预留**：后端 `POST /agents/{agent_id}/publish` 声明 `agent:publish`；前端当前无入口，若新增必须按 `agent:publish` 控制 → 风险/说明。
5. **无权限优先于资源不存在**：无 `agent:delete` 用户删除不存在 Agent 返回 403 → Task 1、AC-B8。
6. **路由参数顺序**：`/agents/create` 必须位于 `/agents/:id` 之前匹配（`App.tsx` 现有顺序已满足）；改造不得破坏 → Task 2 验证。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/agent/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py` |
| 前端代码 | `app/src/pages/agent/{List,Create,Detail,Test,Versions,Monitor}.tsx`、`app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx` |
| 本版本范围 | Agent 接口权限声明、Agent 路由守卫、页面按钮权限与错误提示 |
| 不在范围 | Agent 对话/推理后端接口、Agent 发布入口新增、Agent 监控数据真实采集、数据级权限 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `agent/api.py` | 10 条路由：创建、列表、详情、更新、删除、启动、停止、发布、版本列表、回滚 | 逐条注入 `require_permission("agent:*")` |
| `agent/service.py` | Agent CRUD、状态切换、语义化版本发布（写入 `AgentVersion` 快照）、回滚 | 不变 |
| `agent/repository.py` | 分页与详情查询 | 不变 |
| `agent/model.py` | `Agent`（`config` JSON、`model_id` 外键 `SET NULL`）、`AgentVersion`（`agent_id` 外键） | 不变 |
| `agent/schema.py` | `AgentCreate`、`AgentUpdate`、`AgentRead`、`AgentVersionRead`、`PublishRequest`、`RollbackRequest` | 不变 |
| `pages/agent/List.tsx` | Agent 列表、搜索、行内启停/编辑/删除 | 按钮权限显隐 + 错误提示 |
| `pages/agent/Detail.tsx` | Agent 详情、编辑入口、启用/停用、版本历史入口 | 按钮权限显隐 + 错误提示 |
| `pages/agent/Create.tsx` | 创建/编辑 Agent 表单（路由复用） | 保存由路由权限保证 |
| `pages/agent/Versions.tsx` | 版本历史列表、回滚 | 行内回滚按 `agent:rollback` 显隐 |
| `pages/agent/Test.tsx`、`Monitor.tsx` | 测试与监控（只读演示） | 仅受路由 `agent:list` 保护 |

### 2.2 Agent 接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `POST /api/v1/agents` | `agent:create` | 创建 Agent |
| `GET /api/v1/agents` | `agent:list` | 分页列表 |
| `GET /api/v1/agents/{agent_id}` | `agent:list` | 详情 |
| `PUT /api/v1/agents/{agent_id}` | `agent:update` | 更新 Agent |
| `DELETE /api/v1/agents/{agent_id}` | `agent:delete` | 删除 Agent（级联版本） |
| `POST /api/v1/agents/{agent_id}/start` | `agent:status` | 启动 Agent |
| `POST /api/v1/agents/{agent_id}/stop` | `agent:status` | 停止 Agent |
| `POST /api/v1/agents/{agent_id}/publish` | `agent:publish` | 发布版本 |
| `GET /api/v1/agents/{agent_id}/versions` | `agent:list` | 版本列表（只读） |
| `POST /api/v1/agents/{agent_id}/rollback` | `agent:rollback` | 回滚版本 |

### 2.3 前端路由与权限

| 路由 | 页面 | 所需权限 |
|------|------|----------|
| `/agents` | Agent 列表 | `agent:list` |
| `/agents/create` | 创建 Agent | `agent:create` |
| `/agents/:id` | Agent 详情 | `agent:list` |
| `/agents/:id/edit` | 编辑 Agent | `agent:update` |
| `/agents/:id/test` | Agent 测试 | `agent:list` |
| `/agents/:id/versions` | Agent 版本 | `agent:list` |
| `/agents/:id/monitor` | Agent 监控 | `agent:list` |

### 2.4 启停流程

```mermaid
sequenceDiagram
    participant U as 用户（Agent 列表/详情）
    participant FE as 前端 apiClient
    participant API as agent/api.py
    participant DEP as require_permission
    participant SVC as AgentService
    participant DB as SQLite
    U->>FE: 点击启停图标
    FE->>API: POST /api/v1/agents/{id}/start 或 /stop
    API->>DEP: 认证 + 校验 agent:status
    alt 无权限
        DEP-->>FE: code=403 "无权限执行该操作"
        FE->>FE: 展示错误提示，保持登录
    else 有权
        DEP->>SVC: 切换 Agent 状态
        SVC->>DB: 更新 agents.status
        SVC-->>FE: AgentRead
        FE->>FE: 刷新列表/详情
    end
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class Agent {
        +int id
        +str name
        +str description
        +str type
        +str status
        +int model_id
        +json config
        +decimal success_rate
        +int call_count_7d
        +str version
        +str created_by
        +AgentVersion[] versions
    }
    class AgentVersion {
        +int id
        +int agent_id
        +str version
        +json config
        +str changelog
        +bool is_current
        +str published_by
        +datetime published_at
    }
    class LLMModel {
        +int id
        +str model_id
        +str name
    }
    Agent "1" --> "0..*" AgentVersion : 版本快照
    LLMModel "0..1" --> "0..*" Agent : 被引用
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    AGENTS ||--o{ AGENT_VERSIONS : "agent_id"
    MODELS |o--o{ AGENTS : "model_id SET NULL"

    AGENTS {
        bigint id PK "自增"
        varchar name "200"
        text description "可空"
        varchar type "50, conversation/tool/analysis/creative/workflow"
        varchar status "50, active/inactive/error/draft 默认 draft"
        bigint model_id FK "models.id SET NULL, 可空"
        json config "可空, 完整配置"
        decimal success_rate "5,2 默认 0"
        integer call_count_7d "默认 0"
        varchar version "50, 默认 v0.1"
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    AGENT_VERSIONS {
        bigint id PK "自增"
        bigint agent_id FK "agents.id CASCADE"
        varchar version "50"
        json config "可空, 配置快照"
        varchar changelog "500, 可空"
        boolean is_current "默认 false"
        varchar published_by "100, 可空"
        datetime published_at "可空"
        datetime created_at
        datetime updated_at
    }
    MODELS {
        bigint id PK
        varchar model_id UK "100"
        varchar name "100"
    }
```

- `Agent.versions` 按 `id desc` 排序并配置 `cascade="all, delete-orphan"`。
- 完整字段字典见 `database-plan.md` 4.14、4.15、4.7。

## 四、UI 设计（页面设计）

### 4.1 页面清单

| 路由 | 页面 | 原型 |
|------|------|------|
| `/agents` | Agent 列表 | `docs/ui/v2_agents.html`（列表区块） |
| `/agents/create`、`/agents/:id/edit` | 创建/编辑 Agent | `docs/ui/v2_agents.html`（表单区块） |
| `/agents/:id` | Agent 详情 | `docs/ui/v2_agents.html`（详情区块） |
| `/agents/:id/test` | Agent 测试 | `docs/ui/v2_agents.html`（测试区块） |
| `/agents/:id/versions` | Agent 版本 | `docs/ui/v2_agents.html`（版本区块） |
| `/agents/:id/monitor` | Agent 监控 | `docs/ui/v2_agents.html`（监控区块） |

### 4.2 页面结构与组件

**Agent 列表 `/agents`**

- 顶部工具栏：标题「Agent管理」；主按钮「新建 Agent」；搜索框。
- 表格列（现状）：`名称`、`类型`、`状态`（草稿/运行中/已停止/异常徽标）、`成功率`、`调用量(7天)`、`版本`、`操作`。
- 行内图标按钮：启停（Play/Pause）、编辑（Settings，跳转 `/agents/:id/edit`）、删除（Trash2，二次确认）。
- 行点击跳转详情（按 PRD 交互约定保留行内按钮）。

**Agent 详情 `/agents/:id`**

- 基本信息卡片与配置摘要；当前按钮：「编辑」（跳转编辑页）、「启动/停止」（状态切换，按当前状态显示对应文案）、版本历史页签及「查看全部」按钮（跳转 `/agents/:id/versions`）。当前详情页无测试/监控链接，`/agents/:id/test`、`/agents/:id/monitor` 仅通过直达路由访问并按 `agent:list` 保护。

**Agent 创建/编辑页 `/agents/create`、`/agents/:id/edit`**

- 表单字段（现状）：名称、描述、类型下拉（对话型/工具型/分析型/创作型/工作流）、右侧「模型配置」卡片（系统提示词、Temperature、Max Tokens 等 `config` 配置项）及 RAG/工具相关配置；底部「取消」「保存」按钮（保存由路由权限保证）；提交失败展示后端 `message`。当前页面未调用 `GET /models` 加载模型下拉。

**Agent 版本页 `/agents/:id/versions`**

- 版本列表：版本号、变更说明、发布者、发布时间、是否当前版本、操作；行内「回滚」按钮按 `agent:rollback` 显隐，回滚前确认。

**Agent 测试/监控页**

- 只读演示页面，路由权限 `agent:list`；不发写请求。

### 4.3 权限显隐规则

| 页面 / 操作 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 侧边栏「Agent管理」 | `agent:list` | 不渲染菜单项 |
| 路由 `/agents`、`/agents/:id`、`/agents/:id/test`、`/agents/:id/versions`、`/agents/:id/monitor` | `agent:list` | 403 页面 |
| 路由 `/agents/create` | `agent:create` | 403 页面 |
| 路由 `/agents/:id/edit` | `agent:update` | 403 页面 |
| 列表「新建 Agent」 | `agent:create` | 不渲染 |
| 列表行内启停（Play/Pause） | `agent:status` | 不渲染 |
| 列表行内编辑（Settings） | `agent:update` | 不渲染 |
| 列表行内删除（Trash2） | `agent:delete` | 不渲染 |
| 详情「编辑」 | `agent:update` | 不渲染 |
| 详情「启动 / 停止」 | `agent:status` | 不渲染 |
| 详情「进入版本历史」 | `agent:list` | 页面已有，保持可见 |
| 版本页「回滚」 | `agent:rollback` | 不渲染 |
| 创建/编辑页保存 | 路由权限 `agent:create`/`agent:update` | 由路由保证 |
| 发布入口（若页面存在/后续新增） | `agent:publish` | 不渲染 |

### 4.4 静态原型要求（`docs/ui/v2_agents.html`）

- 补充权限态演示：管理员全部可见；运营人员可见列表/详情/版本/测试/监控，无「新建 Agent」、行内启停/编辑/删除、详情编辑/启停、版本回滚；无 `agent:list` 时菜单隐藏并演示 `/403`。
- 仅 `agent:list` 用户直接访问 `/agents/create` 的 403 页面演示。
- 交互演示：启停状态切换、删除确认、回滚确认、保存 loading、错误提示。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：10 条受保护接口 = agent 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: Agent 10 条路由声明权限码

**Files:**
- Modify: `src/modules/agent/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 10 条路由注入 `Depends(require_permission("agent:*"))`；启动/停止均使用 `agent:status`。
- [ ] **Step 2:** 路由覆盖测试确认 agent 资源 10 条映射完整；集成测试确认无 token 401、`operator` 调用 `POST /agents` 与 `/start` 返回 403、管理员放行、无权限用户删除不存在 Agent 返回 403。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: Agent 路由守卫与页面按钮权限

**Files:**
- Modify: `app/src/App.tsx`、`app/src/pages/agent/List.tsx`、`Detail.tsx`、`Versions.tsx`（`Create.tsx` 保存由路由保证；`Test.tsx`/`Monitor.tsx` 仅路由保护）

- [ ] **Step 1:** 在 `App.tsx` 按 2.3 为 7 条 Agent 路由包裹对应 `RequirePermission`；保持 `agents/create` 在 `agents/:id` 之前的声明顺序。
- [ ] **Step 2:** `agent/List.tsx` 按 4.3 包裹「新建 Agent」、行内启停（Play/Pause）、行内编辑（Settings）、行内删除（Trash2）。
- [ ] **Step 3:** `agent/Detail.tsx` 包裹「编辑」（`agent:update`）与「启用/停用」（`agent:status`）；「查看版本历史」保持可见。
- [ ] **Step 4:** `agent/Versions.tsx` 行内「回滚」按 `agent:rollback` 包裹。
- [ ] **Step 5:** 删除、启停、保存、回滚失败时展示可见错误提示（403 优先后端 `message`），不得仅 `console.error`。状态：**未完成**。

### Task 3: 发布入口核查

- [ ] **Step 1:** 检查 Agent 各页面是否存在发布按钮/入口；若存在，按 `agent:publish` 包裹；若不存在，保持后端接口声明并记录。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部 Agent 接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/agents` | 200 正常返回 |
| AC-B4 | `operator` 调用 `POST /api/v1/agents` | `code=403`，`message="无权限执行该操作"` |
| AC-C1 | `operator` 登录查看 Agent | 列表无「新建 Agent」「删除」按钮，详情无「编辑」按钮 |
| AC-C3 | 用户仅有 `agent:list` 无 `agent:create` | 直接访问 `/agents/create` 显示 403 页面；列表无「新建 Agent」按钮 |
| AC-C6 | 权限收回后点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-C10 | 管理员登录 | Agent 页面、菜单、按钮与 V1 行为一致，原有业务流程回归通过 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 前端当前无发布入口，`agent:publish` 仅后端接口声明 | PRD FR-4.4 已说明；后续新增发布入口必须按 `agent:publish` 控制 |
| R2 | 删除 Agent 时 `delete_agent` 通过 ORM 对象 `delete(agent)` 删除，`Agent.versions` 配置 `cascade="all, delete-orphan"`，会话级联会删除版本；SQLite 外键关闭不影响该 ORM 级联 | 实现验证时直查 `agent_versions` 确认无残留 |
| R3 | 删除关联模型时 `agents.model_id` 依赖 `SET NULL`，SQLite 未开启外键约束，不会自动置空 | 与 `model-plan.md` 风险 R3 同源；实现验证时确认，如需严格一致可在 `ModelService.delete_model` 显式置空 |
| R4 | 创建/编辑页当前未加载模型列表；若后续页面为 `model_id` 补充模型下拉（需调用 `GET /models`），将需要 `model:list` 权限 | 本版本不新增模型下拉；后续补充时按权限组合约束处理并在页面展示 403 提示（PRD R5 同类） |
| R5 | 测试/监控页为演示页面，数据来源沿用 V1 | 本版本不调整功能，仅受路由 `agent:list` 保护 |
| R6 | 版本号规则沿用 V1 语义化字符串 | 本版本不改业务逻辑 |
