# 角色管理模块设计计划书（role）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成角色管理模块在 V2 RBAC 下的设计：7 个角色接口声明 `role:*` 权限码、角色管理页「创建角色 / 编辑 / 删除 / 分配权限」按钮按权限显隐，分配权限弹窗使用未分页权限列表，并保证角色权限调整下一次请求立即生效。

**Architecture:** 后端 `src/modules/role` 保持 `api → service → repository → model` 分层；`api.py` 为 7 条路由注入 `require_permission("role:*")`；`RoleService.assign_permissions` 通过 ORM 多对多关系整体替换 `role.permissions`，因此权限变更实时生效。角色管理页通过 `useAuth().hasPermission` 控制操作入口；「分配权限」弹窗受 `role:assign` 控制，内部依赖 `GET /permissions/`（需 `permission:list`）。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async（`Role.permissions` `lazy="selectin"`）、Pydantic v2；前端 React 19 + TypeScript + shadcn/ui 对话框与复选框组件。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-2.4、FR-3.2、FR-3.3、FR-3.5、FR-4.4、§6.1、AC-B4、AC-B6、AC-B7、AC-C6、AC-D4）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（R8）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、5、8）。

## 全局约束

- 角色接口权限码：`role:list`、`role:create`、`role:update`、`role:delete`、`role:assign`。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 角色权限取并集；角色权限变更下一次请求立即生效，不引入权限缓存。
- 内置角色 `admin`（48 条）与 `operator`（9 条只读）由 `init_data.py` 幂等补齐，不回收管理员追加的权限。
- SQLite 默认未开启外键约束，关联清理需在服务层显式完成；角色删除当前未清理关联，见风险 R2 与 Task 4 建议。
- 前端无权限按钮不渲染；写操作失败展示可见错误提示。
- 本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **角色权限被移除后立即生效**：管理员移除某角色的 `agent:create` 后，该角色用户不重新登录再次创建 Agent 返回 403 → Task 2、AC-B6。
2. **分配权限替换语义**：`PUT /roles/{role_id}/permissions` 以传入 `permission_ids` 整体替换角色权限；无效权限 ID 列表返回业务错误；重复 ID 不应导致关联重复 → Task 2 验证。
3. **删除角色的关联残留**：`RoleService.delete_role` 当前仅按主键删除 `roles` 行，SQLite 外键未启用时 `role_permissions` 与 `user_roles` 可能残留 → 建议 Task 4 显式清理。
4. **分配权限弹窗权限组合**：按钮受 `role:assign` 控制，弹窗请求 `GET /permissions/` 需要 `permission:list` → UI 设计说明与错误提示。
5. **仅登录用户访问角色接口**：无 `role:list` 时列表 403；侧边栏「角色管理」不显示；直接访问 `/system/roles` 进入 403 页面 → Task 3。
6. **内置角色误操作**：管理员可删除/修改内置角色 `admin`/`operator`（V1 无保护）；`admin` 用户本身因 `is_superuser=true` 不受影响；重新执行 `init_data.py` 会补齐内置角色（若已被删除则重建）→ 记录为风险。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/role/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py`、`src/modules/permission/repository.py` |
| 前端代码 | `app/src/pages/system/Roles.tsx`；协作：`app/src/pages/system/Users.tsx`（复用 `GET /roles/` 分配角色弹窗）、`app/src/contexts/AuthContext.tsx` |
| 本版本范围 | 角色接口权限声明、角色管理页按钮权限、分配权限弹窗权限依赖与错误提示、删除关联清理（建议项） |
| 不在范围 | 角色层级/继承、组织/部门/租户隔离、内置角色写保护（新增约束）、字段级权限 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `role/api.py` | 7 条路由：分页搜索、创建、详情、全量列表、更新、删除、分配权限 | 逐条注入 `require_permission("role:*")` |
| `role/service.py` | 角色编码唯一校验、CRUD、`assign_permissions`（批量校验权限 ID 后整体替换 `role.permissions`） | 建议在 `delete_role` 中显式清理关联行 |
| `role/repository.py` | `get_by_code`、`get_by_ids`、分页搜索（按 `name`、`code` 模糊） | 建议新增删除关联方法（`delete_role_links`） |
| `role/model.py` | `Role` 表；`role_permissions`、`user_roles` 关联表定义 | 不变 |
| `role/schema.py` | `RoleCreate`、`RoleUpdate`、`RoleRead`（含 `permissions` 嵌套）、`RoleAssignPermissions` | 不变 |
| `pages/system/Roles.tsx` | 角色列表、创建/编辑表单弹窗、分配权限弹窗、删除确认 | 按钮按权限显隐 + 错误提示 |

### 2.2 角色接口权限声明

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `GET /api/v1/roles/search` | `role:list` | 分页搜索（`name`、`code`） |
| `GET /api/v1/roles/{role_id}` | `role:list` | 角色详情 |
| `GET /api/v1/roles/` | `role:list` | 未分页全量列表（用户管理「分配角色」弹窗依赖） |
| `POST /api/v1/roles` | `role:create` | 创建角色（`code` 唯一） |
| `PUT /api/v1/roles/{role_id}` | `role:update` | 更新名称/描述（`code` 不可改） |
| `DELETE /api/v1/roles/{role_id}` | `role:delete` | 删除角色 |
| `PUT /api/v1/roles/{role_id}/permissions` | `role:assign` | 分配角色权限（整体替换） |

> 权限依赖组合说明：用户管理页「分配角色」弹窗调用 `GET /roles/`，需用户同时具备 `role:list`；角色管理页「分配权限」弹窗调用 `GET /permissions/`，需同时具备 `permission:list`（PRD FR-4.4 已记录）。

### 2.3 角色权限变更生效链路

```mermaid
sequenceDiagram
    participant ADMIN as 管理员（角色管理页）
    participant API as PUT /roles/{id}/permissions
    participant SVC as RoleService.assign_permissions
    participant DB as SQLite
    participant U as 绑定该角色的用户
    ADMIN->>API: permission_ids（需 role:assign）
    API->>SVC: 校验角色存在 → 批量查询权限 ID → 数量一致性校验
    SVC->>DB: 替换 role_permissions 关联（role.permissions = permission_list）
    SVC-->>ADMIN: RoleRead（含新权限集合）
    U->>API: 下一次任意业务请求（无需重新登录）
    API->>DB: get_current_user（selectin 预加载 roles→permissions）
    API-->>U: 新权限集合判定 → 放行或 code=403
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class User {
        +int id
        +str username
        +Role[] roles
    }
    class Role {
        +int id
        +str code
        +str name
        +str description
        +Permission[] permissions
    }
    class Permission {
        +int id
        +str code
        +str name
        +str description
    }
    User "N" --> "M" Role : user_roles
    Role "N" --> "M" Permission : role_permissions
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : "user_id"
    ROLES ||--o{ USER_ROLES : "role_id"
    ROLES ||--o{ ROLE_PERMISSIONS : "role_id"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "permission_id"

    ROLES {
        bigint id PK "自增"
        varchar code UK "100, 角色编码"
        varchar name "100, 角色名称"
        varchar description "200, 可空"
        datetime created_at
        datetime updated_at
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK "roles.id CASCADE"
        bigint permission_id PK,FK "permissions.id CASCADE"
    }
    USER_ROLES {
        bigint user_id PK,FK "users.id CASCADE"
        bigint role_id PK,FK "roles.id CASCADE"
    }
    USERS {
        bigint id PK
        varchar username UK
        varchar email UK
        boolean is_superuser
    }
    PERMISSIONS {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, 可空"
    }
```

- `roles.code` 唯一；`role_permissions` 复合主键 (`role_id`, `permission_id`) 防止重复授权。
- 内置角色：`admin`（管理员，48 条权限）、`operator`（运营人员，9 条只读权限）。
- 完整字段与约束见 `database-plan.md` 4.2、4.4、4.5。

## 四、UI 设计（页面设计）

### 4.1 页面清单与路由

| 路由 | 页面 | 页面权限 | 原型 |
|------|------|----------|------|
| `/system/roles` | 角色管理 | `role:list` | `docs/ui/v9_system.html`（系统管理-角色管理区块） |

### 4.2 页面结构与组件

- **布局**：侧边栏 + 顶栏面包屑「系统管理 / 角色管理」+ 内容区卡片。
- **顶部工具栏**：标题「角色管理」；主按钮「创建角色」；搜索框（placeholder「搜索角色名称、编码...」）与分页。
- **角色表格**：列（现状）`ID`、`编码`、`名称`、`描述`、`权限数`、`操作`；行内图标按钮「编辑」「分配权限」「删除」；删除弹二次确认对话框。
- **弹窗 1：角色表单对话框**：字段 `角色编码`（如 `admin`，编辑时禁用）、`角色名称`（如 `管理员`）、`描述`（可选）；按钮「取消」「保存」；提交 loading；失败（如编码重复）展示后端 `message`。
- **弹窗 2：分配权限对话框**：加载全部权限（未分页 `GET /permissions/`），当前实现为**未分组的平铺复选框列表**并按角色现有权限回显；按钮「取消」「保存」；保存调用 `PUT /roles/{id}/permissions`。按模块分组展示可作为原型优化建议，本版本不做交互重构（PRD FR-3.5）。
- **状态**：加载中/空数据/错误提示；写操作失败展示可见错误（`ApiErrorToast` + 弹窗内提示）。

### 4.3 权限显隐规则

| 操作 / 入口 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 路由 `/system/roles` | `role:list` | 直接访问渲染 403 页面；侧边栏菜单项不显示 |
| 「创建角色」按钮 | `role:create` | 不渲染 |
| 行内「编辑」 | `role:update` | 不渲染 |
| 行内「删除」 | `role:delete` | 不渲染 |
| 行内「分配权限」 | `role:assign` | 不渲染；调用 `GET /permissions/` 另需 `permission:list`，缺失时弹窗内提示 403 |

### 4.4 静态原型要求（`docs/ui/v9_system.html` 角色管理区块）

- 补充三种角色态演示：管理员全部按钮可见；运营人员（只读）无「创建角色」「编辑」「删除」「分配权限」；无 `role:list` 时菜单隐藏并演示直接访问 `/403`。
- 分配权限弹窗原型按现有平铺复选框展示全部 48 条权限码（不新增分组交互，沿用 PRD「不做交互重构」要求），可附模块标签示意「权限码清单以 PRD FR-3.2 为准」。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格；接口数量核对：7 条受保护接口 = role 资源在 PRD FR-3.2 的全部映射。

## 六、任务拆分与实施步骤

### Task 1: 角色管理 7 条路由声明权限码

**Files:**
- Modify: `src/modules/role/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 7 条路由注入 `Depends(require_permission("role:*"))`。
- [ ] **Step 2:** 路由覆盖测试确认 role 资源 7 条映射完整；集成测试确认无 token 401、`operator` 调用 `PUT /roles/{id}/permissions` 返回 403（AC-B4）、管理员放行。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: 权限实时生效验证

**Files:**
- Test: `test/test_rbac_api.py`

- [ ] **Step 1:** 构造自定义角色含 `agent:list` + `agent:create`，用户绑定后调用 `POST /agents` 成功；管理员调用 `PUT /roles/{id}/permissions` 移除 `agent:create`；同一 token 再次 `POST /agents` 返回 `code=403`（AC-B6）。
- [ ] **Step 2:** 验证多角色并集：用户绑定角色 A（`agent:list`）与角色 B（`prompt:create`），两类接口分别可调用，其余 403（AC-B7）。
- [ ] **Step 3:** 验证分配权限 ID 校验：包含无效 ID 返回业务错误；正常分配后 `GET /roles/{id}` 返回新权限集合。状态：**未完成**。

### Task 3: 角色管理页按钮权限与错误提示

**Files:**
- Modify: `app/src/pages/system/Roles.tsx`

**Interfaces:**
- Consumes: `useAuth().hasPermission(code?: string): boolean`；全局错误提示事件。

- [ ] **Step 1:** 按 4.3 表格包裹「创建角色」「编辑」「分配权限」「删除」按钮。
- [ ] **Step 2:** 创建/编辑/删除/分配权限失败时展示可见错误提示；403 优先展示后端 `message`。
- [ ] **Step 3:** 手工验证：管理员全部可见；`operator` 仅列表；仅有 `role:list` 无写按钮；直接访问 `/system/roles` 无 `role:list` 进入 403 页面。状态：**未完成**。

### Task 4: 角色删除关联清理（建议项，非 PRD 强制验收）

**Files:**
- Modify: `src/modules/role/repository.py`、`src/modules/role/service.py`
- Test: `test/test_rbac_seed.py` 或新增用例

- [ ] **Step 1:** 在 `RoleRepository` 增加按 `role_id` 删除 `role_permissions` 与 `user_roles` 关联行的方法。
- [ ] **Step 2:** `delete_role` 先删除两类关联行，再删除 `roles` 记录（防止 SQLite 下残留）。
- [ ] **Step 3:** 测试删除角色后两张关联表无该角色残留。状态：**未完成（建议与 Task 1 一并处理）**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部角色接口 | 全部放行 |
| AC-B4 | `operator` 调用 `PUT /api/v1/roles/{id}/permissions` | `code=403`，`message="无权限执行该操作"` |
| AC-B6 | 移除角色 `agent:create` 后该角色用户不重新登录创建 Agent | 返回 `code=403` |
| AC-B7 | 用户绑定两角色权限并集 | 各自权限可用，其余 403 |
| AC-C6 | 权限收回后点击删除（若仍可见） | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-D1 | 全新库初始化 | `admin` 角色绑定 48 条；`operator` 角色绑定 9 条只读 |
| AC-D4 | 管理员给 `operator` 追加 `tool:create` 后重新初始化 | 追加权限保留；缺失默认权限补齐 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 分配权限弹窗依赖 `permission:list`；仅授予 `role:assign` 时弹窗内 `GET /permissions/` 返回 403 | 管理员配置角色时同时授予 `permission:list`；前端弹窗内展示后端错误 |
| R2 | `delete_role` 仅删除 `roles` 行；SQLite 未开启外键级联，`role_permissions`/`user_roles` 可能残留 | 建议 Task 4 显式清理并补测试；不影响 PRD 强制验收项 |
| R3 | 未禁止删除/改名内置角色 `admin`、`operator` | V1 行为保留；`admin` 用户凭 `is_superuser=true` 不受影响；重新初始化可补齐内置角色与默认权限 |
| R4 | `GET /roles/` 未分页返回全量角色 | 角色数量小可接受；用户分配角色弹窗依赖该接口 |
| R5 | 分配权限传入重复 `permission_ids` | 依赖 ORM 集合关系去重；实现时校验数量比较（`len(permission_list) != len(permission_ids)`）可能把重复 ID 误判为无效 ID，属既有行为，保持现状并在测试中注明 |
| R6 | 角色编码创建后不可修改（`RoleUpdate` 无 `code`） | 保持 V1 设计；角色重命名不影响关联 |
