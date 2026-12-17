# 工具管理模块设计计划书（tool）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成工具管理模块在 V2 RBAC 下的设计：8 个接口声明 `tool:*` 权限码、工具列表/创建/详情路由声明权限、工具列表与详情页的创建、启停、编辑、删除、测试按钮按权限显隐，并记录 `/tools/:id/edit` 路由未注册的已知限制。

**Architecture:** 后端 `src/modules/tool` 保持 `api → service → repository → model` 分层；`api.py` 为 8 条路由注入 `require_permission("tool:*")`；启用/禁用共用 `tool:status`。前端路由 `/tools` 按 `tool:list`、`/tools/create` 按 `tool:create`、`/tools/:id` 按 `tool:list` 守卫；页面按钮通过 `useAuth().hasPermission` 控制。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-3.2、FR-4.2~FR-4.4 及注、§6.1、AC-B2~B4、AC-C1、AC-C2、AC-C6、AC-C10）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（S2、用户评审确认第 3 项）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、6、7）。

## 全局约束

- 工具接口权限码：`tool:list`、`tool:create`、`tool:update`、`tool:delete`、`tool:status`、`tool:test`。
- 启用/禁用共用 `tool:status`；列表/详情共用 `tool:list`。
- 路由权限：`/tools` → `tool:list`；`/tools/create` → `tool:create`；`/tools/:id` → `tool:list`。
- `/tools/:id/edit` 路由在 V1 未注册（会落入「页面开发中」占位）；本版本只按 `tool:update` 控制列表与详情「编辑」按钮显隐，不新增工具编辑页面。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 前端无权限按钮不渲染；写操作（创建、启停、删除、测试）失败展示可见错误提示。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **无 `tool:list` 的用户**：侧边栏不显示「工具管理」；地址栏直接访问 `/tools` 显示 403 页面，且不发业务数据请求、不渲染列表 → Task 2、AC-C2。
2. **启停共用权限**：`POST /tools/{id}/enable` 与 `/disable` 均声明 `tool:status`；列表行内开关图标与详情启用/禁用按钮按该权限显隐 → Task 1/2。
3. **测试权限**：`POST /tools/{id}/test` 需要 `tool:test`；详情页「测试」按钮按该权限显隐 → Task 2。
4. **编辑按钮与未注册路由**：点击「编辑」跳转 `/tools/:id/edit` 落入「页面开发中」占位；本版本不新增页面，仅按 `tool:update` 控制按钮 → 风险 R1。
5. **无权限优先于资源不存在**：无 `tool:delete` 用户删除不存在工具返回 403 → Task 1、AC-B8。
6. **`/tools/create` 路由顺序**：必须在 `/tools/:id` 之前匹配（`App.tsx` 现有顺序已满足）；改造不得破坏 → Task 2 验证。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/tool/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py` |
| 前端代码 | `app/src/pages/tool/{List,Create,Detail}.tsx`、`app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx` |
| 本版本范围 | 工具接口权限声明、工具路由守卫、页面按钮权限与错误提示 |
| 不在范围 | 工具编辑页面新增、工具执行沙箱/Http API 调用能力改造、数据级权限 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `tool/api.py` | 8 条路由：注册工具、列表、详情、更新、删除、启用、禁用、测试 | 逐条注入 `require_permission("tool:*")` |
| `tool/service.py` | 工具 CRUD、状态切换、测试执行（返回 `{success, output, error, latency_ms}`） | 不变 |
| `tool/repository.py` | 分页与详情查询（名称唯一校验） | 不变 |
| `tool/model.py` | `Tool` 表（`config`、`function_definition` 为 JSON；统计字段） | 不变 |
| `tool/schema.py` | `ToolCreate`、`ToolUpdate`、`ToolRead`、`ToolTestRequest`、`ToolTestResponse` | 不变 |
| `pages/tool/List.tsx` | 工具列表、创建入口、行内启停/编辑/删除 | 按钮权限显隐 + 错误提示 |
| `pages/tool/Create.tsx` | 创建工具表单 | 保存由路由 `tool:create` 保证 |
| `pages/tool/Detail.tsx` | 工具详情、编辑入口、启停、测试 | 按钮权限显隐 + 错误提示 |

### 2.2 工具接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `POST /api/v1/tools` | `tool:create` | 注册工具（名称唯一） |
| `GET /api/v1/tools` | `tool:list` | 分页列表 |
| `GET /api/v1/tools/{tool_id}` | `tool:list` | 详情 |
| `PUT /api/v1/tools/{tool_id}` | `tool:update` | 更新工具 |
| `DELETE /api/v1/tools/{tool_id}` | `tool:delete` | 删除工具 |
| `POST /api/v1/tools/{tool_id}/enable` | `tool:status` | 启用工具 |
| `POST /api/v1/tools/{tool_id}/disable` | `tool:status` | 禁用工具 |
| `POST /api/v1/tools/{tool_id}/test` | `tool:test` | 测试工具 |

### 2.3 前端路由与权限

| 路由 | 页面 | 所需权限 |
|------|------|----------|
| `/tools` | 工具列表 | `tool:list` |
| `/tools/create` | 创建工具 | `tool:create` |
| `/tools/:id` | 工具详情 | `tool:list` |
| `/tools/:id/edit` | 未注册路由（V1 遗留） | 不新增页面；仅按钮按 `tool:update` 控制 |

### 2.4 启停/测试流程

```mermaid
sequenceDiagram
    participant U as 用户（工具列表/详情）
    participant FE as 前端 apiClient
    participant API as tool/api.py
    participant DEP as require_permission
    participant SVC as ToolService
    participant DB as SQLite
    U->>FE: 点击启用/禁用或测试
    FE->>API: POST /tools/{id}/enable|disable|test
    API->>DEP: 认证 + 校验 tool:status / tool:test
    alt 无权限
        DEP-->>FE: code=403 "无权限执行该操作"
        FE->>FE: 展示错误提示，保持登录
    else 有权
        DEP->>SVC: 切换状态或执行测试
        SVC->>DB: 更新 tools 记录（或执行测试）
        SVC-->>FE: ToolRead / ToolTestResponse
        FE->>FE: 刷新列表/详情，展示结果
    end
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class Tool {
        +int id
        +str name
        +str description
        +str type
        +str status
        +json config
        +json function_definition
        +int call_count_7d
        +decimal success_rate
        +int avg_latency
        +str created_by
    }
```

> 工具为独立资源，当前数据模型无外键关联其他业务表；Agent 通过 `config` 引用工具的场景不建立数据库外键，不参与 V2 授权判定。

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    TOOLS {
        bigint id PK "自增"
        varchar name UK "200, 工具名称唯一"
        text description "可空"
        varchar type "50, builtin/http_api/custom_function"
        varchar status "50, enabled/disabled/error 默认 disabled"
        json config "可空, 工具配置"
        json function_definition "可空, OpenAI Function Calling 定义"
        integer call_count_7d "默认 0"
        decimal success_rate "5,2 默认 0"
        integer avg_latency "默认 0, ms"
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
```

- 本模块主表 `tools`；`name` 唯一约束防重名。
- 完整字段字典见 `database-plan.md` 4.13。

## 四、UI 设计（页面设计）

### 4.1 页面清单

| 路由 | 页面 | 原型 |
|------|------|------|
| `/tools` | 工具列表 | `docs/ui/v6_tools.html`（列表区块） |
| `/tools/create` | 创建工具 | `docs/ui/v6_tools.html`（创建表单） |
| `/tools/:id` | 工具详情 | `docs/ui/v6_tools.html`（详情区块） |

### 4.2 页面结构与组件

**工具列表 `/tools`**

- 顶部工具栏：标题「工具管理」；主按钮「创建工具」；搜索框。
- 表格列（现状）：`工具名称`、`类型`（内置/HTTP API/自定义函数徽标）、`调用次数(7天)`、`成功率`、`平均延迟`、`状态`（启用/禁用/错误徽标）、`操作`。
- 行内图标按钮：启用/禁用开关图标、编辑图标（跳转 `/tools/:id/edit`，V1 未注册）、删除图标（二次确认）。

**创建工具页 `/tools/create`**

- 表单字段：名称、描述、类型、配置（按类型变化的键值/JSON 配置）、Function Calling 定义（名称、描述、参数）；按钮「取消」「创建工具」（由路由权限 `tool:create` 保证）。

**工具详情 `/tools/:id`**

- 基本信息与调用统计；按钮「编辑」（跳转 `/tools/:id/edit`）、「启用 / 停用」（如有入口）、「测试」（弹出测试参数输入/结果展示：成功/失败、输出、错误、耗时）。

### 4.3 权限显隐规则

| 页面 / 操作 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 侧边栏「工具管理」 | `tool:list` | 不渲染菜单项 |
| 路由 `/tools`、`/tools/:id` | `tool:list` | 403 页面，不发起业务数据请求 |
| 路由 `/tools/create` | `tool:create` | 403 页面 |
| 列表「创建工具」 | `tool:create` | 不渲染 |
| 列表行内启用/禁用 | `tool:status` | 不渲染 |
| 列表行内编辑 | `tool:update` | 不渲染 |
| 列表行内删除 | `tool:delete` | 不渲染 |
| 详情「编辑」 | `tool:update` | 不渲染 |
| 详情「启用 / 停用」（如有） | `tool:status` | 不渲染 |
| 详情「测试」 | `tool:test` | 不渲染 |
| 创建页「创建工具」 | 路由权限 `tool:create` 保证 | 由路由保证 |

### 4.4 静态原型要求（`docs/ui/v6_tools.html`）

- 补充权限态演示：管理员全部可见；运营人员（只读）仅列表与详情/查看统计，无「创建工具」、启停、编辑、删除、测试；无 `tool:list` 时侧边栏「工具管理」隐藏，地址栏直接访问 `/tools` 显示 403 页面。
- 交互演示：启停切换、删除确认、测试参数与结果（成功/失败）、创建表单校验、错误提示。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：8 条受保护接口 = tool 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: 工具 8 条路由声明权限码

**Files:**
- Modify: `src/modules/tool/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 8 条路由注入 `Depends(require_permission("tool:*"))`；enable/disable 均使用 `tool:status`。
- [ ] **Step 2:** 路由覆盖测试确认 tool 资源 8 条映射完整；集成测试确认无 token 401、`operator` 写操作与测试返回 403、管理员放行、无权限用户删除不存在工具返回 403。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: 工具路由守卫与页面按钮权限

**Files:**
- Modify: `app/src/App.tsx`、`app/src/pages/tool/List.tsx`、`app/src/pages/tool/Detail.tsx`（`Create.tsx` 保存由路由保证）

- [ ] **Step 1:** 在 `App.tsx` 按 2.3 为 `/tools`、`/tools/create`、`/tools/:id` 包裹对应 `RequirePermission`；保持 `tools/create` 在 `tools/:id` 之前的声明顺序。
- [ ] **Step 2:** `tool/List.tsx` 按 4.3 包裹「创建工具」、行内启停、行内编辑、行内删除按钮。
- [ ] **Step 3:** `tool/Detail.tsx` 包裹「编辑」（`tool:update`）、「启用/停用」（`tool:status`，如有入口）、「测试」（`tool:test`）。
- [ ] **Step 4:** 创建、启停、删除、测试失败时展示可见错误提示（403 优先后端 `message`），不得仅 `console.error`。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部工具接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/tools` | 200 正常返回 |
| AC-B4 | `operator` 调用工具写接口（创建/更新/删除/启停/测试） | `code=403`，`message="无权限执行该操作"` |
| AC-C1 | `operator` 登录查看工具列表 | 可见列表，无「创建工具」、启停、编辑、删除、测试按钮 |
| AC-C2 | 自定义角色无 `tool:list` 的用户登录 | 侧边栏不显示「工具管理」；地址栏直接访问 `/tools` 显示 403 页面，且不发业务数据请求、不渲染列表 |
| AC-C6 | 权限收回后点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-C10 | 管理员登录 | 工具页面、菜单、按钮与 V1 行为一致，原有业务流程回归通过 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | `/tools/:id/edit` 路由在 V1 未注册，点击「编辑」落入「页面开发中」占位 | PRD 与用户评审已确认：本版本只按 `tool:update` 控制按钮显隐，不新增编辑页面 |
| R2 | 工具测试执行可能调用外部 HTTP API | 保持 V1 实现与超时处理；本版本不调整测试逻辑 |
| R3 | 列表「启用/禁用」若为本地状态切换而非调用接口，仍需按 `tool:status` 控制入口 | 以 PRD FR-4.4 为准：入口按 `tool:status` 隐藏；后端 `enable`/`disable` 独立校验 |
| R4 | 详情页「启用/停用」入口若当前页面不存在 | 若存在则按 `tool:status` 包裹；若不存在则保持现状（PRD 表述为「如有入口」） |
| R5 | 工具名称唯一约束冲突时创建失败 | 展示后端 `message`；保持 V1 业务校验 |
