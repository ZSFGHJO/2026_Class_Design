# 模型管理模块设计计划书（model）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成模型管理模块在 V2 RBAC 下的设计：5 个模型接口声明 `model:*` 权限码、模型列表/创建/编辑/测试各路由声明权限、模型管理页操作按钮与供应商入口按权限显隐，并记录模型测试页的 V1 遗留风险。

**Architecture:** 后端 `src/modules/model` 保持 `api → service → repository → model` 分层；`api.py` 为 5 条路由注入 `require_permission("model:*")`；`LLMModel.provider` 以 `selectin` 关联供应商。前端路由 `/models` 按 `model:list`、`/models/create` 按 `model:create`、`/models/:id/edit` 按 `model:update`、`/models/:id/test` 按 `model:list`、`/models/providers` 按 `provider:list` 守卫；页面内按钮通过 `useAuth().hasPermission` 控制，创建/编辑页加载供应商下拉依赖 `provider:list`。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-3.2、FR-4.2~FR-4.4、§6.2、AC-B2~B4、AC-B8、AC-C1、AC-C6、AC-C10、R9）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（I7）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、6、7）。

## 全局约束

- 模型接口权限码：`model:list`、`model:create`、`model:update`、`model:delete`。
- 路由权限：`/models` → `model:list`；`/models/create` → `model:create`；`/models/:id/edit` → `model:update`；`/models/:id/test` → `model:list`；`/models/providers` → `provider:list`。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 无权限优先于资源不存在（如无 `model:delete` 用户删除不存在模型返回 403）→ AC-B8。
- 模型测试页（`app/src/pages/model/Test.tsx`）本版本不修改其请求逻辑（直接请求不存在的 `/api/v1/chat/stream`，读取 localStorage 键 `token` 而非 `access_token`），仅按路由权限 `model:list` 控制访问 → PRD R9。
- 前端无权限按钮不渲染；写操作失败展示可见错误提示。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **无权限优先于资源不存在**：`DELETE /api/v1/models/{id}` 对无 `model:delete` 用户返回 403（即使资源不存在）→ Task 1、AC-B8。
2. **创建/编辑页依赖 `provider:list`**：仅有 `model:create`/`model:update` 而无 `provider:list` 时，供应商下拉加载失败（403），页面应展示错误提示而非静默空白 → Task 3、PRD R5。
3. **模型测试页遗留**：`/models/:id/test` 请求后端不存在的 `/api/v1/chat/stream`，非 Mock 模式下请求失败；本版本不改请求逻辑，只要求登录 + `model:list` → Task 3 风险确认。
4. **删除模型对 Agent 的影响**：`agents.model_id` 外键 `ON DELETE SET NULL`；`delete_model` 调用 `delete_by_id` 批量删除且 SQLite 未启用外键约束，不会自动置空，删除模型后引用它的 Agent 会保留失效 `model_id` → 风险 R3。
5. **供应商管理入口权限独立**：种子与 `operator` 角色默认含 `model:list` 与 `provider:list`；自定义角色只给 `model:list` 时不显示「供应商管理」按钮 → Task 2。
6. **模型创建/编辑页保存按钮**：由路由权限 `model:create`/`model:update` 保证，不额外包裹 → UI 设计。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/model/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py` |
| 前端代码 | `app/src/pages/model/{List,Create,Test}.tsx`、`app/src/App.tsx`（路由守卫）、`app/src/layouts/DashboardLayout.tsx`（菜单） |
| 本版本范围 | 模型接口权限声明、模型相关路由守卫、页面按钮与入口权限、写操作错误提示 |
| 不在范围 | 模型对话/推理接口（`POST /api/v1/chat/stream` 不存在）、模型测试页请求逻辑改造、供应商管理页面功能（见 `provider-plan.md`） |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `model/api.py` | 5 条路由：添加模型、列表（分页）、详情、更新、删除 | 逐条注入 `require_permission("model:*")` |
| `model/service.py` | 模型创建/更新/删除；`model_id` 唯一校验；供应商存在性校验 | 不变 |
| `model/repository.py` | 分页与详情查询 | 不变 |
| `model/model.py` | `LLMModel` 表；`provider` 关系 `lazy="selectin"` | 不变 |
| `model/schema.py` | `ModelCreate`、`ModelUpdate`、`ModelRead`（`capabilities` 在 ORM 为逗号字符串，Schema 为 `list[str]`） | 不变 |
| `pages/model/List.tsx` | 模型列表、搜索、操作按钮 | 按钮权限显隐 + 错误提示 |
| `pages/model/Create.tsx` | 添加/编辑模型表单、供应商下拉 | 无供应商时「请先添加供应商」链接按 `provider:list` 显隐 |
| `pages/model/Test.tsx` | 模型测试演示页（请求 `/api/v1/chat/stream`，非统一客户端） | 不改功能，仅受路由 `model:list` 保护 |

### 2.2 模型接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `POST /api/v1/models` | `model:create` | 添加模型 |
| `GET /api/v1/models` | `model:list` | 分页列表（搜索名称） |
| `GET /api/v1/models/{model_id}` | `model:list` | 详情 |
| `PUT /api/v1/models/{model_id}` | `model:update` | 更新模型 |
| `DELETE /api/v1/models/{model_id}` | `model:delete` | 删除模型 |

### 2.3 前端路由与权限

| 路由 | 页面 | 所需权限 | 说明 |
|------|------|----------|------|
| `/models` | 模型列表 | `model:list` | 侧边栏「模型管理」菜单同权限 |
| `/models/create` | 添加模型 | `model:create` | 保存按钮由路由权限保证；加载供应商下拉需 `provider:list` |
| `/models/:id/edit` | 编辑模型 | `model:update` | 同上 |
| `/models/:id/test` | 模型测试 | `model:list` | V1 演示页，请求逻辑不改 |
| `/models/providers` | 供应商管理 | `provider:list` | 入口按钮在模型列表页（见 `provider-plan.md`） |

### 2.4 请求链路

```mermaid
sequenceDiagram
    participant U as 用户（模型列表）
    participant FE as 前端 apiClient
    participant API as model/api.py
    participant DEP as require_permission
    participant SVC as ModelService
    participant DB as SQLite
    U->>FE: 点击「删除」并确认
    FE->>API: DELETE /api/v1/models/{id}
    API->>DEP: 认证 + 校验 model:delete
    alt 无权限
        DEP-->>FE: code=403 "无权限执行该操作"
        FE->>FE: 保持登录，展示错误提示
    else 有权
        DEP->>SVC: 执行删除
        SVC->>DB: 删除 models 记录
        SVC-->>FE: code=200
        FE->>FE: 刷新列表
    end
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class LLMModel {
        +int id
        +str name
        +str model_id
        +int provider_id
        +str capabilities
        +int context_length
        +str status
        +decimal input_price
        +decimal output_price
        +str currency
        +bool is_default
        +str description
        +ModelProvider provider
    }
    class ModelProvider {
        +int id
        +str name
        +str type
        +str status
        +str endpoint
    }
    class Agent {
        +int id
        +str name
        +int model_id
    }
    ModelProvider "1" --> "0..*" LLMModel : 提供
    LLMModel "0..1" --> "0..*" Agent : 被引用（model_id）
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    MODEL_PROVIDERS ||--o{ MODELS : "provider_id"
    MODELS |o--o{ AGENTS : "model_id SET NULL"

    MODELS {
        bigint id PK "自增"
        varchar name "100, 显示名称"
        varchar model_id UK "100, 如 gpt-4"
        bigint provider_id FK "model_providers.id CASCADE"
        varchar capabilities "500, 逗号分隔, 可空"
        integer context_length "默认 4096"
        varchar status "50, available/unavailable/rate_limited"
        decimal input_price "10,6 默认 0"
        decimal output_price "10,6 默认 0"
        varchar currency "10, 默认 USD"
        boolean is_default "默认 false"
        text description "可空"
        datetime created_at
        datetime updated_at
    }
    MODEL_PROVIDERS {
        bigint id PK
        varchar name "100"
        varchar type "50"
        varchar status "50"
        varchar endpoint "500"
    }
    AGENTS {
        bigint id PK
        varchar name "200"
        bigint model_id FK "可空, models.id SET NULL"
    }
```

- 本模块主表 `models`；外键 `provider_id` → `model_providers.id`；被 `agents.model_id` 引用（`SET NULL`）。
- 完整字段字典见 `database-plan.md` 4.6、4.7、4.14。

## 四、UI 设计（页面设计）

### 4.1 页面清单

| 路由 | 页面 | 原型 |
|------|------|------|
| `/models` | 模型列表 | `docs/ui/v3_models.html`（模型列表区块） |
| `/models/create`、`/models/:id/edit` | 添加/编辑模型 | `docs/ui/v3_models.html`（模型表单区块） |
| `/models/:id/test` | 模型测试 | `docs/ui/v3_models.html`（测试区块） |
| `/models/providers` | 供应商管理 | 见 `provider-plan.md` |

### 4.2 页面结构与组件

**模型列表 `/models`**

- 顶部工具栏：标题「模型管理」；右侧按钮「供应商管理」（outline）与「添加模型」（主按钮）；搜索框（placeholder「搜索模型名称...」）。
- 表格列：`模型名称`、`Model ID`、`供应商`、`能力`（标签）、`上下文长度`、`价格(输入/输出)`、`状态`（可用/不可用/限流中徽标）、`操作`。
- 行内操作：「测试」「编辑」「删除」；删除弹二次确认对话框。
- 状态：加载中/空数据/错误提示。

**添加/编辑模型页 `/models/create`、`/models/:id/edit`**

- 表单字段：模型显示名称、模型标识（`model_id`，编辑态不可改）、所属供应商（下拉，数据来自 `GET /providers`）、能力标签（多选：`function_call`、`vision`、`streaming`）、上下文长度、输入/输出价格、货币、是否默认模型、描述。
- 无供应商时显示提示「暂无供应商，请先添加供应商」链接（跳转 `/models/providers`），链接按 `provider:list` 显隐。
- 保存按钮（新建/编辑）由路由权限保证；提交失败展示后端 `message`。

**模型测试页 `/models/:id/test`**

- V1 演示占位页，本版本不修改功能；直接请求后端不存在的 `POST /api/v1/chat/stream`，且读取 localStorage 键 `token` 而非 `access_token`，非 Mock 下请求失败 → 风险 R9。
- 路由受 `model:list` 保护；页面无需额外按钮权限。

### 4.3 权限显隐规则

| 页面 / 操作 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 侧边栏「模型管理」 | `model:list` | 不渲染菜单项 |
| 路由 `/models`、`/models/:id/test` | `model:list` | 直接访问渲染 403 页面 |
| 路由 `/models/create` | `model:create` | 403 页面 |
| 路由 `/models/:id/edit` | `model:update` | 403 页面 |
| 「添加模型」按钮 | `model:create` | 不渲染 |
| 「供应商管理」按钮 | `provider:list` | 不渲染 |
| 行内「测试」 | `model:list` | 页面已有（列表权限即可见） |
| 行内「编辑」 | `model:update` | 不渲染 |
| 行内「删除」 | `model:delete` | 不渲染 |
| 创建/编辑页「暂无供应商，请先添加供应商」链接 | `provider:list` | 不渲染链接 |

### 4.4 静态原型要求（`docs/ui/v3_models.html`）

- 补充权限态演示：管理员全部可见；运营人员仅见列表、「测试」按钮，无「添加模型」「编辑」「删除」；无 `model:list` 时菜单隐藏并演示 `/403`。
- 模型列表展示「供应商管理」按钮在 `provider:list` 缺失时的隐藏态。
- 创建/编辑页展示供应商下拉、无供应商空态与「请先添加供应商」链接。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：5 条受保护接口 = model 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: 模型 5 条路由声明权限码

**Files:**
- Modify: `src/modules/model/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 5 条路由注入 `Depends(require_permission("model:*"))`。
- [ ] **Step 2:** 路由覆盖测试确认 model 资源 5 条映射完整；集成测试确认无 token 401、`operator` 写操作 403、无权限用户删除不存在模型返回 403（AC-B8）、管理员放行。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: 模型路由守卫与页面按钮权限

**Files:**
- Modify: `app/src/App.tsx`（路由包裹）、`app/src/pages/model/List.tsx`、`app/src/pages/model/Create.tsx`

- [ ] **Step 1:** 在 `App.tsx` 按 2.3 为 `/models`、`/models/create`、`/models/:id/edit`、`/models/:id/test`、`/models/providers` 包裹对应 `RequirePermission`；路由顺序保持不变（`models/providers` 现有注册顺序合法）。
- [ ] **Step 2:** `model/List.tsx` 按 4.3 包裹「供应商管理」「添加模型」「编辑」「删除」按钮；「测试」保持页面已有。
- [ ] **Step 3:** `model/Create.tsx` 中无供应商时的「请先添加供应商」链接按 `provider:list` 显隐；供应商列表加载失败展示错误提示。
- [ ] **Step 4:** 删除/保存失败时展示可见错误提示（不得仅 `console.error`）。状态：**未完成**。

### Task 3: 模型测试页风险确认与验收

**Files:**
- 无功能修改（`app/src/pages/model/Test.tsx` 保持 V1）

- [ ] **Step 1:** 确认 `/models/:id/test` 仅受路由 `model:list` 保护；确认非 Mock 模式下请求 `/api/v1/chat/stream` 失败属预期遗留（R9）。
- [ ] **Step 2:** 手工验证 AC-C1、AC-C2（无 `tool:list` 类似）、AC-C3、AC-C6、AC-C10 中与模型相关场景。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部模型接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/models` | 200 正常返回 |
| AC-B4 | `operator` 调用 `POST /api/v1/models` | `code=403`，`message="无权限执行该操作"` |
| AC-B8 | 无权限用户调用 `DELETE /api/v1/models/{id}` | 优先返回 403；有权限但资源不存在时沿用原业务错误 |
| AC-C1 | `operator` 登录查看模型列表 | 无「添加模型」「编辑」「删除」按钮 |
| AC-C6 | 权限收回后点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-C10 | 管理员登录 | 模型页面、菜单、按钮与 V1 行为一致，原有业务流程回归通过 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 模型测试页直接请求不存在的 `/api/v1/chat/stream`、未走统一 `apiClient`、token 键名不一致（读 `token` 而非 `access_token`） | PRD R9 已记录；本版本不修改功能，仅按 `model:list` 路由权限控制访问；后续实现模型对话接口时统一整改 |
| R2 | 创建/编辑模型页加载供应商下拉依赖 `provider:list` | PRD R5 记录的权限组合约束；管理员配置角色时同时授予；页面展示后端错误 |
| R3 | `delete_model` 调用 `delete_by_id` 批量删除；`agents.model_id` 的 `ON DELETE SET NULL` 在 SQLite 未开启外键约束时不生效，引用该模型的 Agent 会保留失效 `model_id` | 实现验证时检查；如需严格一致可在 `ModelService.delete_model` 显式将相关 Agent 的 `model_id` 置空（建议项） |
| R4 | `capabilities` 在 ORM 为逗号分隔字符串、Schema 为 `list[str]` | 保持 V1 转换逻辑；不涉及权限判定 |
| R5 | 模型列表 `provider_name` 来自 `selectin` 预加载关系 | 权限不依赖该字段；保持现有查询 |
| R6 | 模型测试页 Mock 模式下可用、真实模式下失败 | 属演示页定位；PRD 接受，不作为 V2 验收阻断项 |
