# 模型供应商模块设计计划书（provider）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成模型供应商模块在 V2 RBAC 下的设计：6 个供应商接口声明 `provider:*` 权限码、供应商管理页「新增 / 编辑 / 删除 / 测试连接」按钮按权限显隐、模型列表页「供应商管理」入口按 `provider:list` 显隐。

**Architecture:** 后端 `src/modules/provider` 保持 `api → service → repository → model` 分层；`api.py` 为 6 条路由注入 `require_permission("provider:*")`；`ProviderService` 负责 CRUD 与连接测试。前端供应商管理页 `/models/providers` 路由受 `provider:list` 保护，入口按钮位于模型列表页并按同一权限显隐；页面操作按钮通过 `useAuth().hasPermission` 控制。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-3.2、FR-4.3、FR-4.4、§6.1、AC-B2、AC-B4、AC-C1、AC-C6）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、7）。

## 全局约束

- 供应商接口权限码：`provider:list`、`provider:create`、`provider:update`、`provider:delete`、`provider:test`。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- `/models/providers` 路由权限为 `provider:list`；模型列表 `/models` 路由权限为 `model:list`，两者互相独立。
- 供应商接口返回 `ProviderRead` 不含明文 `api_key`（现有 Schema 未暴露密钥）；API Key 的加密存储不在本版本范围。
- 前端无权限按钮不渲染；写操作失败展示可见错误提示。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **仅有 `provider:list` 的用户**：可直接访问 `/models/providers` 查看供应商，但侧边栏「模型管理」菜单不可见（需要 `model:list`）→ PRD FR-4.2 已记录的已知限制，需在风险中说明。
2. **普通登录用户无 `provider:list` 直接访问 `/models/providers`**：进入 403 页面，不发起业务数据请求 → Task 3。
3. **测试连接接口权限**：`POST /providers/{id}/test` 需要 `provider:test`；`operator` 调用返回 403 → Task 1、AC-B4 同类。
4. **删除供应商的级联影响**：`models.provider_id` 为 `ON DELETE CASCADE`，但 SQLite 默认外键未开启，需验证实际删除行为与残留风险 → 第八章风险 R2。
5. **API Key 安全**：后端 `api_key` 明文存储（V1 遗留），本版本不修改但不在响应中返回 → 风险 R1。
6. **测试连接失败反馈**：连接测试返回业务错误或成功状态时，页面必须展示可见结果，不得仅 `console.error` → Task 3。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/provider/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py` |
| 前端代码 | `app/src/pages/model/Providers.tsx`、`app/src/pages/model/List.tsx`（入口按钮）、`app/src/App.tsx`（路由）、`app/src/layouts/DashboardLayout.tsx`（菜单） |
| 本版本范围 | 供应商接口权限声明、供应商管理页与模型列表入口按钮权限、错误提示补齐 |
| 不在范围 | API Key 加密/脱敏改造、真实供应商连通性测试实现调整、供应商类型扩展、数据级权限 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `provider/api.py` | 6 条路由：创建、列表（分页）、详情、更新、删除、测试连接 | 逐条注入 `require_permission("provider:*")` |
| `provider/service.py` | 供应商 CRUD、状态维护、连接测试（根据类型/配置返回测试结果） | 不变 |
| `provider/repository.py` | 分页与详情查询 | 不变 |
| `provider/model.py` | `ModelProvider` 表 | 不变 |
| `provider/schema.py` | `ProviderCreate`、`ProviderUpdate`、`ProviderRead`（不含 `api_key`） | 不变 |
| `pages/model/Providers.tsx` | 供应商列表、内联新增/编辑表单卡片、删除确认、测试连接 | 按钮权限显隐 + 错误提示 |
| `pages/model/List.tsx` | 模型列表顶部「供应商管理」入口按钮 | 按 `provider:list` 显隐 |

### 2.2 供应商接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `GET /api/v1/providers` | `provider:list` | 分页列表 |
| `GET /api/v1/providers/{provider_id}` | `provider:list` | 详情 |
| `POST /api/v1/providers` | `provider:create` | 创建供应商 |
| `PUT /api/v1/providers/{provider_id}` | `provider:update` | 更新供应商 |
| `DELETE /api/v1/providers/{provider_id}` | `provider:delete` | 删除供应商 |
| `POST /api/v1/providers/{provider_id}/test` | `provider:test` | 测试连接 |

### 2.3 供应商—模型关系

```mermaid
flowchart LR
    P["ModelProvider 供应商"] -->|"1:N（models.provider_id）"| M["LLMModel 模型"]
    P -->|"GET /providers"| UI["供应商管理页 /models/providers"]
    M -->|"模型列表 /models 顶部入口按钮"| UI
```

- 供应商被删除时，ORM 外键声明 `models.provider_id ON DELETE CASCADE`；但默认 SQLite 未开启外键约束，实际级联行为需在实现验证阶段确认（见风险 R2）。

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class ModelProvider {
        +int id
        +str name
        +str type
        +str status
        +str endpoint
        +str api_key
        +str description
    }
    class LLMModel {
        +int id
        +str name
        +str model_id
        +int provider_id
        +str status
    }
    ModelProvider "1" --> "0..*" LLMModel : 提供
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    MODEL_PROVIDERS ||--o{ MODELS : "provider_id"

    MODEL_PROVIDERS {
        bigint id PK "自增"
        varchar name "100, 供应商名称"
        varchar type "50, openai/anthropic/aliyun/azure/local/custom"
        varchar status "50, connected/disconnected/error, 默认 disconnected"
        varchar endpoint "500, API 端点"
        text api_key "可空, API 密钥"
        varchar description "500, 可空"
        datetime created_at
        datetime updated_at
    }
    MODELS {
        bigint id PK "自增"
        varchar name "100"
        varchar model_id UK "100"
        bigint provider_id FK "model_providers.id CASCADE"
        varchar status "50"
    }
```

- 本模块主表 `model_providers`；关系表侧仅 `models.provider_id` 外键。
- 完整字段字典见 `database-plan.md` 4.6、4.7。

## 四、UI 设计（页面设计）

### 4.1 页面清单与路由

| 路由 | 页面 | 路由权限 | 入口 | 原型 |
|------|------|----------|------|------|
| `/models/providers` | 供应商管理 | `provider:list` | 模型列表页「供应商管理」按钮（需 `provider:list`） | `docs/ui/v3_models.html`（供应商管理区块） |

### 4.2 页面结构与组件

- **布局**：侧边栏（「模型管理」高亮或按路由路径归属）+ 顶栏面包屑「模型管理 / 供应商管理」+ 内容区卡片。
- **顶部工具栏**：标题「供应商管理」+ 副标题「配置和管理模型供应商」；右侧主按钮「添加供应商」。当前页面无返回模型列表入口（通过侧边栏或浏览器返回）。
- **供应商表格**：列 `供应商名称`、`类型`（标签）、`API端点`（截断显示）、`模型数量`、`状态`（connected/disconnected/error 徽标）、`操作`。
- **行内操作**：图标/文字按钮「测试连接」「编辑」「删除」；删除弹二次确认对话框。
- **内联表单卡片（标题「添加供应商」/「编辑供应商」，出现于列表下方）**：字段 `供应商名称`（placeholder「如：OpenAI」）、`类型`（下拉：openai/anthropic/aliyun/azure/local/custom）、`API端点`（placeholder「https://api.openai.com/v1」）、`API Key`（密码输入，placeholder「sk-...」，右侧眼睛图标切换明文/密文）、`描述`（可选）；按钮「取消」「保存」；提交 loading；失败展示后端 `message`。当前实现无「留空不修改」提示。
- **测试连接反馈**：点击「测试连接」期间按钮 loading；成功/失败结果以 toast 或行内状态提示展示，失败展示后端 `message`。
- **状态**：加载中/空数据/错误提示；写操作失败展示可见错误（`ApiErrorToast` + 页面提示）。

### 4.3 权限显隐规则

| 操作 / 入口 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 路由 `/models/providers` | `provider:list` | 直接访问渲染 403 页面 |
| 模型列表「供应商管理」按钮 | `provider:list` | 不渲染（仅有 `model:list` 时看不到入口） |
| 「添加供应商」按钮 | `provider:create` | 不渲染 |
| 行内「编辑」 | `provider:update` | 不渲染 |
| 行内「删除」 | `provider:delete` | 不渲染 |
| 行内「测试连接」 | `provider:test` | 不渲染 |
| 侧边栏「模型管理」菜单 | `model:list` | 不渲染（即使有 `provider:list` 也不显示，PRD 已知限制） |

### 4.4 静态原型要求（`docs/ui/v3_models.html` 供应商区块）

- 补充权限态演示：管理员全部可见；运营人员（只读 `provider:list`）仅可查看表格与分页，无「添加供应商」「编辑」「删除」「测试连接」；无 `provider:list` 时直接访问 `/403`。
- 供应商内联表单卡片展示 API Key 密码输入与眼睛图标切换（现状）；「留空不修改」提示可作为后续交互优化建议，本版本不改交互。
- 测试连接：展示 loading、成功绿色提示、失败红色提示三种状态。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：6 条受保护接口 = provider 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: 供应商 6 条路由声明权限码

**Files:**
- Modify: `src/modules/provider/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 6 条路由注入 `Depends(require_permission("provider:*"))`。
- [ ] **Step 2:** 路由覆盖测试确认 provider 资源 6 条映射完整；集成测试确认无 token 401、`operator` 调用 `POST /providers` 与 `POST /providers/{id}/test` 返回 403、管理员放行。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: 供应商管理页与模型列表入口按钮权限

**Files:**
- Modify: `app/src/pages/model/Providers.tsx`、`app/src/pages/model/List.tsx`

**Interfaces:**
- Consumes: `useAuth().hasPermission(code?: string): boolean`；全局错误提示事件。

- [ ] **Step 1:** `model/List.tsx` 的「供应商管理」按钮按 `provider:list` 包裹。
- [ ] **Step 2:** `model/Providers.tsx` 按 4.3 表格包裹「添加供应商」「编辑」「删除」「测试连接」按钮。
- [ ] **Step 3:** 新增/编辑/删除/测试连接失败时展示可见错误提示；403 优先展示后端 `message`。
- [ ] **Step 4:** 手工验证：管理员全部可见；`operator` 仅列表；仅有 `model:list` 无「供应商管理」入口；仅有 `provider:list` 直接访问 `/models/providers` 可见页面但侧边栏无「模型管理」；无 `provider:list` 直接访问进入 403 页面。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部供应商接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/providers` | 200 正常返回 |
| AC-B4 | `operator` 调用 `POST /api/v1/providers` 等写接口 | `code=403`，`message="无权限执行该操作"` |
| AC-C1 | `operator` 登录查看供应商管理页 | 可查看列表，无新增/编辑/删除/测试连接按钮 |
| AC-C6 | 权限收回后页面仍停留旧界面，点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | `model_providers.api_key` 明文存储（ORM 注释称加密存储，实际未加密） | V1 遗留，本版本不修改；响应 Schema 不返回该字段；后续版本引入加密/脱敏 |
| R2 | `delete_provider` 调用 `delete_by_id` 批量删除；`ModelProvider` 无子对象关系，SQLite 默认未开启外键约束，`models.provider_id` 的 `ON DELETE CASCADE` 不生效，删除供应商后其下模型不会被自动删除 | 实现验证时检查删除后关联模型状态；如需严格一致，可在 `ProviderService.delete_provider` 显式处理子模型（与 `database-plan.md` 风险 D1 同源） |
| R3 | 仅有 `provider:list` 而无 `model:list` 的用户看不到侧边栏「模型管理」入口 | PRD FR-4.2 已记录；可通过角色同时授予两者解决 |
| R4 | 测试连接可能发起外部网络请求（真实供应商） | 保持 V1 实现；测试环境注意超时与错误处理；本版本不调整测试逻辑 |
| R5 | 供应商列表「模型数量」由 `ProviderRead.model_count` 提供（Service 层填充） | 保持 V1 实现；不涉及权限判定 |
