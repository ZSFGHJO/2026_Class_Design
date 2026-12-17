# 总体架构设计计划书（architecture）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 依据 PRD V2 完成辰光 Agent 平台 RBAC 权限管理的总体设计：明确前后端分离架构、模块边界与依赖、全局数据模型（概念类图 + 物理 ER 模型）、UI 原型规划与跨模块实施顺序。

**Architecture:** 前后端分离，非单体应用。前端为 PC 端 React 19 + TypeScript + Vite 单页应用（无移动端、鸿蒙/Android/iOS、微信小程序）；后端为 Python 3.13 + FastAPI + SQLAlchemy 2.0 async + Pydantic v2 服务，统一提供 `/api/v1` JSON 接口，响应信封为 HTTP 200 + `{code, message, data}`。认证与接口级授权统一收敛在 `src/core/deps.py`，前端 `AuthContext` 以 `GET /api/v1/users/me` 返回的权限集合驱动菜单、路由与按钮显隐。

**Tech Stack:** 前端 React 19、TypeScript(strict)、Vite、React Router v7、Tailwind/shadcn-ui；后端 FastAPI、SQLAlchemy 2.0 async、aiosqlite(SQLite)、fakeredis、MinIO（可选）、pytest/pytest-asyncio；静态页面原型使用 HTML + CSS + 原生 JavaScript。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（V2.0）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`；实现级任务清单 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`；模块设计计划书见 `docs/design/plans/*-plan.md`。

## 全局约束

- 架构已确定：前后端分离；前端 React 生态（PC）；后端 Python + FastAPI + SQLAlchemy + Pydantic；不设计移动端与小程序。
- 权限码以 PRD FR-3.2 为唯一定义，共 48 条：`user 4`、`role 5`、`permission 4`、`provider 5`、`model 4`、`prompt 6`、`agent 7`、`knowledge 7`、`tool 6`。
- 路由覆盖：`/api/v1` 共 76 条 = 3 条公开（`GET/POST /captcha`、`POST /auth/login`）+ 1 条仅登录（`GET /users/me`）+ 72 条声明权限码；另有公开的 `GET /health`。
- 统一响应信封为 HTTP 200 + `{code, message, data}`；未认证 `code=401`（缺省 `message="未登录或 token 已过期"`）；无权限 `code=403`（固定 `message="无权限执行该操作"`）。
- 超级管理员（`is_superuser=true`）直接放行；普通用户权限取所有角色权限并集；每次请求实时判定，不引入权限缓存。
- 前端权限集合仅保存在内存（Context），不写入 localStorage；localStorage 只存 `access_token`。
- 本版本不新增数据表、不修改现有表结构；不依赖 SQLite 外键级联，关联清理由服务层显式执行或使用 ORM 会话级联。
- 本版本不做：数据级权限、刷新 token/token 吊销、SSO、API Key 鉴权、V3 智能助手、未实现后端模块（工作台/对话日志/数据统计/API 密钥/审计/告警/系统配置）的权限码。
- 本计划书只做设计文档，不包含实现代码；静态原型页面（HTML + CSS + JavaScript）由原型设计工具按本计划书与各模块计划书的原型规格产出。
- `start.bat` 必须保持 GBK 编码 + CRLF 换行，本版本不修改。

## Review Focus

以下为跨模块、最容易被忽略或产生线上事故的输入/条件；每条在对应模块计划书中都有任务与验证项：

1. **缺失/畸形/过期 Authorization 头**：期望 HTTP 200 信封 `code=401`，而非框架默认 HTTP 401 `{"detail": ...}` → `rbac-core-plan.md`、`auth-plan.md`。
2. **权限被收回后不重新登录**：下一次请求立即 `code=403` → `rbac-core-plan.md` 实时生效测试。
3. **超管未绑定任何角色**：仍可访问全部接口，`/users/me` 返回数据库全部权限码（含管理员自建权限码）→ `user-plan.md`、`rbac-core-plan.md`。
4. **SQLite 未开启外键约束**：删除权限、角色等关联记录时不得残留 `role_permissions` / `user_roles` 关联行 → `permission-plan.md`、`role-plan.md`、`database-plan.md`。
5. **重复执行 `init_data.py`**：不产生重复权限/关联；管理员追加给内置角色的权限、自建权限码不被回收/删除 → `rbac-core-plan.md`。
6. **前端直接输入无权 URL / 刷新页面**：权限未加载完成前不渲染受保护页面，无权进入 403 页且不发起业务请求 → `frontend-plan.md`。
7. **`/login` 页面收到 401**：不得循环跳转登录页 → `frontend-plan.md`。

---

## 一、项目背景与目标

- 现状：V1 已具备验证码 + 密码 + JWT 登录、用户/角色/权限三张 RBAC 基础表及 CRUD、前端登录页与系统管理页面；但 76 条 `/api/v1` 接口中仅 `/users/me` 与知识库上传校验登录态，其余接口无任何保护；权限种子仅 12 条且混用通配符写法。
- V2 目标：完成 RBAC 闭环——认证（FR-1）、接口级授权（FR-2）、权限码体系与种子升级（FR-3）、前端菜单/路由/按钮级权限控制（FR-4）。
- 成功标准：未登录返回 `code=401`；无权限返回 `code=403`；有权限行为与 V1 一致；权限调整下一次请求生效；原有业务在管理员账号下回归通过。

## 二、总体架构设计

### 2.1 架构风格与部署形态

| 维度 | 设计决策 |
|------|----------|
| 架构风格 | 前后端分离，非单体应用；前端 SPA 通过 HTTP JSON 调用后端 REST 接口 |
| 前端形态 | PC Web 应用（React 19 + TypeScript + Vite），无移动端/鸿蒙/Android/iOS/微信小程序 |
| 后端形态 | Python 3.13 + FastAPI 应用，ASGI 服务监听 8080；模块化分层 |
| 通信协议 | HTTP + JSON；认证请求头 `Authorization: Bearer <token>`；统一响应信封 |
| 数据存储 | 默认 SQLite（`sqlite+aiosqlite:///./chenguang.db`）；验证码缓存使用 fakeredis（Redis 兼容）；文档对象存储为 MinIO（可选） |
| 开发启动 | `start.bat` 一键启动；后端 `uvicorn src.main:app --port 8080 --reload`；前端 `npm run dev` |

### 2.2 系统上下文图

```mermaid
flowchart LR
    subgraph Browser["PC 浏览器（React 19 + TS + Vite）"]
        Pages["页面 pages/**"] --> AuthCtx["AuthContext（内存权限集合）"]
        Pages --> Services["services/api/*"]
        AuthCtx --> AuthSvc["authService.getCurrentUser()"]
        Services --> ApiClient["apiClient（client.ts）"]
        Services --> Mock["mock/*（VITE_USE_MOCK !== 'false'）"]
        Layout["DashboardLayout 菜单过滤"] --> AuthCtx
        Guard["AuthGuard + RequirePermission"] --> AuthCtx
    end

    subgraph Backend["后端 FastAPI :8080"]
        Routers["modules/*/api.py（/api/v1）"] --> Deps["core/deps.py（get_current_user / require_permission）"]
        Routers --> Service["service.py"]
        Service --> Repo["repository.py"]
        Repo --> DB[("SQLite chenguang.db")]
        AuthApi["auth / captcha api.py"] --> Cache[("fakeredis")]
        Routers --> Ex["BizException → 统一信封"]
    end

    ApiClient -->|"Bearer token + JSON"| Routers
    AuthSvc -->|"GET /api/v1/users/me"| Routers
    Routers -->|"GET/POST /captcha, POST /auth/login（公开）"| AuthApi
```

### 2.3 后端架构

后端位于 `src/`，按职责分为四层：

| 层 | 目录 | 职责 |
|----|------|------|
| 接入层 | `modules/*/api.py` | 路由声明、`Depends` 注入、权限码声明、调用 Service、返回统一信封 |
| 服务层 | `modules/*/service.py` | 业务规则、ORM ↔ Pydantic Schema 转换、业务异常（`BizException`） |
| 仓储层 | `modules/*/repository.py` | 基于 `BaseRepository[T]` 的 CRUD、分页模糊搜索、关联查询与清理 |
| 模型层 | `modules/*/model.py`、`schema.py` | SQLAlchemy 2.0 类型化 ORM 模型；Pydantic v2 请求/响应 Schema |

公共基础设施：

- `core/`：配置（`config.py`）、依赖注入（`deps.py`：`get_db`、`get_current_user`、`require_permission`、`PageParams`）、权限码目录（`permissions.py`）、异常与处理器（`exceptions.py`）、日志（`logger.py`）、基类（`base_model.py`、`base_repository.py`、`base_schema.py`）。
- `infra/`：数据库引擎与会话（SQLAlchemy 2.0 async）、缓存客户端（fakeredis）、MinIO 客户端。
- `utils/`：JWT（`jwt_utils.py`）、密码哈希（`password_utils.py`，bcrypt）。
- `middlewares/`：`LoggingMiddleware`；`main.py` 为应用工厂（lifespan、CORS、路由注册、异常处理器）。

**请求处理链路：**

```mermaid
sequenceDiagram
    participant FE as 前端 apiClient
    participant API as FastAPI 路由
    participant AUTH as get_current_user
    participant PERM as require_permission(code)
    participant SVC as Service/Repository
    participant DB as SQLite
    FE->>API: HTTP 请求（Authorization: Bearer token）
    API->>AUTH: Bearer token 解析
    AUTH->>DB: 读取 User（selectin 预加载 roles→permissions）
    alt 无 token / 非法 / 过期 / 用户不存在 / 已禁用
        AUTH-->>FE: HTTP 200 {code:401, message, data:null}
    else 认证通过
        API->>PERM: 判断 is_superuser 或权限码 ∈ 角色权限并集
        alt 无权
            PERM-->>FE: HTTP 200 {code:403, message:"无权限执行该操作"}
        else 有权
            API->>SVC: 执行业务逻辑
            SVC->>DB: 查询/写入
            SVC-->>FE: HTTP 200 {code:200, message, data}
        end
    end
```

### 2.4 前端架构

| 层 | 目录 | 职责 |
|----|------|------|
| 路由与装配 | `app/src/App.tsx`、`main.tsx` | 路由表、`AuthProvider`、`AuthGuard`、`RequirePermission` 包裹、403 页面注册 |
| 布局 | `app/src/layouts/DashboardLayout.tsx` | 侧边栏菜单（按权限过滤）、系统管理子菜单、顶部面包屑、底部用户下拉与退出 |
| 页面 | `app/src/pages/**` | 登录、工作台、个人资料/设置、Agent/模型/Prompt/知识库/工具、系统管理、对话日志/数据统计（演示） |
| 权限上下文 | `app/src/contexts/AuthContext.tsx` | 登录后拉取 `/users/me`；内存保存 `user` 与 `permissions: Set<string>`；提供 `hasPermission(code?)`、`refresh()` |
| 权限守卫 | `app/src/components/AuthGuard.tsx`、`RequirePermission.tsx`、`pages/Forbidden.tsx` | 登录校验、权限加载态、无权渲染 403 页面 |
| 服务层 | `app/src/services/` | `config.ts`（`USE_MOCK = VITE_USE_MOCK !== 'false'`、`API_BASE`）；`services/api/*` 真实接口；`services/mock/*` Mock 实现；`services/auth.ts` 选择实现 |
| API 客户端 | `app/src/services/api/client.ts` | 注入 Bearer token；统一解析响应体 `code`，处理 401/403/其他错误 |
| 错误提示 | `app/src/components/ApiErrorToast.tsx` | 监听全局 `cg:api-error` 事件，右上角展示错误 4 秒 |
| 权限码常量 | `app/src/services/permissions.ts` | 48 条权限码常量数组，供 Mock 与页面使用 |

前端权限生命周期：登录成功 → `tokenStorage.set(access_token)` → 进入主布局 → `AuthProvider` 调用 `authService.getCurrentUser()` → `/users/me` 返回 `roles` 与 `permissions` → 存入 Context（权限码去重集合）→ 菜单/路由/按钮按 `hasPermission` 渲染。刷新或直达站内 URL 时重复此流程；401 先清除 token 与用户缓存，再跳 `/login`（已在 `/login` 不重复跳转）；普通业务接口 403 仅提示错误、不清除登录态；`/users/me` 返回 401/403 由 `AuthContext.refresh` 按 PRD FR-4.1 清态跳登录。

### 2.5 安全边界与权限体系

```mermaid
flowchart TD
    A[请求进入] --> B{公开接口?}
    B -- 是 --> C[直接执行]
    B -- 否 --> D[get_current_user 认证]
    D -- 失败 --> E[code=401]
    D -- 成功 --> F{仅需登录?}
    F -- 是 --> C
    F -- 否 --> G{is_superuser?}
    G -- 是 --> C
    G -- 否 --> H{权限码 ∈ 角色权限并集?}
    H -- 是 --> C
    H -- 否 --> I[code=403 + 拒绝日志]
```

- 前端隐藏仅是体验手段，后端 `require_permission` 为唯一安全边界。
- 后端每次请求实时查库判定，角色/权限变更下次请求即生效。
- 公开接口固定为 4 条：`GET /health`、`GET/POST /api/v1/captcha`、`POST /api/v1/auth/login`；仅登录接口 1 条：`GET /api/v1/users/me`。

### 2.6 运行时与外部依赖

| 组件 | 用途 | 本地开发默认 |
|------|------|--------------|
| SQLite（aiosqlite） | 全部业务表与 RBAC 数据 | `chenguang.db`（`.gitignore`） |
| fakeredis | 验证码存储（5 分钟 TTL） | 内存实现，接口与 Redis 一致 |
| MinIO | 知识库文档对象存储 | 可选，`docker/docker-compose.yaml` 提供真实服务 |
| Alembic | 表结构迁移 | `bootstrap_db.py` 负责建库/升级 |
| pytest + pytest-asyncio | 后端自动化测试 | `test/` 目录 |

## 三、模块划分与边界

### 3.1 模块清单

| 模块（文件名） | 中文名称 | 代码位置 | 设计计划书 | 权限码数 | 受保护接口数 |
|----------------|----------|----------|------------|----------|--------------|
| architecture | 总体架构 | 全仓库 | `architecture-plan.md` | - | - |
| database | 数据库设计 | `src/modules/*/model.py` | `database-plan.md` | - | - |
| rbac-core | RBAC 授权核心与权限种子 | `src/core/*`、`init_data.py` | `rbac-core-plan.md` | 48（目录定义） | 72（判定覆盖） |
| auth | 认证与会话（含验证码） | `src/modules/auth`、`captcha`、`utils/jwt_utils.py` | `auth-plan.md` | 0（公开） | 0 |
| user | 用户管理 | `src/modules/user` | `user-plan.md` | 4 | 7 |
| role | 角色管理 | `src/modules/role` | `role-plan.md` | 5 | 7 |
| permission | 权限管理 | `src/modules/permission` | `permission-plan.md` | 4 | 6 |
| provider | 模型供应商 | `src/modules/provider` | `provider-plan.md` | 5 | 6 |
| model | 模型管理 | `src/modules/model` | `model-plan.md` | 4 | 5 |
| prompt | Prompt 管理 | `src/modules/prompt` | `prompt-plan.md` | 6 | 8 |
| agent | Agent 管理 | `src/modules/agent` | `agent-plan.md` | 7 | 10 |
| knowledge | 知识库管理 | `src/modules/knowledge` | `knowledge-plan.md` | 7 | 15 |
| tool | 工具管理 | `src/modules/tool` | `tool-plan.md` | 6 | 8 |
| frontend | 前端权限公共模块 | `app/src/**` | `frontend-plan.md` | -（消费 48 条） | - |
| **合计** | | | | **48** | **72** |

> 接口数核对：0 + 7 + 7 + 6 + 6 + 5 + 8 + 10 + 15 + 8 = 72；加 3 条公开 + 1 条仅登录 = 76 条 `/api/v1` 路由。

### 3.2 模块依赖关系

```mermaid
flowchart TD
    FE["frontend（AuthContext / 菜单 / 路由 / 按钮 / API 客户端）"]
    AUTH["auth（登录 / 验证码 / JWT）"]
    CORE["rbac-core（权限目录 / require_permission / 异常 / init_data）"]
    USER["user（用户 / /users/me）"]
    ROLE["role（角色 / 分配权限）"]
    PERM["permission（权限码 CRUD）"]
    BIZ["provider / model / prompt / agent / knowledge / tool"]
    DB[("database（15 张表）")]

    FE --> AUTH
    FE --> USER
    FE --> BIZ
    AUTH --> CORE
    USER --> CORE
    ROLE --> CORE
    PERM --> CORE
    ROLE --> PERM
    USER --> ROLE
    BIZ --> CORE
    AUTH --> DB
    USER --> DB
    ROLE --> DB
    PERM --> DB
    BIZ --> DB
```

### 3.3 实施顺序与里程碑

| 阶段 | 内容 | 对应计划书 | 当前状态（2026-12-17） |
|------|------|------------|------------------------|
| M1 | 权限码目录、认证/授权核心依赖、JWT `auto_error=False`、统一 401/403 错误 | `rbac-core-plan.md` | 已完成（提交 `3581202`） |
| M2 | 权限种子幂等同步、旧通配符清理、权限删除关联清理、演示账号 `operator` | `rbac-core-plan.md`、`permission-plan.md` | 已完成（提交 `bf2d34f`） |
| M3 | `/users/me` 返回角色与生效权限集合（`CurrentUserRead`） | `user-plan.md` | 已完成（提交 `bfd366d`） |
| M4 | 72 条业务接口逐一声明权限码 + 路由覆盖测试 | 各业务模块计划书 | 未完成（路由覆盖测试待编写并随路由改造提交） |
| M5 | 后端集成测试（401/403/超管/并集/实时生效） | `rbac-core-plan.md` | 未完成 |
| M6 | 前端权限基础设施（服务层、AuthContext、守卫、403、错误提示、布局） | `frontend-plan.md` | 未完成 |
| M7 | 各业务页面按钮权限显隐与错误提示补齐 | 各业务模块计划书 | 未完成 |
| M8 | 初始化升级验证、Mock 兼容、全量回归与手工验收 | `rbac-core-plan.md`、`frontend-plan.md` | 未完成 |

## 四、数据库设计总览

详细字段、约束、种子语义见 `docs/design/plans/database-plan.md` 与各模块计划书。全局模型共 15 张表：`users`、`roles`、`permissions`、`user_roles`、`role_permissions`、`model_providers`、`models`、`prompts`、`prompt_versions`、`knowledge_bases`、`documents`、`segments`、`tools`、`agents`、`agent_versions`。

### 4.1 概念模型（全局类图）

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
        +str capabilities
        +int context_length
        +str status
        +decimal input_price
        +decimal output_price
        +str currency
        +bool is_default
        +str description
    }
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
    class KnowledgeBase {
        +int id
        +str name
        +str description
        +str status
        +int document_count
        +int segment_count
    }
    class Document {
        +int id
        +int knowledge_base_id
        +str file_name
        +str file_type
        +str status
        +int segment_count
        +int word_count
    }
    class Segment {
        +int id
        +int knowledge_base_id
        +int document_id
        +int position
        +str content
        +int word_count
        +int token_count
        +int hit_count
    }
    class Tool {
        +int id
        +str name
        +str description
        +str type
        +str status
        +json config
        +json function_definition
    }
    class Agent {
        +int id
        +str name
        +str description
        +str type
        +str status
        +int model_id
        +json config
        +str version
        +str created_by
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

    User "N" --> "M" Role : user_roles
    Role "N" --> "M" Permission : role_permissions
    ModelProvider "1" --> "N" LLMModel : 提供
    LLMModel "0..1" <-- "N" Agent : model_id 引用
    Prompt "1" --> "N" PromptVersion : 版本快照
    KnowledgeBase "1" --> "N" Document : 包含
    Document "1" --> "N" Segment : 切分为
    KnowledgeBase "1" --> "N" Segment : 冗余归属
    Agent "1" --> "N" AgentVersion : 版本快照
```

### 4.2 物理模型（全局 ER 模型）

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : "拥有角色"
    ROLES ||--o{ USER_ROLES : "授予用户"
    ROLES ||--o{ ROLE_PERMISSIONS : "拥有权限"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "授予角色"
    MODEL_PROVIDERS ||--o{ MODELS : "provider_id"
    MODELS |o--o{ AGENTS : "model_id"
    PROMPTS ||--o{ PROMPT_VERSIONS : "prompt_id"
    KNOWLEDGE_BASES ||--o{ DOCUMENTS : "knowledge_base_id"
    DOCUMENTS ||--o{ SEGMENTS : "document_id"
    KNOWLEDGE_BASES ||--o{ SEGMENTS : "knowledge_base_id"
    AGENTS ||--o{ AGENT_VERSIONS : "agent_id"

    USERS {
        bigint id PK
        varchar username UK "50, 索引"
        varchar email UK "100, 索引"
        varchar hashed_password "255"
        boolean is_active "默认 true"
        boolean is_superuser "默认 false"
        datetime last_login "可空"
        datetime created_at
        datetime updated_at
    }
    ROLES {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, 可空"
        datetime created_at
        datetime updated_at
    }
    PERMISSIONS {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, 可空"
        datetime created_at
        datetime updated_at
    }
    USER_ROLES {
        bigint user_id PK,FK
        bigint role_id PK,FK
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK
        bigint permission_id PK,FK
    }
    MODEL_PROVIDERS {
        bigint id PK
        varchar name "100"
        varchar type "50"
        varchar status "50"
        varchar endpoint "500"
        text api_key "可空"
        varchar description "500, 可空"
        datetime created_at
        datetime updated_at
    }
    MODELS {
        bigint id PK
        varchar name "100"
        varchar model_id UK "100"
        bigint provider_id FK
        varchar capabilities "500, 可空"
        integer context_length
        varchar status "50"
        decimal input_price "10,6"
        decimal output_price "10,6"
        varchar currency "10"
        boolean is_default
        text description "可空"
        datetime created_at
        datetime updated_at
    }
    PROMPTS {
        bigint id PK
        varchar name "200"
        varchar description "500, 可空"
        varchar category "50"
        json tags "可空"
        text content
        json variables "可空"
        varchar version "50"
        varchar status "50"
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    PROMPT_VERSIONS {
        bigint id PK
        bigint prompt_id FK
        varchar version "50"
        text content
        varchar changelog "500, 可空"
        boolean is_current
        varchar published_by "100, 可空"
        datetime published_at "可空"
        datetime created_at
        datetime updated_at
    }
    KNOWLEDGE_BASES {
        bigint id PK
        varchar name "200"
        varchar description "500, 可空"
        varchar status "50"
        integer document_count
        integer segment_count
        varchar embedding_model "100"
        varchar chunk_method "20"
        integer chunk_size
        integer chunk_overlap
        varchar retrieval_strategy "20"
        integer top_k
        float similarity_threshold
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    DOCUMENTS {
        bigint id PK
        bigint knowledge_base_id FK
        varchar file_name "500"
        varchar file_type "50"
        varchar file_size "50, 可空"
        varchar minio_path "1000, 可空"
        varchar status "50"
        integer segment_count
        integer word_count
        text error_message "可空"
        varchar uploaded_by "100, 可空"
        datetime processed_at "可空"
        datetime created_at
        datetime updated_at
    }
    SEGMENTS {
        bigint id PK
        bigint knowledge_base_id FK
        bigint document_id FK
        integer position
        text content
        integer word_count
        integer token_count
        integer hit_count
        datetime created_at
        datetime updated_at
    }
    TOOLS {
        bigint id PK
        varchar name UK "200"
        text description "可空"
        varchar type "50"
        varchar status "50"
        json config "可空"
        json function_definition "可空"
        integer call_count_7d
        decimal success_rate "5,2"
        integer avg_latency
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    AGENTS {
        bigint id PK
        varchar name "200"
        text description "可空"
        varchar type "50"
        varchar status "50"
        bigint model_id FK "可空, SET NULL"
        json config "可空"
        decimal success_rate "5,2"
        integer call_count_7d
        varchar version "50"
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    AGENT_VERSIONS {
        bigint id PK
        bigint agent_id FK
        varchar version "50"
        json config "可空"
        varchar changelog "500, 可空"
        boolean is_current
        varchar published_by "100, 可空"
        datetime published_at "可空"
        datetime created_at
        datetime updated_at
    }
```

### 4.3 数据设计要点

- 所有业务表继承 `BaseModel`，统一含 `id`（`BigInteger`，SQLite 变体为 `Integer` 自增主键）、`created_at`、`updated_at`（数据库 `now()` 默认值、更新触发）。
- 关联表 `user_roles`（`user_id, role_id`）与 `role_permissions`（`role_id, permission_id`）采用复合主键防重复。
- 默认 SQLite 未开启 `PRAGMA foreign_keys`，外键 `ondelete` 不生效：删除权限时必须先显式删除 `role_permissions` 关联行；删除角色/用户建议显式清理关联行；删除 Prompt 时需显式清理 `prompt_versions`（当前确定残留）；知识库文档/分段与 Agent 版本依赖 ORM 会话级联（详见 `permission-plan.md`、`role-plan.md`、`user-plan.md`、`prompt-plan.md`、`database-plan.md` 6.3）。
- 不新增表、不改表结构；V2 仅通过 `init_data.py` 同步权限/角色/演示账号数据。

## 五、UI 设计总览

### 5.1 设计依据

- 设计原则与体验约束：`docs/design/ui/ChenguangAgentDesign.md`（辨识性、可用性、一致性；WCAG AA 对比度、`prefers-reduced-motion`、语义化标签）。
- 现有静态原型：`docs/ui/v1_dashboard.html` ~ `docs/ui/v9_system.html` 与 `docs/ui/ChenguangAgentPrototype.json`，技术形态为单文件 HTML + 内嵌 CSS + 原生 JavaScript，使用侧边栏 240px、顶栏 56px、内容区 24px padding，主色变量 `--sidebar-dark #0F172A`、`--accent #2563EB`、`--danger #EF4444` 等。
- 实际前端实现：`app/src/`（React + Tailwind + shadcn/ui），原型用于评审与视觉/交互对齐。

### 5.2 页面与原型清单

| 路由 | 页面 | 所需权限 | 现有/计划原型 |
|------|------|----------|----------------|
| `/login` | 登录页 | 公开 | 计划新增 `docs/ui/v0_login.html` |
| `/` | 工作台 | 仅登录 | `docs/ui/v1_dashboard.html` |
| `/agents`、`/agents/create`、`/agents/:id`、`/agents/:id/edit`、`/agents/:id/test`、`/agents/:id/versions`、`/agents/:id/monitor` | Agent 管理 | `agent:list` / `agent:create` / `agent:update` | `docs/ui/v2_agents.html` |
| `/models`、`/models/create`、`/models/:id/edit`、`/models/:id/test`、`/models/providers` | 模型管理、供应商管理 | `model:list` / `model:create` / `model:update`；供应商页 `provider:list` | `docs/ui/v3_models.html` |
| `/prompts`、`/prompts/create`、`/prompts/:id/edit`、`/prompts/:id/versions` | Prompt 管理 | `prompt:list` / `prompt:create` / `prompt:update` | `docs/ui/v4_prompts.html` |
| `/knowledge`、`/knowledge/create`、`/knowledge/:id`、`/knowledge/:id/documents`、`/knowledge/:id/segments`、`/knowledge/:id/test` | 知识库管理 | `knowledge:list` / `knowledge:create` / `knowledge:test` | `docs/ui/v5_kb.html` |
| `/tools`、`/tools/create`、`/tools/:id` | 工具管理 | `tool:list` / `tool:create` | `docs/ui/v6_tools.html` |
| `/conversations`、`/conversations/:id` | 对话日志 | 仅登录（后端未实现） | `docs/ui/v7_conversations.html` |
| `/analytics`、`/analytics/costs`、`/analytics/evaluation` | 数据统计 | 仅登录（后端未实现） | `docs/ui/v8_analytics.html` |
| `/system/users`、`/system/roles`、`/system/permissions`、`/system/api-keys`、`/system/audit`、`/system/alerts`、`/system/settings` | 系统管理 | `user:list` / `role:list` / `permission:list`；其余仅登录 | `docs/ui/v9_system.html` |
| `/403` | 无权限页面 | 仅登录 | 计划新增 `docs/ui/v10_403.html` |
| `/profile`、`/settings` | 个人资料、设置 | 仅登录 | 无独立原型 |

### 5.3 全局 UI 交互规范（V2 新增/调整）

1. **菜单过滤**：`DashboardLayout` 的 `menuItems` 与 `systemMenuItems` 增加 `permission` 字段；渲染前按 `hasPermission` 过滤；系统管理子菜单无可见项时整块不渲染。面包屑仍使用全量菜单配置，不受过滤影响。
2. **路由守卫**：`AuthGuard` 处理未登录跳 `/login`；`RequirePermission` 处理权限加载态（显示「加载中...」）、加载失败态（错误提示 + 重试按钮）、无权态（渲染 `Forbidden` 403 页面，不跳回首页）。
3. **按钮显隐**：页面内写操作/专项操作入口无权限时不渲染（不是禁用）；列表行内图标按钮逐个判断；弹窗确认按钮随入口隐藏即可。
4. **403 页面**：居中卡片，文案「403 无权限访问」/「您没有权限访问此页面」，提供「返回首页」按钮回到 `/`；不展示任何受保护数据。
5. **错误提示**：`apiClient` 对 401/403/HTTP 非 2xx/其他非 200 业务码派发 `cg:api-error` 事件；`ApiErrorToast` 在页面右上角固定展示 4 秒；各页面写操作失败同时保留页面级可见错误提示，不得仅 `console.error`。
6. **加载态**：权限集合加载完成前不渲染受保护页面内容，避免无权内容闪现。
7. **401 处理**：先清除 `access_token` 与 `localStorage.user`，仅当前路径不是 `/login` 时跳转 `/login`；普通业务接口 403 不清除登录态；`/users/me` 返回 401/403 按 PRD FR-4.1 清态跳登录。
8. **Mock 模式**：`VITE_USE_MOCK !== 'false'` 时启用；Mock 登录用户默认拥有全部 48 条权限码，全部菜单与按钮可见，行为与 V1 一致。

### 5.4 静态原型交付规格

- 技术约束：单文件 HTML + 内嵌 CSS + 原生 JavaScript，无构建工具、无外部依赖；可直接双击打开演示。
- 每个原型页需覆盖三种角色态演示：管理员（全部可见）、运营人员（只读，写操作按钮隐藏）、无权限用户（菜单隐藏 + 直接访问显示 403）；可在页面右上角增加角色切换下拉以便评审。
- 视觉变量沿用现有 `docs/ui/*.html` 的 `:root` 变量；交互包含菜单悬停/选中、行 hover、删除二次确认弹窗、保存/取消、错误 toast。
- 原型文件与路由/页面一一对应，新增 `/login`、`/403` 两个原型；其他原型在原文件上补充权限态与 403 说明（不改动既有布局结构）。

## 六、接口与权限总览

| 资源 | 权限码 | 权限码数 | 受保护接口数 |
|------|--------|----------|--------------|
| user | `user:list`、`user:create`、`user:update`、`user:delete` | 4 | 7 |
| role | `role:list`、`role:create`、`role:update`、`role:delete`、`role:assign` | 5 | 7 |
| permission | `permission:list`、`permission:create`、`permission:update`、`permission:delete` | 4 | 6 |
| provider | `provider:list`、`provider:create`、`provider:update`、`provider:delete`、`provider:test` | 5 | 6 |
| model | `model:list`、`model:create`、`model:update`、`model:delete` | 4 | 5 |
| prompt | `prompt:list`、`prompt:create`、`prompt:update`、`prompt:delete`、`prompt:publish`、`prompt:rollback` | 6 | 8 |
| agent | `agent:list`、`agent:create`、`agent:update`、`agent:delete`、`agent:status`、`agent:publish`、`agent:rollback` | 7 | 10 |
| knowledge | `knowledge:list`、`knowledge:create`、`knowledge:update`、`knowledge:delete`、`knowledge:upload`、`knowledge:retry`、`knowledge:test` | 7 | 15 |
| tool | `tool:list`、`tool:create`、`tool:update`、`tool:delete`、`tool:status`、`tool:test` | 6 | 8 |
| **合计** | | **48** | **72** |

- 内置角色默认权限：`admin` 角色全部 48 条；`operator` 角色仅 9 条只读（各资源 `:list`）。
- `admin` 用户 `is_superuser=true` 始终放行；演示账号 `operator/123456` 用于只读验收。

## 七、全局实施任务

- [ ] **Task 1：后端接口权限声明全覆盖（M4）**
  - 文件：`src/modules/{user,role,permission,provider,model,prompt,agent,knowledge,tool}/api.py`、`test/test_rbac_routes.py`。
  - 产出：72 条受保护接口逐个声明 `Depends(require_permission("<code>"))`；`/users/me` 保持仅 `get_current_user`；`POST /knowledge-bases/{kb_id}/documents` 由仅登录升级为 `knowledge:upload`。
  - 验证：`pytest test/test_rbac_routes.py` 全绿（含路径/方法/权限码映射与无未保护路由断言）。
  - 依据：各业务模块计划书第五章。

- [ ] **Task 2：后端 API 集成测试（M5）**
  - 文件：`test/test_rbac_api.py`。
  - 产出：覆盖 AC-A1~A5、AC-B1~B10（含 AC-B5 自定义角色单权限）；AC-B11 由路由覆盖测试覆盖；使用内存 SQLite + 依赖覆盖。
  - 验证：`pytest test/test_rbac_api.py` 全绿。
  - 依据：`rbac-core-plan.md`。

- [ ] **Task 3：前端权限基础设施（M6）**
  - 文件：`app/src/services/permissions.ts`、`services/api/auth.ts`、`services/mock/auth.ts`、`services/auth.ts`、`services/api/client.ts`、`contexts/AuthContext.tsx`、`components/RequirePermission.tsx`、`components/ApiErrorToast.tsx`、`pages/Forbidden.tsx`、`App.tsx`、`layouts/DashboardLayout.tsx`。
  - 产出：`CurrentUser` 类型与双侧 `getCurrentUser`；`AuthContext`（`user`、`permissions`、`loading`、`error`、`hasPermission`、`refresh`）；全局 401/403 处理；403 页面与路由；菜单过滤。
  - 验证：`npm run lint` 新增/改动文件无新增 error；`npm run build` 无新增 `error TS`；手工验证 AC-A6/A7、AC-C1/C2/C7/C8/C9/C10。
  - 依据：`frontend-plan.md`。

- [ ] **Task 4：各业务页面按钮权限显隐与错误提示（M7）**
  - 文件：Agent/模型/Prompt/知识库/工具/系统管理页面组件（见各模块计划书第六章）。
  - 产出：按 PRD FR-4.4 映射表包裹操作按钮；写操作失败展示可见错误提示。
  - 验证：逐页面按各模块计划书验收标准手工核对；`npm run lint`、`npm run build` 无新增问题。
  - 依据：各业务模块计划书。

- [ ] **Task 5：初始化升级与全量回归（M8）**
  - 文件：无新增（只验证；缺陷回到对应模块修复）。
  - 产出：全新库与 V1 存量库执行 `python init_data.py` 两次的幂等验证；`pytest` 全量（允许既有 2 条失败：`test_jwt.py::test_my_token`、`test_file_uploader.py::test_upload`，不得新增）；前端 Mock 与真实模式回归。
  - 验证：AC-D1~D6、AC-C9/C10、原业务流程回归。
  - 依据：`rbac-core-plan.md`。

## 八、验收总表

| 类别 | 编号 | 归属模块计划书 |
|------|------|----------------|
| 认证 | AC-A1 ~ AC-A7 | `auth-plan.md`、`rbac-core-plan.md`、`frontend-plan.md` |
| 授权（后端） | AC-B1 ~ AC-B11 | `rbac-core-plan.md`、`user-plan.md`、各业务模块计划书 |
| 前端权限控制 | AC-C1 ~ AC-C10 | `frontend-plan.md`、各业务模块计划书 |
| 权限数据初始化 | AC-D1 ~ AC-D6 | `rbac-core-plan.md`、`permission-plan.md`、`database-plan.md` |

## 九、风险、假设与决策

| 编号 | 内容 | 应对 |
|------|------|------|
| A1 | 权限码在 PRD、后端目录、前端页面三处出现，存在不一致风险 | 以后端 `src/core/permissions.py` 与 PRD FR-3.2 为唯一来源；路由覆盖测试 + 前端逐页面核对；后续新增接口必须同步登记。 |
| A2 | 默认 SQLite 未启用 `PRAGMA foreign_keys`，`ondelete` 不生效 | 删除操作由服务层显式删除关联行；AC-D2/D6 验证权限删除无残留；角色/用户删除同理（详见对应模块计划书风险项）。 |
| A3 | 部分页面依赖其他资源读权限（分配角色弹窗需 `role:list`、`user:list`；分配权限需 `permission:list`；模型创建需 `provider:list`） | 属于权限组合约束，PRD 已记录，不改变接口权限码设计。 |
| A4 | 未实现后端模块（工作台、对话日志、数据统计、API 密钥、审计、告警、系统配置）仅要求登录 | 不定义权限码，不涉及后端越权；后端落地时再纳入。 |
| A5 | 现有前端存在既有 TS 错误与 lint 问题 | 以基线对比为准：新增文件零问题，改动文件不新增问题。 |
| A6 | 本版本无 token 刷新与吊销，token 30 分钟有效 | 接受；过期后前端统一引导重新登录。 |

## 十、文档索引

| 计划书 | 说明 |
|--------|------|
| `architecture-plan.md` | 本文件：总体架构、模块边界、全局数据模型、UI 总览、实施顺序 |
| `database-plan.md` | 数据库设计：概念模型（类图）+ 物理模型（ER）+ 15 张表数据字典、约束与种子语义 |
| `rbac-core-plan.md` | 权限码目录、`require_permission`、统一错误码、`init_data.py` 幂等同步、测试 |
| `auth-plan.md` | 验证码、登录、JWT、401 统一处理、登录页原型 |
| `user-plan.md` | 用户管理接口权限、`/users/me` 扩展、用户管理页按钮权限 |
| `role-plan.md` | 角色管理接口权限、分配权限弹窗与依赖约束 |
| `permission-plan.md` | 权限管理接口权限、删除关联清理、权限管理页 |
| `provider-plan.md` | 供应商接口权限、供应商管理页 |
| `model-plan.md` | 模型接口权限、模型管理页及各路由权限 |
| `prompt-plan.md` | Prompt 接口权限、版本发布/回滚按钮权限 |
| `agent-plan.md` | Agent 接口权限、启停/版本/回滚按钮权限 |
| `knowledge-plan.md` | 知识库 15 个接口权限、上传/重试/检索测试/分段按钮权限 |
| `tool-plan.md` | 工具接口权限、启停/测试按钮权限 |
| `frontend-plan.md` | 前端权限公共基础设施：AuthContext、守卫、403、菜单、API 客户端、Mock |
