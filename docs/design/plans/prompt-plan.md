# Prompt 管理模块设计计划书（prompt）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成 Prompt 管理模块在 V2 RBAC 下的设计：8 个接口声明 `prompt:*` 权限码、Prompt 列表/创建/编辑/版本路由声明权限、列表与创建/编辑/版本页的发布、回滚、编辑、删除按钮按权限显隐。

**Architecture:** 后端 `src/modules/prompt` 保持 `api → service → repository → model` 分层；`api.py` 为 8 条路由注入 `require_permission("prompt:*")`；`Prompt` 与 `PromptVersion` 一对多，发布写入版本快照，回滚切换当前版本与 `is_current`。前端路由 `/prompts` 按 `prompt:list`、`/prompts/create` 按 `prompt:create`、`/prompts/:id/edit` 按 `prompt:update`、`/prompts/:id/versions` 按 `prompt:list` 守卫；页面按钮通过 `useAuth().hasPermission` 控制。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-3.2、FR-4.2~FR-4.4、§6.1、AC-B2~B4、AC-C1、AC-C6、AC-C10）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、6、7）。

## 全局约束

- Prompt 接口权限码：`prompt:list`、`prompt:create`、`prompt:update`、`prompt:delete`、`prompt:publish`、`prompt:rollback`。
- 路由权限：`/prompts` → `prompt:list`；`/prompts/create` → `prompt:create`；`/prompts/:id/edit`（复用 Create 页）→ `prompt:update`；`/prompts/:id/versions` → `prompt:list`。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 同一资源的只读接口共用一个 `<资源>:list` 权限码（含版本列表）。
- 前端无权限按钮不渲染；写操作（保存、发布、回滚、删除）失败展示可见错误提示。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **发布权限独立于编辑权限**：拥有 `prompt:update` 但无 `prompt:publish` 的用户可编辑草稿，不能发布；创建/编辑页「发布」按钮与列表行内发布图标均按 `prompt:publish` 隐藏 → Task 2。
2. **回滚权限独立**：`POST /prompts/{prompt_id}/rollback` 需要 `prompt:rollback`；版本页「回滚」按钮按该权限显隐 → Task 2。
3. **草稿行内发布入口**：列表页只有草稿行显示「发布」图标，且受 `prompt:publish` 控制；已发布行不显示该入口 → UI 设计。
4. **路由复用组件权限**：`/prompts/create` 与 `/prompts/:id/edit` 复用 `PromptCreate` 组件，但路由权限分别为 `prompt:create` 与 `prompt:update`，由 `RequirePermission` 按路由分别包裹，页面内不重复判断保存权限 → Task 2。
5. **版本列表只读权限**：`GET /prompts/{id}/versions` 使用 `prompt:list`，版本页入口在列表页随页面权限可见 → Task 1。
6. **无权限优先于资源不存在**：无 `prompt:delete` 用户删除不存在 Prompt 返回 403 → Task 1。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/prompt/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py` |
| 前端代码 | `app/src/pages/prompt/{List,Create,Versions}.tsx`、`app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx` |
| 本版本范围 | Prompt 接口权限声明、Prompt 路由守卫、页面按钮权限与错误提示 |
| 不在范围 | Prompt 版本对比/差异展示、提示词评测、数据级权限 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `prompt/api.py` | 8 条路由：创建、列表、详情、更新、删除、发布、版本列表、回滚 | 逐条注入 `require_permission("prompt:*")` |
| `prompt/service.py` | Prompt CRUD；发布写入 `PromptVersion` 快照并递增版本号、置 `is_current`；回滚按版本恢复内容/版本号 | 不变 |
| `prompt/repository.py` | 分页与详情查询；版本查询 | 不变 |
| `prompt/model.py` | `Prompt`（`tags`/`variables` 为 JSON）、`PromptVersion`（`prompt_id` 外键） | 不变 |
| `prompt/schema.py` | `PromptCreate`、`PromptUpdate`、`PromptRead`、`PromptVersionRead`、`PublishRequest`、`RollbackRequest` | 不变 |
| `pages/prompt/List.tsx` | Prompt 列表、搜索、行内发布/编辑/版本/删除 | 按钮权限显隐 + 错误提示 |
| `pages/prompt/Create.tsx` | 创建/编辑 Prompt 表单（路由复用），保存草稿、发布 | 「发布」按钮按 `prompt:publish` 显隐；错误提示 |
| `pages/prompt/Versions.tsx` | 版本历史列表、回滚 | 行内「回滚」按 `prompt:rollback` 显隐 |

### 2.2 Prompt 接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `POST /api/v1/prompts` | `prompt:create` | 创建 Prompt（默认草稿） |
| `GET /api/v1/prompts` | `prompt:list` | 分页列表 |
| `GET /api/v1/prompts/{prompt_id}` | `prompt:list` | 详情 |
| `PUT /api/v1/prompts/{prompt_id}` | `prompt:update` | 更新 Prompt 内容/元信息 |
| `DELETE /api/v1/prompts/{prompt_id}` | `prompt:delete` | 删除 Prompt（当前 `prompt_versions` 会残留，见 R5） |
| `POST /api/v1/prompts/{prompt_id}/publish` | `prompt:publish` | 发布新版本（请求体 `changelog`） |
| `GET /api/v1/prompts/{prompt_id}/versions` | `prompt:list` | 版本列表（只读） |
| `POST /api/v1/prompts/{prompt_id}/rollback` | `prompt:rollback` | 回滚到指定版本（请求体 `version_id`） |

### 2.3 前端路由与权限

| 路由 | 页面 | 所需权限 |
|------|------|----------|
| `/prompts` | Prompt 列表 | `prompt:list` |
| `/prompts/create` | 创建 Prompt | `prompt:create` |
| `/prompts/:id/edit` | 编辑 Prompt（复用 Create 页） | `prompt:update` |
| `/prompts/:id/versions` | Prompt 版本 | `prompt:list` |

### 2.4 发布/回滚流程

```mermaid
sequenceDiagram
    participant U as 用户（Prompt 创建/编辑页）
    participant FE as 前端 apiClient
    participant API as prompt/api.py
    participant DEP as require_permission
    participant SVC as PromptService
    participant DB as SQLite
    U->>FE: 点击「发布」
    FE->>API: POST /api/v1/prompts/{id}/publish {changelog}
    API->>DEP: 认证 + 校验 prompt:publish
    alt 无权限
        DEP-->>FE: code=403 "无权限执行该操作"
        FE->>FE: 展示错误提示，保持登录
    else 有权
        DEP->>SVC: 发布新版本
        SVC->>DB: 写入 prompt_versions，更新 prompts.version/status
        SVC-->>FE: PromptRead
        FE->>FE: 刷新页面
    end
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class Prompt {
        +int id
        +str name
        +str description
        +str category
        +json tags
        +str content
        +json variables
        +str version
        +str status
        +str created_by
        +PromptVersion[] versions
    }
    class PromptVersion {
        +int id
        +int prompt_id
        +str version
        +str content
        +str changelog
        +bool is_current
        +str published_by
        +datetime published_at
    }
    Prompt "1" --> "0..*" PromptVersion : 版本快照
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    PROMPTS ||--o{ PROMPT_VERSIONS : "prompt_id"

    PROMPTS {
        bigint id PK "自增"
        varchar name "200"
        varchar description "500, 可空"
        varchar category "50, 默认 general"
        json tags "可空, 数组"
        text content "正文"
        json variables "可空, 变量定义数组"
        varchar version "50, 默认 v0.1"
        varchar status "50, 默认 draft"
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    PROMPT_VERSIONS {
        bigint id PK "自增"
        bigint prompt_id FK "prompts.id CASCADE"
        varchar version "50"
        text content "版本内容快照"
        varchar changelog "500, 可空"
        boolean is_current "默认 false"
        varchar published_by "100, 可空"
        datetime published_at "可空"
        datetime created_at
        datetime updated_at
    }
```

- `Prompt.versions` 配置 `lazy="selectin"`、按 `id desc` 排序；`PromptVersion.prompt_id` 外键声明 `CASCADE`，但 SQLite 默认未启用外键约束且 `Prompt.versions` 未配置 ORM 级联，删除 Prompt 时版本不会自动清理（见风险 R5）。
- 完整字段字典见 `database-plan.md` 4.8、4.9。

## 四、UI 设计（页面设计）

### 4.1 页面清单

| 路由 | 页面 | 原型 |
|------|------|------|
| `/prompts` | Prompt 列表 | `docs/ui/v4_prompts.html`（列表区块） |
| `/prompts/create`、`/prompts/:id/edit` | 创建/编辑 Prompt | `docs/ui/v4_prompts.html`（表单区块） |
| `/prompts/:id/versions` | Prompt 版本 | `docs/ui/v4_prompts.html`（版本区块） |

### 4.2 页面结构与组件

**Prompt 列表 `/prompts`**

- 顶部工具栏：标题「Prompt管理」；主按钮「创建 Prompt」；统计卡片（总 Prompt 数 / 已发布 / 草稿）；搜索框（placeholder「搜索Prompt名称...」）。
- 表格列（现状）：`名称`、`分类`、`版本`、`变量数`、`标签`、`状态`（草稿/已发布徽标）、`操作`。
- 行内按钮：草稿行显示「发布」图标（`BookOpen`）、「编辑」图标（跳转 `/prompts/:id/edit`）、「版本」文字按钮（跳转 `/prompts/:id/versions`）、「删除」图标（二次确认）。
- 状态：加载中/空数据/错误提示。

**创建/编辑 Prompt 页 `/prompts/create`、`/prompts/:id/edit`**

- 表单字段：名称、描述、分类、标签、正文内容（代码/多行文本区）、变量定义（名称、描述、默认值、是否必填）。
- 顶部操作栏（现状）：返回箭头（回 `/prompts`）、编辑态「版本历史」按钮（跳转 `/prompts/:id/versions`）、「保存草稿」（由路由权限保证）、「发布」（按 `prompt:publish` 显隐，点击弹出填写变更说明 `changelog` 的确认框）；无「取消」按钮。
- 编辑态加载现有内容；提交失败展示后端 `message`。

**Prompt 版本页 `/prompts/:id/versions`**

- 版本时间线/表格：版本号、内容摘要、变更说明、发布者、发布时间、是否当前版本、操作。
- 行内「回滚」按钮按 `prompt:rollback` 显隐；回滚前二次确认；失败展示可见错误提示。

### 4.3 权限显隐规则

| 页面 / 操作 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 侧边栏「Prompt管理」 | `prompt:list` | 不渲染菜单项 |
| 路由 `/prompts`、`/prompts/:id/versions` | `prompt:list` | 403 页面 |
| 路由 `/prompts/create` | `prompt:create` | 403 页面 |
| 路由 `/prompts/:id/edit` | `prompt:update` | 403 页面 |
| 「创建 Prompt」按钮 | `prompt:create` | 不渲染 |
| 行内「发布」（草稿行） | `prompt:publish` | 不渲染 |
| 行内「编辑」 | `prompt:update` | 不渲染 |
| 行内「版本」 | `prompt:list` | 页面已有，保持可见 |
| 行内「删除」 | `prompt:delete` | 不渲染 |
| 创建/编辑页「保存草稿」 | 路由权限 `prompt:create`/`prompt:update` | 由路由保证 |
| 创建/编辑页「发布」 | `prompt:publish` | 不渲染 |
| 版本页「回滚」 | `prompt:rollback` | 不渲染 |

### 4.4 静态原型要求（`docs/ui/v4_prompts.html`）

- 补充权限态演示：管理员全部可见；运营人员仅列表、「版本」入口；无 `prompt:list` 时菜单隐藏并演示 `/403`。
- 草稿行发布图标在无 `prompt:publish` 时隐藏；创建/编辑页「发布」按钮隐藏态；版本页「回滚」隐藏态。
- 交互演示：发布弹窗填写变更说明、回滚二次确认、保存 loading、错误提示。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：8 条受保护接口 = prompt 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: Prompt 8 条路由声明权限码

**Files:**
- Modify: `src/modules/prompt/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 8 条路由注入 `Depends(require_permission("prompt:*"))`；确保 `GET /prompts/{id}/versions` 使用 `prompt:list`。
- [ ] **Step 2:** 路由覆盖测试确认 prompt 资源 8 条映射完整；集成测试确认无 token 401、`operator` 调用 `POST /prompts`/`publish`/`rollback` 返回 403、管理员放行。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: Prompt 路由守卫与页面按钮权限

**Files:**
- Modify: `app/src/App.tsx`、`app/src/pages/prompt/List.tsx`、`app/src/pages/prompt/Create.tsx`、`app/src/pages/prompt/Versions.tsx`

- [ ] **Step 1:** 在 `App.tsx` 按 2.3 包裹 `/prompts`、`/prompts/create`、`/prompts/:id/edit`、`/prompts/:id/versions` 的 `RequirePermission`。
- [ ] **Step 2:** `prompt/List.tsx` 按 4.3 包裹「创建 Prompt」、行内「发布」「编辑」「删除」按钮；「版本」保持可见。
- [ ] **Step 3:** `prompt/Create.tsx` 的「发布」按钮按 `prompt:publish` 显隐；「保存草稿」由路由权限保证。
- [ ] **Step 4:** `prompt/Versions.tsx` 行内「回滚」按 `prompt:rollback` 显隐。
- [ ] **Step 5:** 新增/编辑/发布/回滚/删除失败时展示可见错误提示（403 优先后端 `message`），不得仅 `console.error`。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部 Prompt 接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/prompts` 与版本列表 | 200 正常返回 |
| AC-B4 | `operator` 调用 `POST /api/v1/prompts` 等写接口 | `code=403`，`message="无权限执行该操作"` |
| AC-C1 | `operator` 登录查看 Prompt 列表 | 无「创建 Prompt」「发布」「编辑」「删除」按钮；「版本」可见 |
| AC-C6 | 权限收回后点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-C10 | 管理员登录 | Prompt 页面、菜单、按钮与 V1 行为一致，原有业务流程回归通过 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 创建与编辑复用同一 `PromptCreate` 组件，路由权限不同 | 由 `RequirePermission` 在路由层按 `prompt:create`/`prompt:update` 分别包裹，页面不重复判断保存权限 |
| R2 | 拥有 `prompt:update` 无 `prompt:publish` 的用户可编辑不可发布 | 符合 PRD 权限粒度设计；发布按钮隐藏，后端 `prompt:publish` 独立校验 |
| R3 | 版本列表与 Prompt 列表共用 `prompt:list` | 符合 PRD FR-3.1「同一资源只读接口共用一个 list 权限码」 |
| R4 | 发布/回滚版本号生成规则与 `is_current` 维护沿用 V1 | 本版本不修改业务逻辑，仅增加权限依赖 |
| R5 | 删除 Prompt 后版本记录确定残留：`Prompt.versions` 未配置 `cascade`，`delete_prompt` 调用 `delete_by_id` 批量删除，且 SQLite 未开启外键约束，`prompt_versions` 不会自动删除 | 实现阶段在 `PromptService.delete_prompt` 中显式删除 `prompt_versions`（或为关系配置级联），并在验证中直查 `prompt_versions` 确认无残留（与 `database-plan.md` 风险 D1 同源） |
