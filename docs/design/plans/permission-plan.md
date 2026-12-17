# 权限管理模块设计计划书（permission）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成权限管理模块在 V2 RBAC 下的设计：6 个权限接口声明 `permission:*` 权限码、权限删除时显式清理 `role_permissions` 关联行（不依赖 SQLite 外键级联）、权限种子 48 条幂等同步与旧通配符清理、权限管理页「创建 / 编辑 / 删除」按钮按权限显隐。

**Architecture:** 后端 `src/modules/permission` 保持 `api → service → repository → model` 分层；`api.py` 为 6 条路由注入 `require_permission("permission:*")`；`PermissionService.delete_permission` 先调用 `PermissionRepository.delete_role_links` 删除关联行再删除权限记录；`PermissionRepository.get_all_codes` 为超管 `/users/me` 提供全部权限码。权限管理页通过 `useAuth().hasPermission` 控制操作入口。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui 对话框与确认弹窗。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-2.4、FR-3.1、FR-3.2、FR-3.4、FR-3.5、FR-4.4、§6.1、AC-B9、AC-C6、AC-D2、AC-D5、AC-D6）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（I2、I11、R8）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 2、4、8）。

## 全局约束

- 权限接口权限码：`permission:list`、`permission:create`、`permission:update`、`permission:delete`。
- 权限码格式 `资源:操作`，全小写；`permissions.code` 唯一；48 条标准码以 PRD FR-3.2 为准，管理员可自建清单外权限码（不对应任何后端接口，不产生授权效果）。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 删除权限码必须同时删除 `role_permissions` 关联行（SQLite 默认未开启 `PRAGMA foreign_keys`，不得依赖外键级联）。
- 初始化同步按 `code` 精确清理 5 条旧通配符权限：`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`；不得删除管理员自建权限码。
- 本版本不重构权限管理页面交互；前端无权限按钮不渲染；写操作失败展示可见错误提示。
- 本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **删除已被角色绑定的权限码**：权限记录与其 `role_permissions` 关联行必须一并删除，无残留（SQL 直查关联行数为 0）；持有该权限的用户下一次请求立即失去访问能力 → Task 2、AC-D6。
2. **旧通配符权限清理**：按 `code` 精确匹配 5 条；先删关联行再删权限记录；其他自建权限码不受影响 → Task 2、AC-D2/AC-D5。
3. **重复执行 `init_data.py`**：不产生重复权限码与关联；已存在权限只更新 `name`/`description`，不改 `code` 与关联 → Task 2、AC-D3。
4. **超管自建权限码**：`/users/me` 的 `permissions` 取数据库全部权限码，包含管理员自建码 → `user-plan.md`、AC-B9。
5. **删除权限后页面仍停留旧界面**：下一次写操作返回 403，前端提示「无权限执行该操作」，不退出登录 → Task 3、AC-C6。
6. **权限编码编辑**：创建后 `code` 不可修改（`PermissionUpdate` 仅含 `name`、`description`）；表单编辑态禁用编码输入 → UI 设计。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/permission/{api,service,repository,model,schema}.py`；协作：`src/core/permissions.py`、`init_data.py` |
| 前端代码 | `app/src/pages/system/Permissions.tsx`；协作：`app/src/pages/system/Roles.tsx`（分配权限弹窗使用 `GET /permissions/`）、`app/src/contexts/AuthContext.tsx` |
| 本版本范围 | 权限接口权限声明、权限删除关联清理、种子同步（权限部分）、权限管理页按钮权限与错误提示 |
| 不在范围 | 权限管理页面交互重构、字段级/参数级权限、按权限码控制后端接口之外的数据级过滤、权限继承 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `permission/api.py` | 6 条路由：分页搜索、详情、全量列表、创建、更新、删除 | 逐条注入 `require_permission("permission:*")` |
| `permission/service.py` | 权限 CRUD；`delete_permission` 先清理关联再删除 | 已改造（提交 `bf2d34f`） |
| `permission/repository.py` | 分页搜索（`code`、`name`）；`get_all_codes()` 按 id 排序返回全部权限码；`delete_role_links(permission_id)` 删除关联 | 已新增（提交 `bf2d34f`） |
| `permission/model.py` | `Permission` 表（`code` 唯一、`name`、`description`） | 不变 |
| `permission/schema.py` | `PermissionCreate`、`PermissionUpdate`（不含 `code`）、`PermissionRead` | 不变 |
| `pages/system/Permissions.tsx` | 权限列表、创建/编辑弹窗、删除确认、按模块分组展示 | 按钮按权限显隐 + 错误提示 |

### 2.2 权限接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `GET /api/v1/permissions/search` | `permission:list` | 分页搜索（`code`、`name`） |
| `GET /api/v1/permissions/{permission_id}` | `permission:list` | 权限详情 |
| `GET /api/v1/permissions/` | `permission:list` | 未分页全量列表（角色管理「分配权限」弹窗依赖） |
| `POST /api/v1/permissions` | `permission:create` | 创建权限（编码唯一） |
| `PUT /api/v1/permissions/{permission_id}` | `permission:update` | 更新名称/描述 |
| `DELETE /api/v1/permissions/{permission_id}` | `permission:delete` | 删除权限并清理关联 |

### 2.3 权限删除流程

```mermaid
sequenceDiagram
    participant ADMIN as 管理员（权限管理页）
    participant API as DELETE /permissions/{id}
    participant SVC as PermissionService.delete_permission
    participant REPO as PermissionRepository
    participant DB as SQLite
    ADMIN->>API: 删除请求（需 permission:delete）
    API->>SVC: delete_permission(id)
    SVC->>REPO: get_permission(id)（不存在抛业务异常）
    SVC->>REPO: delete_role_links(id)
    REPO->>DB: DELETE FROM role_permissions WHERE permission_id = :id
    SVC->>REPO: delete_by_id(id)
    REPO->>DB: DELETE FROM permissions WHERE id = :id
    SVC-->>ADMIN: code=200 删除成功
    Note over DB: 不依赖 ON DELETE CASCADE（SQLite 默认未开启外键）
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class Permission {
        +int id
        +str code
        +str name
        +str description
    }
    class Role {
        +int id
        +str code
        +str name
        +Permission[] permissions
    }
    class User {
        +int id
        +str username
        +Role[] roles
    }
    Role "N" --> "M" Permission : role_permissions
    User "N" --> "M" Role : user_roles
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "permission_id"
    ROLES ||--o{ ROLE_PERMISSIONS : "role_id"

    PERMISSIONS {
        bigint id PK "自增"
        varchar code UK "100, 唯一, 如 agent:create"
        varchar name "100, 权限名称"
        varchar description "200, 可空"
        datetime created_at
        datetime updated_at
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK "roles.id CASCADE"
        bigint permission_id PK,FK "permissions.id CASCADE"
    }
    ROLES {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, 可空"
    }
```

- `permissions.code` 唯一约束是种子 upsert 与权限判断的基础；`role_permissions` 复合主键防重复。
- 表结构 V2 不修改；完整字段见 `database-plan.md` 4.3、4.5。

### 3.3 权限数据初始化（权限部分）

| 步骤 | 规则 |
|------|------|
| 1 | 查询 `code ∈ {agent:*, model:*, prompt:*, knowledge:*, tool:*}` 的权限 id；先删除这些 id 在 `role_permissions` 中的关联行，再删除权限记录 |
| 2 | 读取现有全部权限按 `code` 建映射；遍历 FR-3.2 的 48 条：不存在则新增，已存在则更新 `name`、`description`（以清单为准） |
| 3 | 内置角色补齐默认权限（`admin` 48 条、`operator` 9 条只读），只增不减；刷新角色权限关联 |
| 4 | 管理员自建权限码保持不动；若管理员曾删除默认权限关联，重新执行初始化会再次补齐 |

## 四、UI 设计（页面设计）

### 4.1 页面清单与路由

| 路由 | 页面 | 页面权限 | 原型 |
|------|------|----------|------|
| `/system/permissions` | 权限管理 | `permission:list` | `docs/ui/v9_system.html`（系统管理-权限管理区块） |

### 4.2 页面结构与组件

- **布局**：侧边栏 + 顶栏面包屑「系统管理 / 权限管理」+ 内容区卡片。
- **顶部工具栏**：标题「权限管理」；主按钮「创建权限」；搜索框（placeholder「搜索权限编码、名称...」）与分页。
- **权限表格**：列（现状）`ID`、`模块`（按编码前缀映射：user/role/permission/provider/model/prompt/agent/knowledge/tool，未知显示原前缀）、`权限编码`（等宽字体）、`权限名称`、`描述`、`操作`；行内图标按钮「编辑」「删除」。
- **弹窗：权限表单对话框**：字段 `权限编码`（placeholder「如: agent:read（模块:操作）」，编辑时禁用）、`权限名称`（如「Agent查看」）、`描述`（可选）；按钮「取消」「保存」；提交 loading；失败（编码重复等）展示后端 `message`。
- **删除确认弹窗**：标题「确认删除」；说明删除后绑定该权限的角色将失去对应能力；按钮「取消」「删除」（红色）。
- **状态**：加载中/空数据/错误提示；写操作失败展示可见错误（`ApiErrorToast` + 页面提示）。

### 4.3 权限显隐规则

| 操作 / 入口 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 路由 `/system/permissions` | `permission:list` | 直接访问渲染 403 页面；侧边栏菜单项不显示 |
| 「创建权限」按钮 | `permission:create` | 不渲染 |
| 行内「编辑」 | `permission:update` | 不渲染 |
| 行内「删除」 | `permission:delete` | 不渲染 |
| 角色管理「分配权限」弹窗 | `role:assign` + `permission:list` | 弹窗内 `GET /permissions/` 403 时提示错误（见 `role-plan.md`） |

### 4.4 静态原型要求（`docs/ui/v9_system.html` 权限管理区块）

- 补充权限态演示：管理员全部按钮可见；运营人员只读无写按钮；无 `permission:list` 时菜单隐藏并演示 `/403`。
- 展示 48 条权限码分组（9 个资源）与旧通配符清理后的清单示意；保留编码格式提示 `模块:操作`。
- 删除确认弹窗突出「将同时移除角色绑定」的提示文案。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：6 条受保护接口 = permission 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: 权限删除关联清理与全量权限码查询

**Files:**
- Modify: `src/modules/permission/repository.py`、`src/modules/permission/service.py`
- Test: `test/test_rbac_seed.py`

**Interfaces:**
- Produces: `PermissionRepository.get_all_codes() -> list[str]`（按 id 排序）；`PermissionRepository.delete_role_links(permission_id: int) -> None`；`PermissionService.delete_permission(permission_id: int) -> None`（先删关联再删权限）。

- [ ] **Step 1:** 在 repository 增加 `get_all_codes()` 与 `delete_role_links()`。
- [ ] **Step 2:** `delete_permission` 先 `get_permission` 校验存在，再 `delete_role_links`，最后 `delete_by_id`。
- [ ] **Step 3:** 测试：删除被角色绑定的自定义权限后 `role_permissions` 无残留；`get_all_codes` 返回全部权限码且按 id 排序。运行 `pytest test/test_rbac_seed.py -q`，预期通过。状态：**已完成（提交 `bf2d34f`）**。

### Task 2: 权限管理 6 条路由声明权限码

**Files:**
- Modify: `src/modules/permission/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 6 条路由注入 `Depends(require_permission("permission:*"))`。
- [ ] **Step 2:** 路由覆盖测试确认 permission 资源 6 条映射完整；集成测试确认无 token 401、`operator` 写操作 403、管理员放行。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 3: 权限管理页按钮权限与错误提示

**Files:**
- Modify: `app/src/pages/system/Permissions.tsx`

**Interfaces:**
- Consumes: `useAuth().hasPermission(code?: string): boolean`；全局错误提示事件。

- [ ] **Step 1:** 按 4.3 表格包裹「创建权限」「编辑」「删除」按钮。
- [ ] **Step 2:** 创建/编辑/删除失败时展示可见错误提示（403 优先展示后端 `message`）；删除成功后刷新列表。
- [ ] **Step 3:** 手工验证：管理员全部可见；`operator` 只读；仅有 `permission:list` 无写按钮；无 `permission:list` 访问 `/system/permissions` 进入 403 页面。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部权限接口 | 全部放行 |
| AC-B9 | 超管 `/users/me` | `permissions` 包含全部 48 条及管理员自建权限码（依赖 `get_all_codes`） |
| AC-C6 | 权限已被收回但页面仍停留旧界面，点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-D2 | V1 已有库执行 `python init_data.py` | 5 条通配符权限及其 `role_permissions` 关联行被移除；48 条权限补齐且名称/描述一致 |
| AC-D5 | 管理员创建自定义权限码 `report:export` 并分配角色 | 重新执行初始化不会删除该自定义权限码 |
| AC-D6 | 删除一条已被角色绑定的自定义权限码 | 权限及其 `role_permissions` 关联行一并删除，无残留关联；该角色用户下一次请求立即失去对应访问能力 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 权限码删除依赖服务层显式清理关联；若新增其他删除入口绕过 Service 会残留 | 所有删除入口必须走 `PermissionService.delete_permission`；测试直查 `role_permissions` 行数 |
| R2 | 权限管理页分页展示，但分配权限弹窗使用未分页 `GET /permissions/`，两者数据量认知可能不一致 | PRD 已说明分页仅用于浏览器展示，不影响分配；文案保持一致 |
| R3 | 管理员自建的非清单权限码不对应任何后端接口，不会产生授权效果 | 页面保留编码格式提示；PRD 风险 R7 已说明为扩展预留 |
| R4 | 删除内置权限码（如 `agent:list`）后，重新执行 `init_data.py` 会重新补齐 | PRD FR-3.4 已说明属预期行为；测试注明 |
| R5 | 权限删除确认弹窗需提示影响范围（绑定角色失去能力） | 原型与实现保留二次确认提示 |
| R6 | 权限名称/描述在初始化时被清单值覆盖 | 以 PRD FR-3.2 为准；自定义权限码不在清单内，不受影响 |
