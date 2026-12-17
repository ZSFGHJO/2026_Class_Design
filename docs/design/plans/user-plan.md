# 用户管理模块设计计划书（user）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成用户管理模块在 V2 RBAC 下的设计：7 个受保护接口声明 `user:*` 权限码、`GET /users/me` 返回角色与生效权限集合、用户管理页面按钮按权限显隐，并保证超管放行、多角色并集与密码安全不回归。

**Architecture:** 后端 `src/modules/user` 保持 `api → service → repository → model` 分层：`api.py` 为受保护路由注入 `require_permission`，`/users/me` 仅注入 `get_current_user`；`UserService.get_current_user_info` 汇总角色与权限（超管取 `PermissionRepository.get_all_codes()`，普通用户取角色权限并集并去重排序）。前端 `/system/users` 页面通过 `useAuth().hasPermission` 控制「添加用户」「分配角色」「删除」入口，分配角色弹窗依赖 `role:list`、`user:list` 两个只读权限。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async（`selectin` 预加载用户角色与权限）、Pydantic v2（`CurrentUserRead`、`UserWithRolesRead`）、bcrypt；前端 React 19 + TypeScript + shadcn/ui 对话框组件。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-2.3、FR-2.7、FR-3.2、FR-4.1~FR-4.5、§6.1、AC-A5、AC-B1~B5、AC-C5、AC-D1）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 3、4、5、8）。

## 全局约束

- 用户接口权限码：`user:list`、`user:create`、`user:update`、`user:delete`；`GET /users/me` 仅需登录，不声明权限码。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 超管（`is_superuser=true`）直接放行；`/users/me` 对超管返回数据库全部权限码。
- 普通用户 `/users/me` 的 `permissions` 为所有角色权限码去重后的字符串数组。
- 前端权限集合只存内存、不写 localStorage；按钮无权限时不渲染而非禁用。
- 保留既有 `UserRead`、`UserWithRolesRead` 结构，`CurrentUserRead` 为向下兼容扩展。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **超管未绑定任何角色**：`/users/me` 仍返回数据库全部 48 条权限码及管理员自建权限码 → Task 1、AC-B9。
2. **普通用户多角色**：`permissions` 为并集去重，不含无权限码 → Task 1、AC-B10。
3. **`/users/me` 路由顺序**：必须声明在 `/{user_id}` 之前，避免 `me` 被当作 `user_id` 解析为 400/422 → Task 2 验证。
4. **无权限优先于资源不存在**：`DELETE /users/{id}` 对无 `user:delete` 用户返回 403，即使 `id` 不存在 → Task 2。
5. **用户删除的关联残留**：SQLite 未开启外键级联，现有 `delete_user` 仅删除用户行，`user_roles` 可能残留 → 见第八章风险 R2 与建议步骤。
6. **分配角色弹窗权限依赖**：按钮受 `user:update` 控制，但弹窗请求 `GET /roles/` 与 `GET /users/{id}` 分别需要 `role:list`、`user:list` → UI 设计说明。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/user/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py`、`src/core/permissions.py`、`src/modules/permission/repository.py` |
| 前端代码 | `app/src/pages/system/Users.tsx`；协作：`app/src/contexts/AuthContext.tsx`、`app/src/services/api/client.ts` |
| 本版本范围 | 用户管理接口权限声明、`/users/me` 扩展、用户管理页按钮权限与错误提示 |
| 不在范围 | 密码策略升级、用户注册/自助改密、数据级权限（如仅查看本人）、字段级权限、登录失败次数限制 |

## 二、架构设计

### 2.1 后端分层与依赖

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `user/api.py` | 路由声明与依赖注入；8 条路由（7 受保护 + `/me`） | 为 7 条受保护路由注入 `require_permission("user:*")`；`/me` 保持 `get_current_user` |
| `user/service.py` | 用户创建（bcrypt 哈希）、分页搜索、详情、用户列表、角色列表、分配角色、删除、当前用户信息 | 新增 `get_current_user_info(user) -> CurrentUserRead`；`UserService.__init__` 增加 `PermissionRepository(db)` |
| `user/repository.py` | 用户查询、角色分配更新 | 不变 |
| `user/schema.py` | `UserCreate`、`UserRead`、`UserWithRolesRead`、`UserAssignRoles`、`RoleBrief`、`CurrentUserRead` | 新增 `RoleBrief`、`CurrentUserRead` |
| `user/model.py` | `User` 与 `user_roles` 多对多关系（`lazy="selectin"`） | 不变 |
| `core/deps.py` | `get_current_user`、`get_user_permission_codes`、`require_permission` | 已提供（提交 `3581202`） |

### 2.2 `/users/me` 响应结构

```mermaid
classDiagram
    class CurrentUserRead {
        +int id
        +str username
        +str email
        +bool is_active
        +bool is_superuser
        +RoleBrief[] roles
        +str[] permissions
    }
    class RoleBrief {
        +int id
        +str code
        +str name
    }
    CurrentUserRead "1" --> "0..*" RoleBrief : roles
```

- `permissions`：去重后的权限码字符串数组；超级管理员返回 `PermissionRepository.get_all_codes()`（按 id 排序，含管理员自建权限码）；普通用户返回 `get_user_permission_codes(user)` 排序结果。
- `roles`：精简结构（id/code/name），不嵌套权限明细。
- 该接口是前端权限的唯一数据来源，需要登录但不需要权限码。

### 2.3 用户管理接口权限声明

| 方法与路径 | 权限码 | 与 V1 差异 |
|------------|--------|------------|
| `GET /api/v1/users/search` | `user:list` | 新增认证 + 权限 |
| `GET /api/v1/users/{user_id}` | `user:list` | 新增认证 + 权限 |
| `GET /api/v1/users` | `user:list` | 新增认证 + 权限 |
| `GET /api/v1/users/{user_id}/roles` | `user:list` | 新增认证 + 权限 |
| `POST /api/v1/users` | `user:create` | 新增认证 + 权限 |
| `PUT /api/v1/users/{user_id}/roles` | `user:update` | 新增认证 + 权限 |
| `DELETE /api/v1/users/{user_id}` | `user:delete` | 新增认证 + 权限 |
| `GET /api/v1/users/me` | 仅登录 | 响应增加 `is_superuser`、`roles`、`permissions` |

> 路由顺序：`/search`、`/me` 必须在 `/{user_id}` 之前注册（现有实现已满足）；改造时不得调整顺序。

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class User {
        +int id
        +str username
        +str email
        +str hashed_password
        +bool is_active
        +bool is_superuser
        +datetime last_login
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

    USERS {
        bigint id PK "自增"
        varchar username UK "50, index"
        varchar email UK "100, index"
        varchar hashed_password "255, bcrypt"
        boolean is_active "default true"
        boolean is_superuser "default false"
        datetime last_login "nullable"
        datetime created_at
        datetime updated_at
    }
    USER_ROLES {
        bigint user_id PK,FK "users.id CASCADE"
        bigint role_id PK,FK "roles.id CASCADE"
    }
    ROLES {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, nullable"
        datetime created_at
        datetime updated_at
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK "roles.id CASCADE"
        bigint permission_id PK,FK "permissions.id CASCADE"
    }
    PERMISSIONS {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, nullable"
        datetime created_at
        datetime updated_at
    }
```

- 本模块主表 `users`，通过 `user_roles` 关联 `roles`，再经 `role_permissions` 关联 `permissions`。
- `User.roles` 与 `Role.permissions` 均为 `lazy="selectin"`，`/users/me` 计算权限避免 N+1。
- `user_roles` 为复合主键（`user_id`, `role_id`）防重复；SQLite 默认未开启外键，删除用户时需显式清理关联（见风险 R2）。
- 完整字段字典见 `database-plan.md` 4.1、4.2、4.4。

## 四、UI 设计（页面设计）

### 4.1 页面清单与路由

| 路由 | 页面 | 页面权限 | 原型 |
|------|------|----------|------|
| `/system/users` | 用户管理 | `user:list` | `docs/ui/v9_system.html`（系统管理-用户管理区块） |

### 4.2 页面结构与组件

- **布局**：侧边栏 + 顶栏「系统管理 / 用户管理」面包屑 + 内容区卡片。
- **顶部工具栏**：标题「用户管理」；右侧主按钮「添加用户」；搜索框（placeholder「搜索用户名、邮箱...」，分页搜索）。
- **用户表格**：列 `ID`、`用户名`、`邮箱`、`状态`（启用/禁用徽标）、`操作`；分页组件（每页 5 条，`PAGE_SIZE = 5`）。
- **行内操作**：图标按钮「分配角色」（hover 提示）、「删除」（危险色图标）；点击删除弹出二次确认对话框（「确认删除」+ 取消/删除按钮）。
- **弹窗 1：创建用户对话框**：字段 `用户名`、`邮箱`、`初始密码`；按钮「取消」「创建」；提交中 loading；成功后关闭并刷新列表；失败在弹窗内展示后端 `message`。
- **弹窗 2：分配角色对话框**：加载全部角色（`GET /roles/`）与用户当前角色（`GET /users/{id}`）回显为复选框列表；按钮「取消」「保存」；保存调用 `PUT /users/{id}/roles`，成功后刷新。
- **状态**：加载中「加载中...」；空数据「暂无数据」；请求失败展示可见错误提示（`ApiErrorToast` + 页面内提示）。

### 4.3 权限显隐规则

| 操作 / 入口 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 路由 `/system/users` | `user:list` | 直接访问渲染 403 页面；侧边栏「系统管理 → 用户管理」不显示 |
| 「添加用户」按钮 | `user:create` | 不渲染 |
| 行内「分配角色」按钮 | `user:update` | 不渲染 |
| 行内「删除」按钮 | `user:delete` | 不渲染 |
| 分配角色弹窗内请求 | 需同时具备 `user:update` + `user:list` + `role:list` | 若缺 `role:list`/`user:list`，弹窗内对应请求被后端 403，前端提示「无权限执行该操作」（PRD 记录的权限组合约束） |

- 分配角色弹窗的确认按钮不单独做权限判断（入口按钮已隐藏）。
- 搜索与列表查询属于页面只读能力，由路由权限 `user:list` 覆盖。

### 4.4 静态原型要求（`docs/ui/v9_system.html` 用户管理区块）

- 在现有系统管理原型上补充三种角色态演示（管理员/运营人员/自定义只读角色）：
  - 管理员：显示「添加用户」「分配角色」「删除」；
  - 运营人员（`operator` 角色，只读）：三个按钮均不显示，表格与分页正常展示；
  - 无 `user:list`：菜单不显示该入口（或原型中演示直接访问 `/403`）。
- 交互演示：删除二次确认弹窗（确认按钮亮红）、创建用户对话框校验、分配角色复选框、保存 loading、错误提示区域。
- 技术形态：沿用现有单文件 HTML + 内嵌 CSS + 原生 JavaScript，不改既有设计变量与整体布局。

## 五、接口与权限映射

见 2.3 表格；接口编号核对：7 条受保护（search、get、list、roles、create、assign roles、delete）覆盖 PRD FR-3.2 的 user 资源全部映射。

## 六、任务拆分与实施步骤

### Task 1: `/users/me` 返回角色与生效权限集合

**Files:**
- Modify: `src/modules/user/schema.py`、`src/modules/user/service.py`、`src/modules/user/api.py`
- Test: `test/test_rbac_me.py`

**Interfaces:**
- Consumes: `get_user_permission_codes`（`core/deps.py`）、`PermissionRepository.get_all_codes()`（`permission/repository.py`）。
- Produces: `RoleBrief(id, code, name)`、`CurrentUserRead(...)`、`UserService.get_current_user_info(user: User) -> CurrentUserRead`。

- [ ] **Step 1:** 在 `schema.py` 定义 `RoleBrief`（`from_attributes=True`）与 `CurrentUserRead`；保持 `UserRead`、`UserWithRolesRead` 不变。
- [ ] **Step 2:** `UserService.__init__` 增加 `PermissionRepository(db)`；实现 `get_current_user_info`：超管取全部权限码；普通用户取角色权限并集去重排序；`roles` 映射为 `RoleBrief` 列表。
- [ ] **Step 3:** `/users/me` 路由使用 `CurrentUserRead` 响应模型，依赖仅 `get_current_user`。
- [ ] **Step 4:** 编写 `test/test_rbac_me.py`：超管返回 48 条 + 自建权限码；普通用户为并集去重且不含无权限码；字段完备性。
- [ ] **Step 5:** 运行 `pytest test/test_rbac_me.py -q`，预期通过。状态：**已完成（提交 `bfd366d`）**。

### Task 2: 用户管理 7 条路由声明权限码

**Files:**
- Modify: `src/modules/user/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.3 映射为 7 条路由注入 `Depends(require_permission("user:*"))`；`/users/me` 不加权限码。
- [ ] **Step 2:** 核对路由声明顺序 `/search`、`/me` 位于 `/{user_id}` 之前。
- [ ] **Step 3:** 路由覆盖测试确认 user 资源 7 条路由权限码映射完整；集成测试确认无 token 401、operator 写操作 403、管理员放行。
- [ ] **Step 4:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 3: 用户管理页按钮权限与错误提示

**Files:**
- Modify: `app/src/pages/system/Users.tsx`

**Interfaces:**
- Consumes: `useAuth()` 的 `hasPermission(code?: string): boolean`；全局错误提示事件（`ApiErrorToast`）。

- [ ] **Step 1:** 页面组件调用 `useAuth()`，按 4.3 表格包裹「添加用户」「分配角色」「删除」按钮。
- [ ] **Step 2:** 创建用户、分配角色、删除失败时展示可见错误提示（优先后端 `message`，403 为「无权限执行该操作」）；不得仅 `console.error`。
- [ ] **Step 3:** 分配角色弹窗加载角色/当前角色失败时在弹窗内提示错误，不静默失败。
- [ ] **Step 4:** 手工验证：管理员全部可见可用；`operator` 可见列表无三个按钮；仅有 `user:list` 的用户无任何写按钮；直接访问 `/system/users` 无 `user:list` 时进入 403 页面。状态：**未完成**。

### Task 4: 用户删除关联清理（建议项，非 PRD 强制验收）

**Files:**
- Modify: `src/modules/user/service.py`、`src/modules/user/repository.py`
- Test: `test/test_rbac_seed.py` 或新增用例

- [ ] **Step 1:** `delete_user` 在删除 `users` 记录前显式删除 `user_roles` 中 `user_id` 对应的关联行（SQLite 未开启外键级联）。
- [ ] **Step 2:** 测试删除用户后 `user_roles` 无残留。状态：**未完成（建议与 Task 2 一并处理）**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-A5 | 携带 token 调用 `/users/me` | 返回 id、username、email、is_active、is_superuser、roles、permissions |
| AC-B1 | 任意启用状态登录用户调用 `/users/me` | 正常返回，不受权限码限制 |
| AC-B2 | 超级管理员调用全部用户接口 | 全部放行 |
| AC-B4 | `operator` 调用 `DELETE /api/v1/users/{id}` | `code=403`，`message="无权限执行该操作"` |
| AC-B9 | 超管 `/users/me` | `permissions` 包含 FR-3.2 全部 48 条及管理员自建权限码 |
| AC-B10 | 普通用户 `/users/me` | `permissions` 为角色权限并集（去重），不含无权限码 |
| AC-C5 | 无 `user:create` 但有 `user:list` 访问用户管理 | 可查看用户列表，不显示「创建用户」「删除」「分配角色」按钮（按各自权限码） |
| AC-C6 | 权限已被收回但页面停留旧界面，点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-D1 | 全新库初始化 | `admin` 用户 `is_superuser=true`；`operator` 演示账号存在且绑定 `operator` 角色 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 分配角色弹窗依赖 `role:list` 与 `user:list`；自定义角色若只授予 `user:update` 会导致弹窗内请求 403 | 属 PRD FR-4.4 记录的权限组合约束；管理员配置角色时同时授予读权限；前端在弹窗内展示后端错误提示 |
| R2 | `UserService.delete_user` 仅按主键删除 `users` 行；SQLite 未开启外键级联，`user_roles` 可能残留 | 建议在 Task 4 显式删除关联行并补测试；不影响本版本 PRD 验收项 |
| R3 | 未限制删除自身/删除最后一个超管等业务规则 | V1 遗留，不在本版本范围；后续按需补充 |
| R4 | `/users/me` 返回的 `roles` 不包含权限明细 | 前端仅使用 `permissions` 做判断，`roles` 用于展示；符合 PRD FR-2.7 |
| R5 | 用户创建后未分配角色的默认权限 | 无角色则无任何权限码（超管除外）；管理员需在创建后分配角色 |
| R6 | 前端 Mock 用户 `/users/me` 返回全部权限 | 仅 Mock 模式；真实模式以接口为准 |
