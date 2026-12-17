# RBAC 授权核心与权限数据初始化设计计划书（rbac-core）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立全后端统一的认证/授权核心：48 条权限码目录、`get_current_user`（401）与 `require_permission(code)`（403）依赖、统一错误码与响应信封、权限种子幂等同步与存量升级、权限删除关联清理，并以自动化测试证明 72 条受保护接口全部受控。

**Architecture:** `src/core/permissions.py` 作为权限码唯一目录（48 条定义、只读集合、旧通配符集合、内置角色默认权限）；`src/core/deps.py` 提供认证依赖与权限依赖工厂，权限计算复用 `User.roles → Role.permissions` 的 `selectin` 预加载；`src/core/exceptions.py` 定义 `BizException(401/403)` 并由异常处理器转为 HTTP 200 统一信封；`init_data.py` 以幂等方式同步权限、内置角色与演示账号。

**Tech Stack:** FastAPI 依赖注入、SQLAlchemy 2.0 async、SQLite/aiosqlite、pytest + pytest-asyncio + httpx；`loguru` 日志。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-1.2、FR-1.3、FR-1.4、FR-2.1~FR-2.7、FR-3.1~FR-3.4、§6.1）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（S4、I1、I2、I3）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 1、2、4、5）。

## 全局约束

- 权限码以 PRD FR-3.2 为唯一定义（48 条），不得增删或改名；禁止再使用通配符权限码。
- 公开接口仅 4 条：`GET /health`、`GET/POST /api/v1/captcha`、`POST /api/v1/auth/login`；仅登录接口 1 条：`GET /api/v1/users/me`；其余 72 条 `/api/v1` 接口必须声明且仅声明一个权限码。
- 统一响应：HTTP 200 + `{"code","message","data"}`；未认证 `code=401`，缺省 `message="未登录或 token 已过期"`（用户不存在为 `"用户不存在"`，禁用为 `"账号已被禁用"`）；无权限 `code=403`，`message="无权限执行该操作"`。
- 认证先于授权：未登录访问需权限接口返回 401 而非 403。
- 超级管理员（`is_superuser=true`）直接放行；多角色权限取并集；实时查库判定，不引入缓存。
- 缺失/非法 `Authorization` 头也必须返回统一信封 `code=401`，不得由框架返回 `{"detail": ...}`。
- `init_data.py` 必须幂等且可在已有用户/业务数据的库上重复执行；不得回收管理员手工追加给内置角色的权限；不得删除管理员自建权限码。
- 不新增数据表、不修改表结构；不依赖 SQLite 外键级联。
- 本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **缺失或畸形 Authorization 头**：期望 HTTP 200 信封 `code=401`（而非框架默认 HTTP 401 `{"detail": ...}`）→ Task 1、Task 5。
2. **过期/伪造 token、用户不存在、被禁用账号**：期望 `code=401` 对应提示信息 → Task 1 单测、Task 5 集成测试。
3. **超管未绑定任何角色**：仍可访问全部接口，`/users/me` 返回数据库全部权限码（含管理员自建码）→ Task 3（`user-plan.md`）、Task 5。
4. **权限收回后不重新登录**：下次请求立即 `code=403` → Task 5 实时生效测试。
5. **SQLite 未开启外键**：删除旧通配符权限码或管理员删除自定义权限码时不得残留 `role_permissions` 关联行 → Task 2 测试。
6. **重复执行 `init_data.py`**：不产生重复权限/关联；管理员追加权限、自建权限码不被回收/删除 → Task 2 测试。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 代码位置 | `src/core/permissions.py`、`src/core/deps.py`、`src/core/exceptions.py`、`src/utils/jwt_utils.py`、`init_data.py`、`bootstrap_db.py`（可选便利项） |
| 上游依赖 | `src/modules/user/model.py`、`role/model.py`、`permission/model.py`（ORM 关系与 `selectin` 预加载） |
| 下游消费者 | 全部业务模块 `api.py`（`require_permission`）、`GET /users/me`（`get_current_user` + 权限集合）、`init_data.py`（种子同步）、前端 `AuthContext`（消费 `/users/me`） |
| 本版本范围 | 认证依赖、授权依赖、权限码目录、错误码常量、权限种子同步、旧权限清理、权限删除关联清理、自动化测试 |
| 不在范围 | 数据级权限、刷新 token、token 吊销、SSO、API Key 鉴权、权限缓存、V3 智能助手 |

## 二、架构设计

### 2.1 组件与职责

| 组件 | 文件 | 职责 | 对外约定 |
|------|------|------|----------|
| 权限码目录 | `src/core/permissions.py` | 唯一定义 48 条 `PERMISSION_DEFS`（code/name/description）、`ALL_PERMISSION_CODES`、9 条 `READONLY_PERMISSION_CODES`、5 条 `LEGACY_WILDCARD_CODES`、`ROLE_DEFAULT_PERMISSIONS`（`admin`→48 条，`operator`→9 条） | 其他模块只读引用，不得另行硬编码权限码清单 |
| 错误码常量 | `src/core/exceptions.py` | `ERR_UNAUTHENTICATED=401`、`ERR_UNAUTHENTICATED_MSG="未登录或 token 已过期"`、`ERR_FORBIDDEN=403`、`ERR_FORBIDDEN_MSG="无权限执行该操作"`；`BizException` 与统一异常处理器 | 所有 401/403 通过 `BizException` 返回 HTTP 200 信封 |
| OAuth2 方案 | `src/utils/jwt_utils.py` | `oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)` | 缺少/非法请求头交由 `get_current_user` 统一处理为 `code=401` |
| 认证依赖 | `src/core/deps.py` | `get_current_user(token, db) -> User`：校验缺失、格式、签名、过期、用户存在、`is_active` | 供登录态接口与 `require_permission` 复用 |
| 权限计算 | `src/core/deps.py` | `get_user_permission_codes(user) -> set[str]`：遍历 `user.roles[].permissions[]` 去重汇总 | 纯内存计算，依赖 `selectin` 预加载，无 N+1 |
| 权限依赖工厂 | `src/core/deps.py` | `require_permission(code) -> Callable`：内部依赖先认证再判定；超管放行；无权记录日志并抛 `BizException(403)`；返回的依赖函数带 `permission_code: str` 属性 | 每个受保护接口以 `Depends(require_permission("<code>"))` 声明 |
| 种子同步 | `init_data.py` | `sync_permissions(db, roles)`、`seed_auth(db)`、`OPERATOR_CREDENTIALS` 等 | 幂等；支持全新库与 V1 存量库升级 |
| 权限删除清理 | `src/modules/permission/repository.py`、`service.py` | `PermissionRepository.get_all_codes()`、`delete_role_links(permission_id)`；`PermissionService.delete_permission` 先删关联再删权限 | 不依赖外键级联 |

### 2.2 授权判定流程

```mermaid
flowchart TD
    A[请求 /api/v1/**] --> B{公开接口?}
    B -- 是 --> Z[执行业务]
    B -- 否 --> C[get_current_user]
    C --> D{token 存在且校验通过?}
    D -- 否 --> E[BizException 401<br/>未登录或 token 已过期]
    D -- 是 --> F{用户存在?}
    F -- 否 --> G[BizException 401<br/>用户不存在]
    F -- 是 --> H{is_active?}
    H -- 否 --> I[BizException 401<br/>账号已被禁用]
    H -- 是 --> J{接口仅需登录?}
    J -- 是 --> Z
    J -- 否 --> K{is_superuser?}
    K -- 是 --> Z
    K -- 否 --> L{code ∈ get_user_permission_codes(user)?}
    L -- 是 --> Z
    L -- 否 --> M[记录拒绝日志<br/>BizException 403 无权限执行该操作]
```

### 2.3 权限码目录（48 条）

| 资源 | 权限码（名称） | 数量 | 受保护接口 |
|------|----------------|------|------------|
| user | `user:list`（查看用户）、`user:create`（创建用户）、`user:update`（修改用户）、`user:delete`（删除用户） | 4 | 7 |
| role | `role:list`（查看角色）、`role:create`（创建角色）、`role:update`（修改角色）、`role:delete`（删除角色）、`role:assign`（分配角色权限） | 5 | 7 |
| permission | `permission:list`（查看权限）、`permission:create`（创建权限）、`permission:update`（修改权限）、`permission:delete`（删除权限） | 4 | 6 |
| provider | `provider:list`（查看供应商）、`provider:create`（创建供应商）、`provider:update`（修改供应商）、`provider:delete`（删除供应商）、`provider:test`（测试供应商连接） | 5 | 6 |
| model | `model:list`（查看模型）、`model:create`（创建模型）、`model:update`（修改模型）、`model:delete`（删除模型） | 4 | 5 |
| prompt | `prompt:list`（查看 Prompt）、`prompt:create`（创建 Prompt）、`prompt:update`（修改 Prompt）、`prompt:delete`（删除 Prompt）、`prompt:publish`（发布 Prompt）、`prompt:rollback`（回滚 Prompt 版本） | 6 | 8 |
| agent | `agent:list`（查看 Agent）、`agent:create`（创建 Agent）、`agent:update`（修改 Agent）、`agent:delete`（删除 Agent）、`agent:status`（启停 Agent）、`agent:publish`（发布 Agent 版本）、`agent:rollback`（回滚 Agent 版本） | 7 | 10 |
| knowledge | `knowledge:list`（查看知识库）、`knowledge:create`（创建知识库）、`knowledge:update`（修改知识库）、`knowledge:delete`（删除知识库资源）、`knowledge:upload`（上传文档）、`knowledge:retry`（重试文档处理）、`knowledge:test`（检索测试） | 7 | 15 |
| tool | `tool:list`（查看工具）、`tool:create`（注册工具）、`tool:update`（修改工具）、`tool:delete`（删除工具）、`tool:status`（启停工具）、`tool:test`（测试工具） | 6 | 8 |
| **合计** | | **48** | **72** |

- 只读集合（9 条）：每个资源的 `:list` 权限码；内置 `operator` 角色默认仅拥有该 9 条。
- 旧通配符（5 条）：`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`。
- 内置角色默认映射：`admin` → 全部 48 条；`operator` → 9 条只读。`admin` 用户（`is_superuser=true`）不依赖角色绑定。

### 2.4 权限拒绝日志

- 拒绝时使用现有 `loguru` 记录：用户 id、请求方法、请求路径、所需权限码（例如 `用户 {id} 缺少权限 {code}，拒绝访问`）。
- 不新增独立授权日志表或页面；日志仅用于排查，不作为审计数据源。

### 2.5 错误码与响应格式

| 业务码 | 含义 | HTTP 状态码 | 提示信息 | 场景 |
|--------|------|-------------|----------|------|
| 200 | 成功 | 200 | `success`/业务文案 | 正常 |
| 401 | 未认证 | 200 | `未登录或 token 已过期` / `用户不存在` / `账号已被禁用` | 无 token、格式错误、签名非法、过期、用户不存在、账号禁用 |
| 403 | 无权限 | 200 | `无权限执行该操作` | 已登录但权限码不在生效集合 |
| 10001~10004 | 登录业务错误 | 200 | 沿用 V1 | 见 `auth-plan.md` |

- 前端必须按响应体 `code` 判断 401/403，同时兼容 HTTP 状态码 401/403（代理或框架层）。

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class User {
        +int id
        +str username
        +bool is_active
        +bool is_superuser
        +Role[] roles
        +有效权限码并集() set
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
        bigint id PK
        varchar username UK
        boolean is_active
        boolean is_superuser
    }
    ROLES {
        bigint id PK
        varchar code UK
        varchar name
        varchar description
    }
    PERMISSIONS {
        bigint id PK
        varchar code UK
        varchar name
        varchar description
    }
    USER_ROLES {
        bigint user_id PK,FK
        bigint role_id PK,FK
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK
        bigint permission_id PK,FK
    }
```

- 完整字段与约束见 `database-plan.md` 第四章；V2 不新增表、不改结构。
- `users.roles`、`roles.permissions` 均已配置 `lazy="selectin"`，认证时一次查询预加载角色与权限，避免 N+1。

### 3.3 种子同步数据流

```mermaid
flowchart LR
    A[python init_data.py] --> B{检查/创建用户表与内置角色}
    B --> B1[seed_auth]
    B1 --> C[确保内置角色 admin/operator 存在]
    C --> D[sync_permissions]
    D --> D1[按 code 精确清理 5 条旧通配符权限<br/>先删 role_permissions 再删 permissions]
    D1 --> D2[按 48 条清单 upsert permissions<br/>不存在新增；已存在更新 name/description]
    D2 --> D3[为 admin 补齐 48 条、operator 补齐 9 条关联<br/>只增不减；刷新 role.permissions]
    D3 --> E[确保 admin 用户存在且 is_superuser=true<br/>不存在时绑定 admin 角色]
    E --> F[确保 operator 演示账号存在<br/>已存在则跳过，不重置密码与角色]
    F --> G[业务演示数据仅在对应表为空时初始化]
```

**同步语义清单：**

| 序号 | 规则 |
|------|------|
| 1 | 权限同步不再以"用户表为空"为前提：即使用户已存在也执行权限补齐 |
| 2 | 权限码不存在则新增；已存在则更新名称、描述为 FR-3.2 清单值（当前 `PERMISSION_DEFS` 的 description 均为空字符串，落库为 `NULL`，清单未定义非空描述）；`code` 与现有角色关联不变 |
| 3 | 清理旧通配符 5 条：按 `code` 精确匹配；先 `DELETE role_permissions WHERE permission_id IN (...)`，再 `DELETE permissions WHERE id IN (...)` |
| 4 | 内置角色补齐为"缺什么补什么"：不回收管理员手工追加到 `admin`/`operator` 的权限；不删除任何用户、角色、业务数据 |
| 5 | 演示账号 `operator`（`operator`/`123456`/`operator@example.com`/`is_superuser=false`/绑定 `operator` 角色）已存在则跳过，不重置密码与角色 |
| 6 | 管理员自建权限码（不在 48 条清单中）不删除、不修改 |
| 7 | 若管理员删除某默认权限码关联后再次执行初始化，该默认权限会重新补齐（PRD 说明的预期行为） |

## 四、UI 设计（页面设计）

本模块无独立业务页面，作为全局权限体系的基础设施影响全部页面。相关原型与交互规格：

### 4.1 403 无权限页面（新增原型 `docs/ui/v10_403.html`）

| 项 | 规格 |
|----|------|
| 路由 | `/403`（登录用户可访问；`RequirePermission` 无权时直接渲染同一 `Forbidden` 组件） |
| 布局 | 侧边栏 + 顶栏保持 `DashboardLayout`；内容区垂直水平居中卡片，最大宽度约 480px，卡片白底、圆角 8px、阴影 |
| 文案 | 标题「403 无权限访问」；正文「您没有权限访问此页面」；可附当前请求页面名称/路径（简短灰字） |
| 操作 | 主按钮「返回首页」，点击跳转 `/`；无其他受保护数据展示 |
| 权限态 | 仅要求登录；未登录访问 `/403` 由 `AuthGuard` 跳 `/login` |
| 静态原型形态 | 单文件 HTML + 内嵌 CSS + 原生 JS；复用 `docs/ui/v9_system.html` 的 `:root` 变量与侧边栏结构；JS 仅处理按钮点击跳转演示 |

### 4.2 全局体验影响

- 权限未加载完成时显示加载占位「加载中...」，不渲染受保护页面。
- `/users/me` 加载失败（非 401）时显示「用户信息加载失败」+「重试」按钮，不渲染受保护内容。
- 所有页面写操作返回 403 时以右上角 toast（`ApiErrorToast`）展示后端 `message`，并保留页面内错误提示；不清除登录态。
- 菜单/按钮显隐规则见 `frontend-plan.md` 与各业务模块计划书。

## 五、接口与权限映射

本模块不新增路由，约定全量路由的保护分类：

| 分类 | 数量 | 路由 |
|------|------|------|
| 公开（无需 token） | 4（含 `/health`） | `GET /health`、`GET /api/v1/captcha`、`POST /api/v1/captcha`、`POST /api/v1/auth/login` |
| 仅登录（`get_current_user`） | 1 | `GET /api/v1/users/me` |
| 接口级授权（`require_permission`） | 72 | 见各业务模块计划书第五章；`POST /api/v1/knowledge-bases/{kb_id}/documents` 由仅登录改为 `knowledge:upload` |

**路由覆盖测试约定（`test/test_rbac_routes.py`）**：遍历 FastAPI 全部 `APIRoute`，对 `/api/v1` 路由断言——公开集合不在受保护映射中；`/users/me` 仅依赖 `get_current_user`；其余每条路由的依赖链中存在且仅存在一个带 `permission_code` 属性的依赖，且其值与 PRD FR-3.2 映射一致；`/health` 公开。路由新增/改名而未登记时应测试失败。

## 六、任务拆分与实施步骤

### Task 1: 权限码目录与认证/授权核心依赖

**Files:**
- Create: `src/core/permissions.py`
- Modify: `src/core/exceptions.py`、`src/utils/jwt_utils.py`、`src/core/deps.py`
- Test: `test/test_rbac_core.py`

**Interfaces:**
- Produces: `PERMISSION_DEFS`（48 条 `(code, name, description)`）、`ALL_PERMISSION_CODES`、`READONLY_PERMISSION_CODES`、`LEGACY_WILDCARD_CODES`、`ROLE_DEFAULT_PERMISSIONS`；`ERR_UNAUTHENTICATED`/`ERR_UNAUTHENTICATED_MSG`/`ERR_FORBIDDEN`/`ERR_FORBIDDEN_MSG`；`get_current_user(token, db) -> User`、`get_user_permission_codes(user) -> set[str]`、`require_permission(code) -> Callable`（带 `permission_code` 属性）。

- [ ] **Step 1:** 建立权限码目录常量，逐一对照 PRD FR-3.2 的 48 条编码与名称（顺序按资源：user、role、permission、provider、model、prompt、agent、knowledge、tool）。
- [ ] **Step 2:** 补充 401/403 异常常量与提示语；将 `oauth2_scheme` 改为 `auto_error=False`；在 `get_current_user` 内判空并统一抛 `BizException(401)`，处理用户不存在与禁用两种提示。
- [ ] **Step 3:** 实现 `get_user_permission_codes` 与 `require_permission`，超管放行、并集判定、拒绝日志。
- [ ] **Step 4:** 编写 `test/test_rbac_core.py`。现状（提交 `3581202`）：已覆盖权限目录数量与集合断言（48/9/5）、角色权限并集去重、`require_permission` 超管放行/无权限拒绝（403）、`oauth2_scheme.auto_error is False`；**缺失 token 401、用户不存在/禁用、拒绝日志尚未在单测中覆盖**（注意 `src/core/deps.py` 使用 `loguru.logger.warning`，`pytest` 的 `caplog` 默认无法捕获，需使用 loguru 自定义 sink 或测试夹具捕获），随 Task 5 集成测试补齐或补充单测。
- [ ] **Step 5:** 运行 `pytest test/test_rbac_core.py -q`，现有用例全部通过。状态：**核心实现已完成（提交 `3581202`）；上述缺口测试待 Task 5 补齐**。

### Task 2: 权限种子同步、演示账号与权限删除关联清理

**Files:**
- Modify: `init_data.py`、`src/modules/permission/repository.py`、`src/modules/permission/service.py`
- Test: `test/conftest.py`、`test/test_rbac_seed.py`

**Interfaces:**
- Consumes: Task 1 的权限目录常量。
- Produces: `init_data.OPERATOR_CREDENTIALS`、`sync_permissions(db, roles)`、`seed_auth(db)`；`PermissionRepository.get_all_codes()`、`delete_role_links(permission_id)`；`PermissionService.delete_permission(permission_id)`。

- [ ] **Step 1:** 新增内存 SQLite 测试 fixture（`test/conftest.py`）：建表、会话工厂、依赖覆盖。
- [ ] **Step 2:** 重写 `sync_permissions`：旧通配符清理（先关联后权限）→ 48 条 upsert → 内置角色补齐（只增不减）→ 刷新角色权限关联。
- [ ] **Step 3:** `seed_auth` 幂等化：确保角色存在、同步权限、确保 `admin` 用户、确保 `operator` 演示账号（已存在跳过）；权限同步不因用户表非空而跳过。
- [ ] **Step 4:** 权限删除走 `delete_role_links` 后删除权限；`get_all_codes` 按 id 排序返回全部权限码。
- [ ] **Step 5:** 编写 `test/test_rbac_seed.py`：AC-D1~D5、权限删除无关联残留、重复执行幂等、旧通配符清理、追加权限保留、自建权限码保留。
- [ ] **Step 6:** 运行 `pytest test/test_rbac_seed.py -q`，预期全部通过。状态：**已完成（提交 `bf2d34f`）**。

### Task 3: 当前用户信息接口扩展（协作任务）

**Files:**
- Modify: `src/modules/user/schema.py`、`src/modules/user/service.py`、`src/modules/user/api.py`
- Test: `test/test_rbac_me.py`

- [ ] **Step 1:** `CurrentUserRead` 增加 `is_superuser`、`roles`（`RoleBrief`）、`permissions`；超管返回 `PermissionRepository.get_all_codes()`，普通用户返回 `get_user_permission_codes` 排序结果（去重）。
- [ ] **Step 2:** `UserService.get_current_user_info(user) -> CurrentUserRead`；路由保持仅 `get_current_user`。
- [ ] **Step 3:** 编写 `test/test_rbac_me.py` 覆盖超管（48+自建码）与普通用户（并集去重）结果。
- [ ] **Step 4:** 运行 `pytest test/test_rbac_me.py -q`，预期全部通过。状态：**已完成（提交 `bfd366d`）**，详见 `user-plan.md`。

### Task 4: 72 个接口声明权限码与路由覆盖测试

**Files:**
- Modify: `src/modules/{user,role,permission,provider,model,prompt,agent,knowledge,tool}/api.py`
- Test: `test/test_rbac_routes.py`

- [ ] **Step 1:** 按各模块计划书第五章映射表，为每条受保护路由依赖注入 `require_permission("<code>")`；`/users/me` 保持仅登录；知识库上传改为 `knowledge:upload`。
- [ ] **Step 2:** 编写路由覆盖测试：遍历 `app.routes` 的 `APIRoute`，断言 `/api/v1` 路由分类、受保护路由权限码与映射表一致、无未保护路由、无多余/缺失映射。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py -q`，预期全部通过。状态：**未完成（路由改造完成后编写并提交路由覆盖测试）**。

### Task 5: 后端 API 集成测试

**Files:**
- Create: `test/test_rbac_api.py`

- [ ] **Step 1:** 使用内存 SQLite + `app.dependency_overrides[get_db]` + `httpx.AsyncClient(transport=ASGITransport(app=app))` 搭建集成测试夹具。
- [ ] **Step 2:** 覆盖认证：无 token、缺失/畸形 Authorization 头、伪造/过期 token、禁用用户、`/health` 与公开接口可匿名访问、`/users/me` 返回字段（AC-A1~A5）；同时补足 Task 1 未覆盖的认证失败分支与拒绝日志断言（使用 loguru 自定义 sink 或测试夹具捕获，不使用默认 `caplog`）。
- [ ] **Step 3:** 覆盖授权：仅登录接口任意用户可访问；超管全放行；operator 只读通过、写操作 403（含上传文档）；自定义角色仅勾选 `agent:create` 时创建成功但 `GET /agents` 返回 403（AC-B5）；移除权限后不重新登录立即 403（AC-B6）；双角色并集（AC-B7）；无权限优先于资源不存在（AC-B8）；`/users/me` 超管与普通用户结果（AC-B9、AC-B10）。
- [ ] **Step 4:** 运行 `pytest test/test_rbac_api.py -q`，预期全部通过。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-A1 | 未携带 token 调用 `GET /api/v1/agents` | `code=401`，`message="未登录或 token 已过期"` |
| AC-A2 | 伪造/过期 token 调用任意业务接口 | `code=401` |
| AC-A3 | 被禁用账号（`is_active=false`）已签发 token 调用接口 | `code=401`，`message="账号已被禁用"` |
| AC-A4 | 匿名调用 `/health`、`GET/POST /captcha`、`POST /auth/login` | 正常响应 |
| AC-A5 | 携带 token 调用 `/users/me` | 返回 id、username、email、is_active、is_superuser、roles、permissions |
| AC-B1 | `/users/me` | 任意启用状态登录用户可访问 |
| AC-B2 | 超级管理员 `admin` 调用任意受保护接口 | 全部放行 |
| AC-B5 | 自定义角色仅勾选 `agent:create`，用户绑定后创建 Agent | 创建成功；调用 `GET /agents` 返回 `code=403` |
| AC-B6 | 移除角色权限后该角色用户不重新登录再次调用 | 返回 `code=403` |
| AC-B7 | 用户绑定角色 A（`agent:list`）与角色 B（`prompt:create`） | 两个权限均可用，其余 403 |
| AC-B8 | 无权限访问不存在资源接口 | 优先返回 403；有权限但资源不存在沿用原业务错误 |
| AC-B9 | `/users/me` 对超管返回 | 包含 FR-3.2 全部 48 条及管理员自建权限码 |
| AC-B10 | `/users/me` 对普通用户返回 | 角色权限并集（去重），不含无权限码 |
| AC-B11 | 逐一核对全部已注册路由 | 除公开与仅登录外，每条路由均声明权限码，无未保护接口 |
| AC-D1~D5 | 初始化场景 | 见 `database-plan.md` 8.1 |
| AC-D6 | 删除被角色绑定的自定义权限码 | 权限与 `role_permissions` 关联行一并删除，无残留 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 权限码目录、PRD、前端三处定义存在漂移风险 | 以 `src/core/permissions.py` 与 PRD FR-3.2 为唯一来源；路由覆盖测试强制校验；前端常量由清单生成/核对 |
| R2 | 权限判定每次请求读取数据库关联，无缓存 | 本版本数据量小可接受；后续按需引入缓存 |
| R3 | SQLite 外键未启用 | 所有关联清理在服务层显式执行；测试直查关联表行数 |
| R4 | `init_data.py` 重复执行会重新补齐默认权限（管理员曾删除的默认权限关联） | PRD 已说明属预期行为；如需禁止需新增字段，本版本不做 |
| R5 | 存量库升级依赖手动执行 `python init_data.py` | PRD 与审查记录已明确；`bootstrap_db.py` 自动同步仅作为可选便利项 |
| R6 | 接口新增/变更后易漏声明权限码 | 路由覆盖测试必须同步更新映射表；代码评审检查 |
