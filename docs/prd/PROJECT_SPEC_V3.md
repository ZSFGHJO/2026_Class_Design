# 辰光Agent平台 — 产品需求文档（PRD）全量版 V3

| 项目 | 内容 |
|------|------|
| 文档名称 | 辰光Agent平台 PRD 全量版 — V3 |
| 文档版本 | V3.0 |
| 编写日期 | 2026-12-18 |
| 文档状态 | 评审通过（V3.0） |
| 文档性质 | **全量 PRD**（整合 V1 项目说明书 + V2 RBAC 增量 PRD，替代前两者作为单一需求基线） |
| 整合来源 | `docs/PROJECT_SPEC.md`（V1 项目说明书，含产品概述/架构/数据模型/业务模块）；`docs/prd/PROJECT_SPEC_V2.md`（V2 RBAC 权限管理 PRD） |
| 目标版本 | V3（本版本） |
| 后续版本 | V4：智能助手（需求另行对齐） |

---

## 一、文档说明

### 1.1 文档目的

本文档是辰光Agent平台的**全量产品需求文档（PRD）**，是产品研发与验收的单一需求基线。它整合了此前分散在两份文档中的需求信息：

| 来源文档 | 性质 | 贡献内容 |
|---------|------|---------|
| `docs/PROJECT_SPEC.md`（V1） | 项目说明书 | 产品概述、技术架构、业务模块（Agent/模型/Prompt/知识库/工具/对话日志/数据统计/系统管理）、数据模型、环境搭建、设计文档索引 |
| `docs/prd/PROJECT_SPEC_V2.md`（V2） | 增量 PRD | RBAC 权限管理完整需求：认证闭环、接口级授权、权限码体系、前端菜单/路由/按钮级控制、权限数据初始化与存量升级 |

> 说明：V1 中的目录结构树、依赖清单、开发步骤（新增模块/页面标准步骤）等偏工程手册性质的内容，未在本文档中重复收录，以 `CLAUDE.md`、`AGENTS.md` 与 `app/docs/00-架构总览.md` 为准；本文档聚焦产品需求与需求相关约束。

### 1.2 与前版本文档的关系

- 本文档 **V3.0** 是**全量整合版**，同时吸收 V1 的产品/架构内容与 V2 的 RBAC 需求内容，并保持两者语义一致。
- **冲突处理**：V1 成文较早，其中部分描述已过时（例如 V1 称 Agent/模型/Prompt/知识库/工具后端"待实现"、数据库默认 MySQL/Redis、旧接口规范中 `code: 0` 表示成功）。凡 V1 与 V2/当前代码实现不一致处，**以本文档 §2.3、§6.5、§7、§8 为准**（后端已注册 Agent/模型/供应商/Prompt/知识库/工具等路由，本地默认 SQLite + fakeredis，成功业务码为 `200`）。
- **术语统一**：本文中 FR-1~FR-4、§5.2、§5.3 等处的"本版本/本版本不做"沿用了 V2 RBAC 需求版本（即当前已实现基线）的产品口径；V3 为文档整合基线版本，**不新增功能**。如有歧义，指"当前已实现并纳入本基线的 RBAC 需求版本"。
- **时态说明**：FR-1~FR-4、§7.2、§7.4 等章节保留 V2 需求原文，其中"现有/当前/实现时需"等表述指 **V2 实施前**的状态；这些需求在 V2 中已落地（例如 `knowledge:upload` 校验、`auto_error=False`、前端统一错误提示、`AuthGuard`/权限守卫等已实现），阅读时以"已实现基线"理解即可。
- V2 中关于 RBAC 的**功能需求（FR-1~FR-4）、权限码清单（48 条）、验收标准（AC-A~AC-D）、实现约束、风险项**，在本版本中**保留并补充澄清**（章节编号与交叉引用已调整，部分条款补充了边界说明，需求语义不变），作为 RBAC 模块的权威定义。§10.5 的 AC-E1/AC-E2 为 V3 整合时新增的业务回归验收项，用于确认既有业务功能在 RBAC 生效后行为不变。
- V2 中标注的"后续版本 V3：智能助手"，在本整合版中顺延为 **V4：智能助手**，仅作占位登记，不展开需求（见 §5.4）。
- 本文档定稿后，V1 与 V2 的历史版本仅作参考，需求以本文档为准。

### 1.3 整合背景摘要

V1 阶段建成了可运行的前后端平台，但 RBAC 只落地了**认证**（"你是谁"），没有落地**授权**（"你能做什么"）：绝大多数业务接口不登录、不带权限即可调用，前端菜单与按钮对所有登录用户一视同仁。V2 阶段补齐了这一闭环——所有非公开接口强制认证并声明权限码，后端基于"用户 → 角色 → 权限"实时判定（超级管理员放行、多角色取并集），前端按权限隐藏菜单/拦截路由/隐藏按钮并统一处理 401/403；权限数据由 `init_data.py` 幂等初始化，存量库可重复执行升级。本文档将该闭环与 V1 的产品能力和架构统一为一份全量基线。

### 1.4 阅读指南

| 读者 | 建议阅读章节 |
|------|------------|
| 产品/项目负责人 | 一、二、四、五、九、十、十一 |
| 后端工程师 | 三、五、六（FR-1~FR-3、6.5）、七、八、十二（附录A/B） |
| 前端工程师 | 三、五、六（FR-1、FR-4、6.5）、七、八、十二（附录A） |
| 测试/验收人员 | 五、六、十 |

---

## 二、产品概述

### 2.1 产品定位

辰光Agent平台是一个**企业级 AI Agent 管理平台**，提供 Agent 全生命周期管理、知识库（RAG）管理、Prompt 工程、模型管理、工具编排、对话日志分析、数据统计等能力，并内置完整的用户/角色/权限（RBAC）安全体系。

### 2.2 核心能力

| 能力域 | 说明 |
|--------|------|
| Agent 全生命周期管理 | Agent 的创建、编辑、删除、启停、版本管理、发布、回滚、测试、监控 |
| 模型与供应商管理 | 模型 CRUD、模型供应商（Provider）管理、连接测试、模型测试 |
| Prompt 工程 | Prompt CRUD、变量管理、版本管理、发布、回滚 |
| 知识库（RAG）管理 | 知识库 CRUD、文档上传/处理、分段管理、检索测试、文档重试 |
| 工具编排 | 工具注册/CRUD、启用/禁用、测试 |
| 对话日志 | 对话列表/详情、链路追踪（Trace）、标注（后端待实现，见 §5.3/§6.5.6） |
| 数据统计 | 用量统计、费用分析、效果评估（后端待实现，见 §6.5.7） |
| 系统管理 | 用户/角色/权限管理、API 密钥、审计日志、告警规则、系统配置 |
| 安全（RBAC） | 认证（登录/JWT）、接口级授权、前端菜单/路由/按钮级权限控制 |

### 2.3 技术架构概览

项目采用**前后端分离**架构：

| 层 | 技术栈 | 说明 |
|----|--------|------|
| 后端 | Python 3.13 + FastAPI（异步） | 位于根目录 `src/`，路由统一挂载 `/api/v1` 前缀 |
| 前端 | React 19 + TypeScript + Vite | 位于 `app/`，React Router v7、Shadcn UI（Radix）、Tailwind CSS v4 |
| 数据库 | SQLite（本地默认） / MySQL（可选） | SQLAlchemy 2.0 异步 ORM |
| 缓存 | fakeredis（本地默认） / Redis（可选） | 验证码等存储 |
| 对象存储 | MinIO（可选） | 知识库文档存储 |
| 数据库迁移 | Alembic | 表结构版本管理 |

> 本地开发免 Docker：`config.py:DATABASE_URL` 硬编码 `sqlite+aiosqlite:///./chenguang.db`，缓存用 fakeredis（内存实现，接口与 Redis 一致）；`docker/docker-compose.yaml` 仅提供可选的 MySQL/Redis/MinIO 真实服务。

### 2.4 版本演进与当前状态

| 版本 | 阶段 | 主要内容 |
|------|------|---------|
| V1 | 已完成 | 可运行的前后端平台：登录（验证码+密码+JWT）、用户/角色/权限三张 RBAC 基础数据表及 CRUD、各业务模块（Agent/模型/Prompt/知识库/工具）的 CRUD 与版本管理、前端全部页面 UI 与 Mock 数据 |
| V2 | 已完成 | RBAC 权限管理完整闭环：认证覆盖全量接口、接口级授权、权限码体系（48 条）、前端菜单/路由/按钮级控制、权限数据初始化与存量升级 |
| V3（本版本） | 全量基线 | 整合 V1 + V2，形成单一全量需求文档 |
| V4 | 规划 | 智能助手（需求另行对齐） |

---

## 三、术语与定义

| 术语 | 说明 |
|------|------|
| RBAC | 基于角色的访问控制（Role-Based Access Control）。用户不直接拥有权限，而是通过角色间接获得权限。 |
| 认证（Authentication） | 确认访问者身份的过程，本系统即"登录"：校验验证码、用户名、密码，成功后签发 JWT。 |
| 授权（Authorization） | 判断已认证用户是否有权执行某个操作的过程，本版本为"接口级"授权。 |
| 权限码（Permission Code） | 标识一项操作权限的字符串，格式 `资源:操作`，例如 `agent:create`、`knowledge:delete`。 |
| 超级管理员 | `users.is_superuser = true` 的用户，不受权限码限制，拥有全部权限。 |
| 生效权限集合 | 用户所有角色所拥有权限码的并集；超级管理员的生效权限集合为系统全部权限码。 |
| 接口级授权 | 权限判断粒度为一个 API 接口：接口声明所需权限码，用户不具备即拒绝。 |
| 数据级授权 | 在接口级之上进一步按数据归属过滤（如"只能看自己创建的 Agent"）。**本版本不做**。 |
| Mock 模式 | 前端 `VITE_USE_MOCK` 未显式设为 `'false'` 时启用的前端数据模拟模式，不请求真实后端。 |
| JWT | JSON Web Token，本系统采用 HS256，有效期 30 分钟。 |

---

## 四、角色与典型用户

| 角色 | 来源 | 说明 |
|------|------|------|
| 系统管理员 | 内置账号 `admin`（`is_superuser=true`），绑定内置角色 `admin` | 拥有全部接口权限，可管理用户、角色、权限及全部业务资源。 |
| 运营人员 | 演示账号 `operator`（由 `init_data.py` 创建，`is_superuser=false`，密码 `123456`），绑定内置角色 `operator` | 默认只读：可查看各业务模块列表与详情，不能创建/修改/删除/发布/测试等。 |
| 自定义角色 | 管理员在「角色管理」页创建并分配权限 | 权限集合由管理员配置，立即对绑定该角色的用户生效。 |
| 未登录访客 | 无 token | 仅能访问登录页、验证码接口与健康检查接口。 |

---

## 五、需求范围

### 5.1 功能范围总览

| 模块 | 核心功能 | 后端接口 | 主要权限码 |
|------|---------|---------|-----------|
| 认证 | 验证码、登录、JWT 会话 | `/auth/login`、`/captcha` | 公开/仅登录 |
| 用户管理 | 用户 CRUD、搜索、分配角色 | `/users` | `user:*` |
| 角色管理 | 角色 CRUD、搜索、分配权限 | `/roles` | `role:*` |
| 权限管理 | 权限 CRUD、搜索 | `/permissions` | `permission:*` |
| 模型供应商 | 供应商 CRUD、连接测试 | `/providers` | `provider:*` |
| 模型管理 | 模型 CRUD | `/models` | `model:*` |
| Prompt 管理 | Prompt CRUD、版本、发布、回滚 | `/prompts` | `prompt:*` |
| Agent 管理 | Agent CRUD、版本、启停、发布、回滚 | `/agents` | `agent:*` |
| 知识库管理 | 知识库 CRUD、文档上传/分段、检索测试、重试 | `/knowledge-bases` | `knowledge:*` |
| 工具管理 | 工具 CRUD、启停、测试 | `/tools` | `tool:*` |
| 对话日志 | 对话列表/详情、链路追踪 | 后端待实现 | 仅登录（占位） |
| 数据统计 | 用量、费用、效果评估 | 后端待实现 | 仅登录（占位） |
| 系统管理扩展 | API 密钥、审计、告警、系统配置 | 后端待实现 | 仅登录（占位） |

### 5.2 本版本范围（已完成）

- **产品与业务模块**（源自 V1，均已实现）：Agent/模型/Prompt/知识库/工具各模块的 CRUD、分页等业务能力（Agent、Prompt 支持版本管理；知识库支持文档上传与检索测试）；用户/角色/权限基础 CRUD；前端全部页面 UI 与 Mock 数据。
- **认证**（源自 V2）：登录流程沿用现有实现，补齐未认证错误的统一处理与前端 401 引导；扩展当前用户信息接口返回角色与生效权限集合。
- **授权**（源自 V2）：后端统一权限校验机制；全量业务接口声明权限编码；超级管理员放行；多角色并集；无权限返回 `code=403`。
- **权限码体系**（源自 V2）：统一 `资源:操作` 命名，废弃通配符写法，给出完整权限码清单与"接口 ↔ 权限码"映射（见 §6.3 / 附录A）。
- **权限数据**（源自 V2）：`init_data.py` 全量幂等初始化权限码、内置角色权限；已有数据库可重复执行初始化完成升级。
- **前端权限控制**（源自 V2）：登录后拉取当前用户权限集合；侧边栏菜单按权限显隐；路由守卫升级为"登录 + 权限"并新增 403 页面；页面操作按钮按权限显隐；API 客户端统一处理 `code=401/403`。
- **Mock 模式兼容**（源自 V2）：Mock 登录用户默认拥有全部权限码，现有 Mock 页面行为不变。

### 5.3 本版本不做（非目标 / Out of Scope）

- **智能助手**：规划在 V4 版本实现，本版本仅登记为后续规划，不展开需求、不做设计、不开发。
- 数据级权限（行级/归属过滤，如"仅本人创建的 Agent"）。
- 字段级权限、接口参数级权限。
- 权限继承、角色层级、组织/部门/租户隔离。
- 刷新 token（refresh token）、服务端 token 吊销/黑名单、单点登录（SSO/LDAP）、第三方登录。
- API Key 鉴权（`/system/api-keys` 页面仍为前端演示页）。
- "后端尚未实现的模块"对应的页面（对话日志、数据统计、API 密钥、审计日志、告警规则、系统配置、工作台，见 §5.1 与 §6.5.6~§6.5.8）：这些模块目前没有后端路由，前端在非 Mock 模式下请求对应地址会失败，不涉及后端越权。本版本中这些页面**仅要求登录**即可访问，待其后端落地时再纳入权限码。
- 权限管理页面的功能重构（保留现有用户/角色/权限 CRUD 页面与交互）。
- 字段级审计日志、登录失败次数限制、密码策略升级。
- 知识库「重新索引」独立操作（V1 待实现清单中提及）未单独纳入本基线，文档处理失败后的恢复沿用 `knowledge:retry`（重试文档处理）。
- V1 中列出的前端待完善项（React Hook Form + Zod 表单校验、Recharts 图表集成）、Prompt 测试、工具调用日志等，未纳入本基线范围，留待后续版本按需规划。

### 5.4 后续版本规划

- **V4：智能助手**。本版本只占位，详细需求、范围与验收标准在 V4 单独对齐。

---

## 六、功能需求

> 说明：§6.1~§6.4 为 RBAC 安全体系需求（源自 V2，保留并补充澄清）；§6.5 为各业务模块功能需求（源自 V1，结合接口清单与数据模型整理）。

### 6.1 认证（登录与会话）— FR-1

#### FR-1.1 登录流程（沿用 V1，不改变对外契约）

1. 前端先调用 `GET /api/v1/captcha` 获取验证码（`key` + base64 图片，Redis 存储 5 分钟过期）。
2. 前端提交 `POST /api/v1/auth/login`，请求体 `{username, password, captcha_key, captcha_code}`。
3. 后端依次校验：验证码 → 用户是否存在 → 账号是否启用 → 密码（bcrypt）。
4. 校验通过后更新 `last_login`，签发 JWT（HS256，有效期 30 分钟，payload 含 `sub`、`username`、`email`），返回 `{access_token, token_type}`。
5. 失败时返回现有业务错误码：验证码不存在或已过期 `10001`、验证码错误 `10002`、用户不存在 `10002`、密码错误 `10003`、用户已被禁用 `10004`。（沿用 V1 实现，本版本不调整；`10002` 在验证码错误与用户不存在两个场景复用。）

#### FR-1.2 接口认证规则

- 除 FR-1.3 列出的公开接口外，所有 `/api/v1/**` 接口必须携带请求头 `Authorization: Bearer <token>`。
- 以下情况一律视为未认证，返回 `code=401`：
  - 未携带 token；
  - token 缺失、格式错误、签名非法、已过期；
  - token 中 `sub` 对应用户不存在；
  - 用户 `is_active = false`。
- 未认证提示信息：`未登录或 token 已过期`（用户不存在时 `用户不存在`，禁用时 `账号已被禁用`）。
- 认证校验先于权限校验：未登录用户访问需要权限的接口，返回 401 而非 403。

#### FR-1.3 公开接口清单（无需 token）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/api/v1/captcha` | 获取验证码 |
| POST | `/api/v1/captcha` | 校验验证码 |
| POST | `/api/v1/auth/login` | 用户登录 |

#### FR-1.4 仅需登录、不需要权限码的接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/users/me` | 获取当前登录用户信息、角色及生效权限集合（见 FR-2.7） |

前端 `profile`、`settings` 页面为纯前端页面，仅要求登录。

#### FR-1.5 会话失效的前端处理

- 任意接口返回业务码 `401`（或 HTTP 状态码 401）时：清除本地 token 与缓存的用户/权限信息，跳转到 `/login`。
- 登录页在已登录状态下访问时仍直接跳转首页（沿用 V1）。
- 登录成功后跳转首页；不要求回跳登录前的页面。

#### FR-1.6 退出登录

- 退出登录在前端完成：清除 token 与缓存的用户/权限信息，跳转 `/login`。
- 本版本不新增服务端登出接口，不做 token 黑名单；已签发 token 在 30 分钟有效期内仍可使用，过期后自然失效。

---

### 6.2 授权（接口级）— FR-2

#### FR-2.1 权限模型

沿用现有数据模型，不做表结构变更：

```
users ──M:N──> roles ──M:N──> permissions
      (user_roles)     (role_permissions)
```

- 用户的有效权限集合 = 该用户所有关联角色所拥有权限码的并集。
- 新增角色、给角色分配权限、给用户分配角色后，**下一次请求即生效**，不需要用户重新登录（后端每次请求实时判定，本版本不引入权限缓存）。

#### FR-2.2 接口授权规则

- 每个业务接口必须声明**恰好一个**所需权限码（只读类接口可多个共用同一个 `资源:list` 权限码，见 FR-3.2）。
- 判定顺序与规则：
  1. 先完成认证（FR-1.2），未通过返回 `code=401`；
  2. 若用户 `is_superuser = true`，直接放行；
  3. 否则若接口声明的权限码属于该用户的生效权限集合，放行；
  4. 否则拒绝，返回 `code=403`，提示信息 `无权限执行该操作`。
- 后端采用统一依赖（如 `require_permission("<权限码>")`）在路由/接口上声明权限，不允许在业务代码里自行散落判断。
- **默认保护原则**：除 FR-1.3 公开接口和 FR-1.4 仅登录接口外，所有已注册路由都必须声明权限码。验收时逐路由核对，确保不存在遗留的"无任何保护"接口。
- 已存在的 `POST /api/v1/knowledge-bases/{kb_id}/documents` 当前仅校验登录，本版本改为校验权限码 `knowledge:upload`（仍需要登录）。

#### FR-2.3 超级管理员

- `is_superuser = true` 的用户对所有需要权限的接口直接放行，无需绑定任何角色。
- 为便于前端统一处理，`GET /api/v1/users/me` 对超级管理员返回的 `permissions` 为数据库中当前全部权限码的列表。

#### FR-2.4 多角色与权限变更

- 一个用户可绑定多个角色，权限取并集；任一角色拥有该权限码即视为有权限。
- 管理员修改某角色的权限集合，或调整用户的角色后，绑定该角色的用户下一次请求即按新权限判定。
- 删除权限码时必须同时清理 `role_permissions` 关联行并删除权限记录：默认数据库为 SQLite 且当前未开启 `PRAGMA foreign_keys`，**不能依赖外键级联**；应在服务层先显式删除关联行（或开启外键约束后再删除）。持有该权限的用户立即失去对相应接口的访问。

#### FR-2.5 错误码与响应格式

继续遵循项目统一响应信封，HTTP 状态码保持 200，业务结果通过 `code` 区分：

```json
{ "code": 403, "message": "无权限执行该操作", "data": null }
```

| 业务码 | 含义 | 典型场景 |
|--------|------|---------|
| 200 | 成功 | - |
| 401 | 未认证 | 未携带 token、token 非法/过期、用户不存在、账号被禁用 |
| 403 | 无权限 | 已登录但生效权限集合中不包含接口所需权限码 |

- 既有登录业务错误码（10001~10004）及模块业务错误码保持不变。
- 前端必须依据响应体中的 `code` 而不是 HTTP 状态码判断 401/403；同时兼容后端/代理返回 HTTP 状态码 401 或 403 的情况。

#### FR-2.6 授权日志（可选、低成本）

- 权限拒绝时使用现有 loguru 日志记录：至少包含用户 id 与所需权限码（建议同时记录请求方法、路径；当前实现记录"用户 {id} 缺少权限 {code}，拒绝访问"）。不新增独立的授权日志表或查询页面。

#### FR-2.7 当前用户信息接口扩展

`GET /api/v1/users/me` 返回结构扩展为（保留原有字段，新增字段向下兼容）：

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 1,
    "username": "admin",
    "email": "admin@example.com",
    "is_active": true,
    "is_superuser": true,
    "roles": [
      { "id": 1, "code": "admin", "name": "管理员" }
    ],
    "permissions": ["agent:list", "agent:create", "..."]
  }
}
```

- `permissions` 为去重后的权限码字符串数组；超级管理员返回全部权限码。
- 该接口是前端权限的唯一数据来源，需要登录但不需要权限码。

---

### 6.3 权限码体系 — FR-3

#### FR-3.1 命名规范

- 格式：`<资源>:<操作>`，全小写英文；资源为模块名（`user`、`role`、`permission`、`provider`、`model`、`prompt`、`agent`、`knowledge`、`tool`）；操作为动词或动宾短语（`list`、`create`、`update`、`delete`、`publish`、`rollback`、`assign`、`status`、`test`、`upload`、`retry`）。
- **废弃通配符写法**（`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`），全部改为逐条权限码。
- 同一资源的只读接口（列表、详情、分页搜索、版本列表、文档列表、分段列表等）共用一个 `<资源>:list` 权限码。
- 同一类状态切换接口共用一个权限码（如 Agent 启动/停止共用 `agent:status`，工具启用/禁用共用 `tool:status`）。
- 权限码在数据库 `permissions.code` 中唯一。

#### FR-3.2 权限码清单与接口映射

以下清单为本版本权限码的**唯一定义**（共 48 条），后端种子数据、后端接口声明、前端菜单/路由/按钮绑定均以此为准。各模块接口映射见下表，权限码速查见 **附录A**，数量汇总见下表末尾：

**用户管理（`/api/v1/users`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `user:list` | 查看用户 | `GET /users/search`、`GET /users/{user_id}`、`GET /users`、`GET /users/{user_id}/roles` |
| `user:create` | 创建用户 | `POST /users` |
| `user:update` | 修改用户 | `PUT /users/{user_id}/roles`（分配角色） |
| `user:delete` | 删除用户 | `DELETE /users/{user_id}` |

**角色管理（`/api/v1/roles`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `role:list` | 查看角色 | `GET /roles/search`、`GET /roles/{role_id}`、`GET /roles/` |
| `role:create` | 创建角色 | `POST /roles` |
| `role:update` | 修改角色 | `PUT /roles/{role_id}` |
| `role:delete` | 删除角色 | `DELETE /roles/{role_id}` |
| `role:assign` | 分配角色权限 | `PUT /roles/{role_id}/permissions` |

**权限管理（`/api/v1/permissions`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `permission:list` | 查看权限 | `GET /permissions/search`、`GET /permissions/{permission_id}`、`GET /permissions/` |
| `permission:create` | 创建权限 | `POST /permissions` |
| `permission:update` | 修改权限 | `PUT /permissions/{permission_id}` |
| `permission:delete` | 删除权限 | `DELETE /permissions/{permission_id}` |

**模型供应商（`/api/v1/providers`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `provider:list` | 查看供应商 | `GET /providers`、`GET /providers/{provider_id}` |
| `provider:create` | 创建供应商 | `POST /providers` |
| `provider:update` | 修改供应商 | `PUT /providers/{provider_id}` |
| `provider:delete` | 删除供应商 | `DELETE /providers/{provider_id}` |
| `provider:test` | 测试供应商连接 | `POST /providers/{provider_id}/test` |

**模型管理（`/api/v1/models`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `model:list` | 查看模型 | `GET /models`、`GET /models/{model_id}` |
| `model:create` | 创建模型 | `POST /models` |
| `model:update` | 修改模型 | `PUT /models/{model_id}` |
| `model:delete` | 删除模型 | `DELETE /models/{model_id}` |

**Prompt 管理（`/api/v1/prompts`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `prompt:list` | 查看 Prompt | `GET /prompts`、`GET /prompts/{prompt_id}`、`GET /prompts/{prompt_id}/versions` |
| `prompt:create` | 创建 Prompt | `POST /prompts` |
| `prompt:update` | 修改 Prompt | `PUT /prompts/{prompt_id}` |
| `prompt:delete` | 删除 Prompt | `DELETE /prompts/{prompt_id}` |
| `prompt:publish` | 发布 Prompt | `POST /prompts/{prompt_id}/publish` |
| `prompt:rollback` | 回滚 Prompt 版本 | `POST /prompts/{prompt_id}/rollback` |

**Agent 管理（`/api/v1/agents`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `agent:list` | 查看 Agent | `GET /agents`、`GET /agents/{agent_id}`、`GET /agents/{agent_id}/versions` |
| `agent:create` | 创建 Agent | `POST /agents` |
| `agent:update` | 修改 Agent | `PUT /agents/{agent_id}` |
| `agent:delete` | 删除 Agent | `DELETE /agents/{agent_id}` |
| `agent:status` | 启停 Agent | `POST /agents/{agent_id}/start`、`POST /agents/{agent_id}/stop` |
| `agent:publish` | 发布 Agent 版本 | `POST /agents/{agent_id}/publish` |
| `agent:rollback` | 回滚 Agent 版本 | `POST /agents/{agent_id}/rollback` |

**知识库管理（`/api/v1/knowledge-bases`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `knowledge:list` | 查看知识库 | `GET /knowledge-bases`、`GET /knowledge-bases/{kb_id}`、`GET /{kb_id}/documents`、`GET /{kb_id}/documents/{doc_id}/segments`、`GET /{kb_id}/segments` |
| `knowledge:create` | 创建知识库 | `POST /knowledge-bases` |
| `knowledge:update` | 修改知识库 | `PUT /knowledge-bases/{kb_id}`、`PUT /{kb_id}/config`、`PUT /{kb_id}/segments/{seg_id}` |
| `knowledge:delete` | 删除知识库资源 | `DELETE /knowledge-bases/{kb_id}`、`DELETE /{kb_id}/documents/{doc_id}`、`DELETE /{kb_id}/segments/{seg_id}` |
| `knowledge:upload` | 上传文档 | `POST /{kb_id}/documents` |
| `knowledge:retry` | 重试文档处理 | `POST /{kb_id}/documents/{doc_id}/retry` |
| `knowledge:test` | 检索测试 | `POST /{kb_id}/retrieval-test` |

> 注：知识库子路径前缀均为 `/api/v1/knowledge-bases`。

**工具管理（`/api/v1/tools`）**

| 权限码 | 名称 | 对应接口 |
|--------|------|---------|
| `tool:list` | 查看工具 | `GET /tools`、`GET /tools/{tool_id}` |
| `tool:create` | 注册工具 | `POST /tools` |
| `tool:update` | 修改工具 | `PUT /tools/{tool_id}` |
| `tool:delete` | 删除工具 | `DELETE /tools/{tool_id}` |
| `tool:status` | 启停工具 | `POST /tools/{tool_id}/enable`、`POST /tools/{tool_id}/disable` |
| `tool:test` | 测试工具 | `POST /tools/{tool_id}/test` |

**汇总**

| 资源 | 权限码数量 | 受保护接口数 |
|------|-----------|-------------|
| user | 4 | 7 |
| role | 5 | 7 |
| permission | 4 | 6 |
| provider | 5 | 6 |
| model | 4 | 5 |
| prompt | 6 | 8 |
| agent | 7 | 10 |
| knowledge | 7 | 15 |
| tool | 6 | 8 |
| **合计** | **48** | **72** |

> 全项目 `/api/v1` 接口共 76 条：公开 3 条（`GET/POST /captcha`、`POST /auth/login`）+ 仅需登录 1 条（`GET /users/me`）+ 需权限码 72 条；另有公开的 `GET /health`。

#### FR-3.3 内置角色默认权限

| 角色 | 默认权限 |
|------|---------|
| `admin`（管理员） | 全部 48 条权限码 |
| `operator`（运营人员） | 只读 9 条：`user:list`、`role:list`、`permission:list`、`provider:list`、`model:list`、`prompt:list`、`agent:list`、`knowledge:list`、`tool:list` |

- 管理员账号 `admin`（`is_superuser=true`）始终拥有全部权限，不依赖角色绑定。
- 运营人员 `operator` 无法访问任何写操作（创建/修改/删除/发布/回滚/启停/测试/上传/重试/分配）。
- 管理员可随时在「角色管理」中调整 `operator` 或自定义角色的权限。

#### FR-3.4 权限数据初始化与存量升级

- `init_data.py` 以 FR-3.2 的 48 条清单为准全量初始化权限码；**必须幂等**，可重复执行。
- 权限同步不再以"用户表为空"为前提：即使用户已存在，执行初始化也应补齐缺失权限码（同步逻辑与用户/业务数据初始化分离）。
- 同步语义：
  1. 权限码不存在则新增；已存在则将名称、描述更新为清单值（以本清单 FR-3.2 为准），权限码本身与现有角色关联不变。
  2. 清理 V1 种子遗留的 5 条通配符权限码：`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`（按编码精确匹配）。删除前**显式删除它们在 `role_permissions` 中的关联行**，再删除权限记录（SQLite 默认未开启外键约束，不依赖级联）。仅精确匹配这 5 个编码，不删除管理员自行创建的其他权限。
  3. 内置角色 `admin` 补齐全部 48 条权限；内置角色 `operator` 补齐上述 9 条只读权限。补齐语义为"缺什么补什么"，不回收管理员手工追加到内置角色上的其他权限；不删除任何用户、角色、业务数据。
  4. 新增演示账号 `operator`（用户名 `operator`，密码 `123456`，邮箱 `operator@example.com`，`is_superuser=false`，绑定 `operator` 角色），用于验收只读场景；已存在则跳过，不重置密码与角色。
- 已有数据库升级步骤：手动执行 `python init_data.py`。注意现有 `bootstrap_db.py` 对已有库只执行 `alembic upgrade head` 后直接返回，`start.bat` 也不会调用 `init_data.py`，因此**不能假定 `start.bat` 会自动补齐权限数据**；实现时可选择在 `bootstrap_db.py` 的已有库路径中追加调用权限同步，作为便利项，不作为验收前提。无需 Alembic 迁移（不涉及表结构变更）。
- 若管理员已删除某个默认权限码关联后再次执行初始化，默认权限会被重新补齐（属预期行为，PRD 予以说明）。此处"删除关联"指从角色中移除该权限码的关联（或删除权限记录及关联）；重新初始化仅补齐权限码清单与内置角色（`admin`/`operator`）的默认权限，**不会恢复自定义角色曾拥有、但已被删除的授权**。

#### FR-3.5 权限管理页面

- 沿用现有「权限管理」「角色管理」「用户管理」页面，不做交互重构。
- 管理员手动创建的自定义权限码（不在 FR-3.2 清单中）可以保存并分配给角色，但不对应任何后端接口，因此不会产生授权效果；页面保持现有的编码格式提示（`模块:操作`）。
- 删除权限码时，若该权限码对应后端接口（即 48 条清单中的权限码），持有它的角色用户从下一次请求起立即失去对应接口访问能力；若为自定义权限码（不对应任何接口），仅体现在权限列表、角色勾选与用户 `permissions` 返回值中。本版本不禁止删除 48 条默认权限码，删除后可通过重新执行 `init_data.py` 补齐内置角色默认权限（自定义角色的授权不会自动恢复，见 FR-3.4）。
- 角色管理页「分配权限」弹窗使用未分页的 `GET /api/v1/permissions/` 获取全部权限码，可勾选完整清单；权限管理页的分页仅用于浏览器展示，不影响分配。

---

### 6.4 前端菜单、路由与按钮级权限控制 — FR-4

#### FR-4.1 权限获取与状态管理

- 登录成功保存 token 后，前端调用 `GET /api/v1/users/me` 获取当前用户信息、角色与 `permissions`。
- 页面刷新或直接打开站内地址时：若本地有 token，先拉取 `/users/me` 再渲染需要权限的界面；拉取失败返回 401 时按 FR-1.5 清 token 跳登录。
- 权限集合在应用内全局共享（Context/Hook 形式，如 `useAuth()` / `hasPermission(code)`），只保存在内存中，**不把权限集合持久化到 localStorage**（localStorage 只存 token），避免过期权限造成界面闪现或误判；页面刷新后始终以 `/users/me` 返回为准。
- 拉取失败分流：返回 401/403 时按 FR-1.5 清 token 跳登录（该接口仅需登录，正常不应返回 403；此处 403 视为会话/权限异常，不适用 FR-4.5 中"业务接口 403 不清登录态"的一般规则）；网络异常或其他错误时提示"用户信息加载失败"并提供重试，不渲染受保护页面内容。
- 超级管理员的 `permissions` 由后端返回全部权限码，前端无需特殊分支。
- Mock 模式（开关实际为 `VITE_USE_MOCK !== 'false'`，仅显式设为 `'false'` 时关闭 Mock，见 `app/src/services/config.ts`）：Mock 登录返回 Mock 用户并附带全部 48 条权限码，页面行为与 V1 一致，不做隐藏；Mock 与真实实现需同时提供"获取当前用户（含角色、权限）"方法（如 `authService.getCurrentUser()` 分别由 `mockAuthService` / `apiAuthService` 实现）。

#### FR-4.2 侧边栏菜单控制

菜单项绑定所需权限码；无权限时该菜单项不渲染。直接访问无权路由的拦截见 FR-4.3。

| 菜单项 | 路径 | 所需权限 |
|--------|------|---------|
| 工作台 | `/` | 仅登录 |
| Agent管理 | `/agents` | `agent:list` |
| 模型管理 | `/models` | `model:list` |
| Prompt管理 | `/prompts` | `prompt:list` |
| 知识库 | `/knowledge` | `knowledge:list` |
| 工具管理 | `/tools` | `tool:list` |
| 对话日志 | `/conversations` | 仅登录（后端未实现） |
| 数据统计 | `/analytics` | 仅登录（后端未实现） |
| 系统管理 → 用户管理 | `/system/users` | `user:list` |
| 系统管理 → 角色管理 | `/system/roles` | `role:list` |
| 系统管理 → 权限管理 | `/system/permissions` | `permission:list` |
| 系统管理 → API密钥 | `/system/api-keys` | 仅登录（后端未实现） |
| 系统管理 → 审计日志 | `/system/audit` | 仅登录（后端未实现） |
| 系统管理 → 告警规则 | `/system/alerts` | 仅登录（后端未实现） |
| 系统管理 → 系统配置 | `/system/settings` | 仅登录（后端未实现） |

- 侧边栏底部用户下拉中的「个人资料」（`/profile`）、「账户设置」（`/settings`）对所有登录用户可见。
- 「工作台」（`/`）当前调用 `/dashboard/*` 等后端尚未实现的地址（非 Mock 模式下请求会失败，仅作演示），本版本仅要求登录，不定义权限码。
- 「系统管理」为可展开子菜单：当用户没有任何系统管理子项可见时整个子菜单不显示。本版本 API密钥/审计/告警/系统配置为"仅登录可见"，因此系统管理子菜单对登录用户仍会显示，其中受权限控制的项（用户/角色/权限）按权限隐藏。
- 标注"后端未实现"的页面（对话日志、数据统计、API密钥、审计、告警、系统配置）没有对应的后端路由，非 Mock 模式下页面内请求会失败，仅作演示；本版本不为其定义权限码，所有登录用户可见。
- 「模型管理」菜单对应模型列表页（`model:list`）。供应商管理页（`/models/providers`）权限为 `provider:list`，入口按钮「供应商管理」在模型列表页内按 `provider:list` 显隐（见 FR-4.4）。仅有 `provider:list` 而无 `model:list` 的用户看不到菜单入口，属已知限制，可通过角色同时授予两者解决。

#### FR-4.3 路由守卫与 403 页面

- 认证守卫：无 token → 跳转 `/login`（沿用现有 `AuthGuard`）。
- 权限守卫：登录用户访问路由时，若该路由声明了所需权限码且当前用户不具备 → 渲染/跳转 **403 页面**（不跳回首页，便于用户理解发生了什么）。实现上可在原路由地址原地渲染 403 内容，或重定向到 `/403` 路由，两种方式均可，只要不渲染受保护页面内容、不发起业务数据请求。
- 路由与所需权限映射表：

| 路由 | 页面 | 所需权限 |
|------|------|---------|
| `/` | 工作台 | 仅登录 |
| `/profile`、`/settings` | 个人资料、设置 | 仅登录 |
| `/agents` | Agent 列表 | `agent:list` |
| `/agents/create` | 创建 Agent | `agent:create` |
| `/agents/:id` | Agent 详情 | `agent:list` |
| `/agents/:id/edit` | 编辑 Agent | `agent:update` |
| `/agents/:id/test` | Agent 测试 | `agent:list` |
| `/agents/:id/versions` | Agent 版本 | `agent:list` |
| `/agents/:id/monitor` | Agent 监控 | `agent:list` |
| `/models` | 模型列表 | `model:list` |
| `/models/create` | 添加模型 | `model:create` |
| `/models/:id/edit` | 编辑模型 | `model:update` |
| `/models/:id/test` | 模型测试 | `model:list` |
| `/models/providers` | 供应商管理 | `provider:list` |
| `/prompts` | Prompt 列表 | `prompt:list` |
| `/prompts/create` | 创建 Prompt | `prompt:create` |
| `/prompts/:id/edit` | 编辑 Prompt（复用 Create 页） | `prompt:update` |
| `/prompts/:id/versions` | Prompt 版本 | `prompt:list` |
| `/knowledge` | 知识库列表 | `knowledge:list` |
| `/knowledge/create` | 创建知识库 | `knowledge:create` |
| `/knowledge/:id` | 知识库详情 | `knowledge:list` |
| `/knowledge/:id/documents` | 文档管理 | `knowledge:list` |
| `/knowledge/:id/segments` | 分段管理 | `knowledge:list` |
| `/knowledge/:id/test` | 检索测试 | `knowledge:test` |
| `/tools` | 工具列表 | `tool:list` |
| `/tools/create` | 创建工具 | `tool:create` |
| `/tools/:id` | 工具详情 | `tool:list` |
| `/conversations`、`/conversations/:id` | 对话日志 | 仅登录 |
| `/analytics`、`/analytics/costs`、`/analytics/evaluation` | 数据统计 | 仅登录 |
| `/system/users` | 用户管理 | `user:list` |
| `/system/roles` | 角色管理 | `role:list` |
| `/system/permissions` | 权限管理 | `permission:list` |
| `/system/api-keys`、`/system/audit`、`/system/alerts`、`/system/settings` | 系统管理其他页面 | 仅登录 |
| `/403` | 无权限页面 | 仅登录 |

> 注：以上路由与权限映射以 `app/src/App.tsx` 当前实际路由为准。工具详情页的「编辑」按钮当前跳转到 `/tools/:id/edit`，但该路由在 V1 未注册（会落入"页面开发中"占位）；本版本只按 `tool:update` 控制该按钮显隐，不新增工具编辑页面。

- 403 页面要求：展示"无权限访问"说明文字、当前请求的页面名称（或路径）以及"返回首页"按钮；不展示任何受保护数据。
- 加载态：权限集合尚未加载完成时，不渲染受保护页面内容（显示加载占位），避免无权页面先闪现。

#### FR-4.4 页面操作按钮/入口的显隐

规则：用户能看到某个页面说明具备该页面的最低查看权限；页面内**改变数据**或**执行专项操作**的按钮按对应权限码决定是否渲染（无权限则不渲染，而不是禁用，避免用户误解）。

| 页面 | 操作 / 入口 | 所需权限 |
|------|------------|---------|
| Agent 列表 | 新建 Agent | `agent:create` |
| Agent 列表 | 行内启停（播放/暂停图标） | `agent:status` |
| Agent 列表 | 行内编辑（设置图标，跳转编辑页） | `agent:update` |
| Agent 列表 | 行内删除 | `agent:delete` |
| Agent 详情 | 编辑 | `agent:update` |
| Agent 详情 | 启用 / 停用（启动/停止） | `agent:status` |
| Agent 详情 | 进入版本历史 | `agent:list`（页面已有） |
| Agent 版本 | 回滚到指定版本 | `agent:rollback` |
| Agent 创建/编辑页 | 保存（新建 / 编辑） | 由路由权限 `agent:create` / `agent:update` 保证 |
| 模型列表 | 添加模型 | `model:create` |
| 模型列表 | 供应商管理（跳转入口） | `provider:list` |
| 模型列表 | 测试 | `model:list`（页面已有） |
| 模型列表 | 编辑 | `model:update` |
| 模型列表 | 删除 | `model:delete` |
| 添加/编辑模型页 | 保存（新建 / 编辑） | 由路由权限保证 |
| 添加/编辑模型页 | 「暂无供应商，请先添加供应商」链接 | `provider:list` |
| 模型测试页 | 演示占位：直接请求后端不存在的 `POST /api/v1/chat/stream`（未走统一 `apiClient`，且读取 localStorage 键 `token` 而非实际键 `access_token`），非 Mock 下请求失败 | 仅登录 + 路由 `model:list`（本版本不修改该页功能） |
| 供应商管理 | 新增 / 编辑供应商 | `provider:create` / `provider:update` |
| 供应商管理 | 删除供应商 | `provider:delete` |
| 供应商管理 | 测试连接 | `provider:test` |
| Prompt 列表 | 创建 Prompt | `prompt:create` |
| Prompt 列表 | 发布（草稿行内图标） | `prompt:publish` |
| Prompt 列表 | 编辑（行内图标，跳转编辑页） | `prompt:update` |
| Prompt 列表 | 版本（行内入口） | `prompt:list`（页面已有） |
| Prompt 列表 | 删除 | `prompt:delete` |
| Prompt 创建/编辑页 | 保存草稿（新建 / 编辑） | 由路由权限保证 |
| Prompt 创建/编辑页 | 发布 | `prompt:publish` |
| Prompt 版本 | 回滚到指定版本 | `prompt:rollback` |
| 知识库列表 | 创建知识库 | `knowledge:create` |
| 知识库列表 | 删除知识库 | `knowledge:delete` |
| 知识库创建页 | 创建知识库 | 由路由权限保证 |
| 知识库详情 | 上传文档 | `knowledge:upload` |
| 知识库详情 | 检索测试（跳转入口） | `knowledge:test` |
| 知识库详情 | 重试文档 | `knowledge:retry` |
| 知识库详情 | 删除文档 | `knowledge:delete` |
| 知识库详情 | 查看分段 | `knowledge:list`（页面已有） |
| 知识库详情（配置页签） | 保存配置 | `knowledge:update` |
| 文档管理 | 上传文档 | `knowledge:upload` |
| 文档管理 | 重试 | `knowledge:retry` |
| 文档管理 | 删除 | `knowledge:delete` |
| 文档管理 | 查看分段 | `knowledge:list`（页面已有） |
| 分段管理 | 编辑 / 保存 | `knowledge:update` |
| 检索测试 | 执行测试 | 由路由权限 `knowledge:test` 保证 |
| 工具列表 | 创建工具 | `tool:create` |
| 工具列表 | 启用 / 禁用（行内开关图标） | `tool:status` |
| 工具列表 | 编辑（行内图标，跳转 `/tools/:id/edit`，该路由 V1 未注册） | `tool:update` |
| 工具列表 | 删除 | `tool:delete` |
| 工具详情 | 编辑（跳转 `/tools/:id/edit`，该路由 V1 未注册） | `tool:update` |
| 工具详情 | 启用 / 禁用（如有入口） | `tool:status` |
| 工具详情 | 测试 | `tool:test` |
| 工具创建页 | 创建工具 | 由路由权限保证 |
| 用户管理 | 添加用户（创建用户） | `user:create` |
| 用户管理 | 分配角色 | `user:update` |
| 用户管理 | 删除用户 | `user:delete` |
| 角色管理 | 创建角色 | `role:create` |
| 角色管理 | 编辑角色 | `role:update` |
| 角色管理 | 删除角色 | `role:delete` |
| 角色管理 | 分配权限 | `role:assign` |
| 权限管理 | 创建权限 | `permission:create` |
| 权限管理 | 编辑权限 | `permission:update` |
| 权限管理 | 删除权限 | `permission:delete` |

- 说明：Agent 发布（`agent:publish`）在后端有接口；当前前端 Agent 页面未见发布入口，若实现时页面存在发布入口，按 `agent:publish` 控制显隐；若后续补充发布入口同样遵循该权限码。
- 用户管理页「分配角色」弹窗需要调用 `GET /roles/` 获取角色列表、`GET /users/{id}` 回显用户当前角色；弹窗本身受 `user:update` 控制，但这两个接口分别需要 `role:list`、`user:list`。因此要维护用户角色的自定义角色应同时拥有 `user:update`、`user:list` 与 `role:list`；内置管理员满足该条件。若缺少其中任一权限，弹窗内对应请求会被后端拒绝（403），属于权限配置约束，PRD 予以记录，不改变接口权限码设计。
- 同理，角色管理页「分配权限」需要 `role:assign` 与 `permission:list`；模型列表「添加/编辑模型」页需要 `model:create`/`model:update` 与 `provider:list`（页面加载供应商下拉）。
- 编辑/详情类页面同理：路由权限只对应写操作（如 `/agents/:id/edit` 为 `agent:update`），但页面加载数据会调用需要 `<资源>:list` 的只读接口；若自定义角色仅有写权限而无对应读权限，会出现路由放行但页面内请求 403。配置角色时应同时授予对应读权限（与 R5 一致）。
- 表中「知识库详情」（`/knowledge/:id`）与「文档管理」（`/knowledge/:id/documents`）为两个路由页面，二者均展示文档管理相关操作，故按钮项重复列出；按各自页面的实际入口分别接入权限判断即可。

#### FR-4.5 前端 API 客户端统一处理

- `handleResponse` 统一解析响应体：
  - 业务码 `401` 或 HTTP 401：清除 token 与缓存的用户/权限，跳转 `/login`，抛出未认证错误；
  - 业务码 `403` 或 HTTP 403：**不清除登录态**，抛出带后端 `message`（缺省"无权限执行该操作"）的错误，由页面捕获并提示；若 HTTP 403 响应体非 JSON 或为空，同样使用缺省文案；
  - 其他非 200 业务码：沿用现有抛出 `Error(message)` 的行为。
- 页面写操作（删除、发布、启停、重试、上传、保存、分配等）失败时，需向用户展示可见的错误提示（403 时优先展示后端 `message`），不允许仅 `console.error` 静默失败；现有列表页多数只做了 `console.error`，实现时统一补齐。
- 登录页、验证码获取请求不携带 token，不受 401 跳转逻辑影响（仍处理其业务错误码显示提示）。
- 避免 401 跳转出现在登录页时造成死循环：当前路径已是 `/login` 时不再重复跳转。

---

### 6.5 业务模块功能需求

> 本节各模块的功能需求整合自 V1 的产品定义（数据模型、待实现清单、路由结构）与 V2 的接口清单（FR-3.2）。除另有说明外，各模块接口的权限码约束见 §6.3，前端页面/按钮的权限约束见 §6.4；**若本节与 §6.3 的权限码描述不一致，以 §6.3（及附录A）为准**。

#### 6.5.1 Agent 管理

**功能描述**：提供 Agent 的全生命周期管理。

**核心功能**：
1. Agent 列表：分页、关键词搜索、状态展示（active/inactive/error/draft）、调用统计（call_count_7d、success_rate）。
2. Agent 创建/编辑：配置名称、描述、类型（conversation/tool/analysis/creative/workflow）、绑定模型、系统提示词、RAG 检索配置、工具列表、高级配置（欢迎语/建议问题/超时）。
3. Agent 启停：启动（start）/停止（stop），状态切换。
4. 版本管理：形如 `v0.x`/`v1.0` 的版本号（从 `v0.1` 起步，发布时次版本递增），发布创建 `AgentVersion` 快照，支持查看版本历史与回滚到指定版本。
5. 测试与监控：Agent 测试页、监控页（占位/演示；无对应后端接口，前端路由权限为 `agent:list`）。

**接口清单**（权限码见 §6.3）：

| 接口 | 说明 |
|------|------|
| `GET /agents`、`GET /agents/{agent_id}`、`GET /agents/{agent_id}/versions` | 列表/详情/版本（`agent:list`） |
| `POST /agents` | 创建（`agent:create`） |
| `PUT /agents/{agent_id}` | 编辑（`agent:update`） |
| `DELETE /agents/{agent_id}` | 删除（`agent:delete`） |
| `POST /agents/{agent_id}/start`、`/stop` | 启停（`agent:status`） |
| `POST /agents/{agent_id}/publish` | 发布版本（`agent:publish`） |
| `POST /agents/{agent_id}/rollback` | 回滚版本（`agent:rollback`） |

**数据模型要点**（详见 §8.2）：`AgentRead`（`config` 为 JSON 配置，可含 model/prompt/rag/tools/advanced 等）、`AgentVersionRead`（changelog、is_current）。

#### 6.5.2 模型与供应商管理

**功能描述**：管理可用的模型及其所属供应商（Provider）。

**核心功能**：
1. 供应商管理：供应商 CRUD、连接测试（`POST /providers/{provider_id}/test`）；类型 openai/anthropic/aliyun/azure/local/custom。
2. 模型列表：分页、能力标签（capabilities）、上下文长度、价格等基础信息展示（`ModelRead` 无调用统计字段，按接口实际字段展示）。
3. 模型 CRUD：创建/编辑/删除模型，绑定供应商与 model_id，设置默认模型（is_default）。
4. 模型测试：测试页（占位，请求不存在的 `/api/v1/chat/stream`，见 FR-4.4 与风险 R9）。

**接口清单**：

| 接口 | 说明 |
|------|------|
| `GET /providers`、`GET /providers/{provider_id}` | 供应商列表/详情（`provider:list`） |
| `POST /providers` | 创建供应商（`provider:create`） |
| `PUT /providers/{provider_id}` | 编辑供应商（`provider:update`） |
| `DELETE /providers/{provider_id}` | 删除供应商（`provider:delete`） |
| `POST /providers/{provider_id}/test` | 测试连接（`provider:test`） |
| `GET /models`、`GET /models/{model_id}` | 模型列表/详情（`model:list`） |
| `POST /models` | 创建模型（`model:create`） |
| `PUT /models/{model_id}` | 编辑模型（`model:update`） |
| `DELETE /models/{model_id}` | 删除模型（`model:delete`） |

**数据模型要点**：`ModelRead`、`ProviderRead`（详见 §8.2；后端 ORM 类为 `LLMModel`、`ModelProvider`）。

#### 6.5.3 Prompt 管理

**功能描述**：提供 Prompt 模板的工程化管理。

**核心功能**：
1. Prompt 列表：分页、分类、标签、状态（draft/published）、使用次数。
2. Prompt 创建/编辑：内容、分类、标签、变量管理（`PromptVariableSchema`：name/type/description/default_value/required）。
3. 版本管理：版本列表、发布（publish）、回滚（rollback）。

**接口清单**：

| 接口 | 说明 |
|------|------|
| `GET /prompts`、`GET /prompts/{prompt_id}`、`GET /prompts/{prompt_id}/versions` | 列表/详情/版本（`prompt:list`） |
| `POST /prompts` | 创建（`prompt:create`） |
| `PUT /prompts/{prompt_id}` | 编辑（`prompt:update`） |
| `DELETE /prompts/{prompt_id}` | 删除（`prompt:delete`） |
| `POST /prompts/{prompt_id}/publish` | 发布（`prompt:publish`） |
| `POST /prompts/{prompt_id}/rollback` | 回滚版本（`prompt:rollback`） |

**数据模型要点**：`PromptRead`、`PromptVariableSchema`、`PromptVersionRead`（详见 §8.2）。

#### 6.5.4 知识库管理

**功能描述**：提供基于 RAG 的知识库全流程管理。

**核心功能**：
1. 知识库 CRUD：创建（含 Embedding 模型、分段策略、检索策略配置）、列表、详情、删除。
2. 文档管理：上传文档（pdf/docx/md/txt/html/csv）、文档列表、删除、重试处理（retry）、处理状态（pending/processing/completed/failed）。
3. 分段管理：分段列表、按文档过滤、编辑分段内容。
4. 检索测试：`POST /{kb_id}/retrieval-test` 测试检索效果。
5. 配置管理：更新分段/检索策略配置（`PUT /{kb_id}/config`）。

**接口清单**：

| 接口 | 说明 |
|------|------|
| `GET /knowledge-bases`、`GET /knowledge-bases/{kb_id}`、`GET /{kb_id}/documents`、`GET /{kb_id}/documents/{doc_id}/segments`、`GET /{kb_id}/segments` | 列表/详情/文档/分段（`knowledge:list`） |
| `POST /knowledge-bases` | 创建（`knowledge:create`） |
| `PUT /knowledge-bases/{kb_id}`、`PUT /{kb_id}/config`、`PUT /{kb_id}/segments/{seg_id}` | 编辑/配置/分段（`knowledge:update`） |
| `DELETE /knowledge-bases/{kb_id}`、`DELETE /{kb_id}/documents/{doc_id}`、`DELETE /{kb_id}/segments/{seg_id}` | 删除（`knowledge:delete`） |
| `POST /{kb_id}/documents` | 上传文档（`knowledge:upload`） |
| `POST /{kb_id}/documents/{doc_id}/retry` | 重试文档（`knowledge:retry`） |
| `POST /{kb_id}/retrieval-test` | 检索测试（`knowledge:test`） |

> 注：本小节知识库子路径前缀均为 `/api/v1/knowledge-bases`，例如 `GET /{kb_id}/documents` 即 `GET /api/v1/knowledge-bases/{kb_id}/documents`。

**数据模型要点**：`KnowledgeBaseRead`、`DocumentRead`、`SegmentRead`、`RetrievalTestResult`、`KnowledgeBaseConfig`（详见 §8.2）。文档存储可选 MinIO（`minio_path`）。

#### 6.5.5 工具管理

**功能描述**：提供工具（内置 HTTP API / 自定义函数）的注册与管理。

**核心功能**：
1. 工具列表：分页、类型（builtin/http_api/custom_function）、调用统计、成功率、平均延迟。
2. 工具注册/CRUD：创建时自动生成 `function_definition`，支持 `HttpApiConfig` 与 `CustomFunctionConfig`。
3. 启停：enable/disable。
4. 测试：支持 JSON 参数输入调用 `testTool`。

**接口清单**：

| 接口 | 说明 |
|------|------|
| `GET /tools`、`GET /tools/{tool_id}` | 列表/详情（`tool:list`） |
| `POST /tools` | 注册工具（`tool:create`） |
| `PUT /tools/{tool_id}` | 编辑（`tool:update`） |
| `DELETE /tools/{tool_id}` | 删除（`tool:delete`） |
| `POST /tools/{tool_id}/enable`、`/disable` | 启停（`tool:status`） |
| `POST /tools/{tool_id}/test` | 测试（`tool:test`） |

**数据模型要点**：`ToolRead`（`config`、`function_definition` 等结构化字段，详见 §8.2）；V1 遗留工具类型中还定义了 `ToolDetail`、`HttpApiConfig`、`CustomFunctionConfig`、`FunctionDefinition`，仅用于前端类型参考，实际接口以 `ToolRead` 为准。

#### 6.5.6 对话日志（后端待实现）

**功能描述**：展示对话记录与链路追踪（Trace）。**后端未实现**，前端页面已就绪。

**核心功能（前端已就绪，后端待实现）**：
1. 对话列表/详情：`Conversation`、`ConversationTurn`（role/content/trace）。
2. 链路追踪：`TurnTrace`（receive/retrieval/tool_call/prompt_build/llm_call/response 步骤、token 统计）。
3. 标注、导出。

**本版本约束**：仅要求登录即可访问页面；无后端路由，非 Mock 模式下页面内请求失败，仅作演示；不定义权限码。

#### 6.5.7 数据统计（后端待实现）

**功能描述**：提供用量统计、费用分析、效果评估。**后端未实现**，前端页面已就绪。

**核心功能（前端已就绪，后端待实现）**：
1. 用量统计：`AnalyticsOverview`、`DailyStats`。
2. 费用分析：`CostAnalysis`。
3. 效果评估：`Evaluation`。
4. 工作台大盘：`DashboardStats`、趋势数据、Agent 排行、告警（`Alert`）。

**本版本约束**：仅要求登录即可访问页面；无后端路由，非 Mock 模式下页面内请求失败，仅作演示；不定义权限码。

#### 6.5.8 系统管理

**功能描述**：提供用户/角色/权限（已实现）与 API 密钥、审计日志、告警规则、系统配置（后端待实现）管理。

**已实现部分（用户/角色/权限）**：CRUD、搜索、分页、分配角色、分配权限，完整功能与权限码见 §6.2/§6.3/§6.4。

**后端待实现部分**：

| 子模块 | 前端类型 | 说明 |
|--------|---------|------|
| API 密钥 | `ApiKey` | 密钥管理、权限、状态、速率限制、调用次数 |
| 审计日志 | `AuditLog` | 用户操作审计 |
| 告警规则 | `AlertRule` | 指标/操作符/阈值/持续时间的告警规则 |
| 系统配置 | `SystemSettings` | 系统名、默认模型、默认温度、SMTP 等 |

**本版本约束**：API 密钥/审计/告警/系统配置页面仅要求登录即可访问；无后端路由，非 Mock 模式下页面内请求失败，仅作演示；不定义权限码。

---

## 七、系统架构与实现约束

### 7.1 后端架构

- **分层架构**：每个模块统一五件套结构 `model.py`（ORM）→ `schema.py`（Pydantic）→ `repository.py` → `service.py` → `api.py`；依赖注入链为 `API ← Depends(get_xxx_service) ← Service ← Repository ← BaseRepository`。
- **核心基类**：`BaseModel`（id/created_at/updated_at）、`BaseRepository[T]`（CRUD + `get_page(offset, limit, keyword, search_fields)`）、`ResponseSchema[T]`（`{code, message, data}`）、`PageResult[T]`（`{items, total, page, page_size}`）。
- **统一响应格式**：HTTP 状态码保持 200，业务结果通过 `code` 区分；`BizException(code, message)` 由全局异常处理器统一封装。
- **异常处理**：`BizException` → 200 + 错误码；`Exception` → 500。

### 7.2 后端认证与授权实现约束（源自 V2 §6.1）

- 权限校验统一收敛到 `src/core/deps.py`（或同层级的权限依赖模块）：
  - `get_current_user`：认证，负责 401；
  - `require_permission(code)`：认证 + 授权，负责 401/403，每个受保护接口通过 `Depends` 声明自己的权限码；
  - 权限集合计算工具：从用户已加载的 `roles[].permissions[]` 去重汇总权限码（现有关系已配置 `lazy="selectin"`，复用即可，避免逐条懒加载产生 N+1）。
- **缺失/非法 Authorization 头也必须返回统一信封 `code=401`**：现有 `oauth2_scheme = OAuth2PasswordBearer(...)` 默认 `auto_error=True`，缺少请求头时由 FastAPI 直接返回 HTTP 401 + `{"detail": "Not authenticated"}`，不符合 FR-1.2 的统一格式；实现时需设 `auto_error=False` 并在 `get_current_user` 内判空后抛出 `BizException(code=401, ...)`。
- 新增 `CurrentUserRead` 响应 Schema 用于 `GET /users/me`：`id`、`username`、`email`、`is_active`、`is_superuser`、`roles`（id/code/name 精简结构，不含权限嵌套）、`permissions`（权限码字符串列表）；原有 `UserRead` 保持不变。
- 各模块 `api.py` 逐一接入权限依赖，不修改 Service/Repository 的业务逻辑。
- 不新增数据表、不修改现有表结构；仅修改种子数据与需登录/权限的接口声明。
- 保留现有统一响应格式与 `BizException` 异常处理器；补充 403 错误处理（同样是 HTTP 200 + `code=403`）。
- 可选：权限拒绝时记录日志（用户 id、方法、路径、所需权限码）。

**新增接口与权限码的维护步骤**（补充约定，避免遗漏）：
1. 在对应模块 `api.py` 的路由/接口上通过 `Depends(require_permission("<权限码>"))` 声明权限码；只读接口复用 `<资源>:list`，启停类复用 `<资源>:status`。
2. 若为新增权限码：在 `init_data.py` 权限清单中新增条目（同时更新 FR-3.2 与附录A 映射表），并明确是否加入内置角色（`admin` 自动补齐全部清单权限；`operator` 仅补齐 9 条只读，不自动获得新权限）。
3. 执行 `python init_data.py` 将新权限码同步到已有数据库；新权限码需通过「角色管理」分配给对应角色后生效。
4. 前端在集中配置处（菜单/路由/按钮权限映射）绑定新权限码，不散落硬编码字符串。
5. 按 AC-B11 逐路由核对，确保新接口已受保护；若新增数据表/字段，按 Alembic 流程生成并执行迁移（仅文档/权限码变更无需迁移）。

### 7.3 前端架构

- **数据服务层（Mock/API 无缝切换）**：`app/src/services/config.ts`（`USE_MOCK` 开关 + `API_BASE`）→ 各模块 `services/<module>.ts` 按 `USE_MOCK` 选择 `mock/<module>.ts` 或 `api/<module>.ts` 导出单例。
- **API 客户端**：`services/api/client.ts` 基于 fetch 封装，自动注入 `Authorization: Bearer <token>`、自动解析 `data` 字段、统一 401/403 处理（见 FR-4.5）。
- **认证服务**：`services/auth.ts`（登录/登出/验证码）、`tokenStorage`（localStorage 键 `access_token`）。
- **路由与布局**：`App.tsx` 定义全部路由，`AuthGuard` 认证守卫，`DashboardLayout` 提供侧边栏/面包屑/用户下拉/内容区。
- **路径别名**：`@/*` → `app/src/*`。

### 7.4 前端实现约束（源自 V2 §6.2）

- 新增全局认证/权限上下文（如 `AuthProvider` + `useAuth` / `hasPermission`），放置于路由外层。
- `AuthGuard` 升级为：未登录 → `/login`；已登录但权限未加载 → 加载占位；权限不足 → 403 页面。
- 新增 403 页面组件（如 `app/src/pages/Forbidden.tsx`）并注册路由。
- `DashboardLayout` 菜单配置增加 `permission` 字段并过滤；各页面操作按钮使用统一的权限判断（Hook 或 `<Can permission="...">` 包装组件）。
- `services/api/client.ts` 更新 401/403 处理；`services/api/auth.ts` 的登录/验证码请求保持独立错误处理；`authService` 增加获取当前用户（含角色、权限）的方法，Mock 与 API 两侧均需实现。
- Mock 服务：`mockAuthService` 返回 Mock 当前用户（含全部 48 条权限码），保证 Mock 模式可用。
- 各业务页面的操作按钮接入权限判断，同时补齐写操作失败时的用户可见错误提示（见 FR-4.5）。
- 系统管理页面的 Mock 分支不受影响；模型测试页（`model/Test.tsx` 直接请求不存在的 `/api/v1/chat/stream`）本版本不修改其请求逻辑。
- `apiSystemService.getCurrentUser` 等调用方类型需同步扩展为新的当前用户结构（保留原字段，向下兼容）。

### 7.5 环境搭建与构建命令

> 首次搭建步骤（创建 Python 环境、安装依赖、复制 `.env.example` 为 `.env`、`npm install` 等）与配置项说明详见 `README.md` 与 `.env.example`。核心命令如下：

- 一键启动（前后端+数据库）：`start.bat`。
- 后端开发服务器：`uvicorn src.main:app --port 8080 --reload`。
- 前端开发服务器：`cd app && npm run dev`（本机执行策略禁 npm.ps1 时用 `npm.cmd run dev`）。
- 数据库迁移：`alembic revision --autogenerate` / `alembic upgrade head`。
- 可选基础设施：`docker compose -f docker/docker-compose.yaml up -d`。

---

## 八、数据模型

### 8.1 后端 ORM 模型（已实现）

| 表名 | 模型类 | 关键字段 |
|------|--------|---------|
| `users` | `User` | username, email, hashed_password, is_active, is_superuser, last_login, roles(M:N) |
| `roles` | `Role` | code, name, description, permissions(M:N) |
| `permissions` | `Permission` | code, name, description |
| `user_roles` | 关联表 | user_id, role_id（复合主键） |
| `role_permissions` | 关联表 | role_id, permission_id（复合主键） |
| 业务模型 | Agent/AgentVersion/LLMModel（接口称 Model）/ModelProvider/Prompt/PromptVersion/KnowledgeBase/Document/Segment/Tool 等 | 见各模块 `model.py` |

关系：`users ──M:N──> roles ──M:N──> permissions`，关联关系使用 `lazy="selectin"` 立即加载。

### 8.2 前端类型定义（对应业务模型）

> 已对接真实后端的业务模块，页面使用 `app/src/services/api/<module>.ts` 导出的类型（经 `services/<module>.ts` 桶文件或直接自 `api/` 导入；字段为 snake_case，与后端 Pydantic Schema 对齐）；V1 遗留的 `app/src/services/types/` 下 camelCase 类型仅用于尚未实现后端的模块（对话日志、数据统计、工作台、系统管理扩展）与 Mock 数据。分页返回统一为 `PageResult<T>`：`items`、`total`、`page`、`page_size`。

**Agent**（`api/agent.ts`）：`AgentRead`（id, name, description, type, status, model_id, config, success_rate, call_count_7d, version, created_by, created_at, updated_at）、`AgentVersionRead`（id, agent_id, version, config, changelog, is_current, published_by, published_at）。

**Model / Provider**（`api/model.ts`）：`ModelRead`（id, name, model_id, provider_id, provider_name, capabilities[], context_length, status, input_price, output_price, currency, is_default, description）、`ProviderRead`（id, name, type, status, endpoint, api_key, description, model_count）。

**Prompt**（`api/prompt.ts`）：`PromptRead`（id, name, description, category, tags[], content, variables[], version, status, created_by）、`PromptVariableSchema`（name, type, description, default_value, required）、`PromptVersionRead`（id, prompt_id, version, content, changelog, is_current, published_by, published_at）。

**Knowledge**（`api/knowledge.ts`）：`KnowledgeBaseRead`（id, name, description, status, document_count, segment_count, embedding_model, chunk_size, chunk_overlap, chunk_method, retrieval_strategy, top_k, similarity_threshold, created_by, created_at, updated_at）、`DocumentRead`（id, knowledge_base_id, file_name, file_type, file_size, minio_path, status, segment_count, word_count, error_message, uploaded_by, uploaded_at, processed_at）、`SegmentRead`（id, knowledge_base_id, document_id, content, word_count, token_count, position, hit_count, created_at, updated_at）、`KnowledgeBaseConfig`（embedding_model, chunk_size, chunk_overlap, chunk_method, retrieval_strategy, top_k, similarity_threshold）、`RetrievalTestResult`（segment_id, document_id, document_name, content, score, position）。

**Tool**（`api/tool.ts`）：`ToolRead`（id, name, description, type, status, config, function_definition, call_count_7d, success_rate, avg_latency, created_by）。

**Conversation**（`types/conversation.ts`，V1 遗留类型）：`Conversation`（id, agentId, agentName, turnCount, totalTokens, totalCost, satisfaction）、`ConversationTurn`（role, content, trace）、`TurnTrace`（steps[], inputTokens, outputTokens）。

**Analytics / Dashboard**（`types/analytics.ts`、`types/dashboard.ts`，V1 遗留类型）：`AnalyticsOverview`、`DailyStats`、`CostAnalysis`、`Evaluation`；`DashboardStats`、`TrendData`、`AgentRanking`、`Alert`。

**Auth**（`api/auth.ts`）：`LoginRequest`、`TokenResponse`、`CaptchaResponse`、`CurrentUser`（id, username, email, is_active, is_superuser, roles[{id, code, name}], permissions[]；对应 `/users/me` 返回）。

**System / 用户角色权限**（`api/system.ts`，真实后端）：`BackendUser`（id, username, email, is_active）、`BackendUserWithRoles`（extends BackendUser + roles）、`BackendRole`（id, code, name, description, permissions[]）、`BackendPermission`（id, code, name, description）。V1 遗留 `types/system.ts` 类型仅用于 Mock 分支与尚未实现后端的系统管理页面。

**System 扩展**（`types/system.ts`，V1 遗留类型）：`User`、`Role`、`Permission`、`ApiKey`、`AuditLog`、`AlertRule`、`SystemAlert`（告警页使用）、`ActiveAlert`、`SystemSettings`。

---

## 九、非功能需求

| 类别 | 要求 |
|------|------|
| 安全性 | 后端为唯一安全边界，前端隐藏不能替代后端校验；所有非公开接口强制认证；权限判定实时读取数据库，角色/权限变更下次请求生效；不在前端存储敏感信息（`permissions` 列表非敏感）。 |
| 性能 | 权限计算复用现有 `selectin` 预加载的用户、角色、权限数据，不产生逐条懒加载或 N+1 查询；相比 V1 每请求的固定查询开销为认证所需的用户及其角色/权限加载，不引入额外缓存层。 |
| 兼容性 | 所有既有接口路径、请求体、响应结构保持兼容；`/users/me` 仅新增字段；既有业务错误码不变；Mock 模式保持可用。 |
| 易用性 | 403 页面说明清晰并可返回首页；前端不展示无权按钮，避免误操作。 |
| 可维护性 | 权限码清单以后端 `init_data.py` 与本文档 FR-3.2 为准，新增接口时必须同步新增权限码并登记到映射表；前端菜单/路由/按钮权限集中配置，禁止在页面散落硬编码字符串。 |
| 可测试性 | 后端可用 pytest 覆盖认证/授权关键路径；前端可通过管理员与运营人员账号手工验收。 |

---

## 十、验收标准

### 10.1 认证

| 编号 | 场景 | 预期结果 |
|------|------|---------|
| AC-A1 | 未携带 token 调用 `GET /api/v1/agents` | `code=401`，`message="未登录或 token 已过期"` |
| AC-A2 | 携带伪造/过期 token 调用任意业务接口 | `code=401` |
| AC-A3 | 被禁用账号（`is_active=false`）已签发 token 调用接口 | `code=401`，`message="账号已被禁用"` |
| AC-A4 | 未登录调用 `GET /health`、`GET /api/v1/captcha`、`POST /api/v1/captcha`、`POST /api/v1/auth/login` | 正常响应（公开接口） |
| AC-A5 | 登录成功返回 token；携带 token 调用 `/users/me` | 返回 id、username、email、is_active、is_superuser、roles、permissions |
| AC-A6 | 前端持有已过期 token 访问任意页面或触发任意接口 | 自动清除本地 token 与权限缓存并跳转 `/login` |
| AC-A7 | 退出登录 | 清除 token 与缓存，跳转 `/login`，再访问受保护路由回登录页 |

### 10.2 授权（后端）

| 编号 | 场景 | 预期结果 |
|------|------|---------|
| AC-B1 | 仅需登录的接口（`/users/me`） | 任意启用状态的登录用户可访问，不受权限码限制 |
| AC-B2 | 超级管理员 `admin` 调用任意受保护接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/agents`、`GET /api/v1/knowledge-bases` 等只读接口 | 200 正常返回 |
| AC-B4 | `operator` 调用 `POST /api/v1/agents`、`PUT /api/v1/roles/{id}/permissions`、`DELETE /api/v1/users/{id}`、`POST /api/v1/knowledge-bases/{id}/documents` | 均返回 `code=403`，`message="无权限执行该操作"` |
| AC-B5 | 自定义角色仅勾选 `agent:create`，用户绑定后创建 Agent | 创建成功；调用 `GET /agents` 返回 `code=403` |
| AC-B6 | 管理员移除某角色的 `agent:create` 权限后，该角色用户不重新登录直接再次创建 Agent | 返回 `code=403` |
| AC-B7 | 用户同时绑定角色 A（含 `agent:list`）与角色 B（含 `prompt:create`） | 可查看 Agent 列表、可创建 Prompt；其余无权限操作返回 403 |
| AC-B8 | 登录用户访问不存在/无权限的资源接口（如 `DELETE /api/v1/models/{id}`） | 无权限时优先返回 403；有权限但资源不存在时沿用原业务错误 |
| AC-B9 | `/users/me` 对超级管理员返回 | `permissions` 包含 FR-3.2 全部 48 条权限码（及管理员自行新增的权限码） |
| AC-B10 | `/users/me` 对普通用户返回 | `permissions` 为其角色权限并集（去重），不含无权限的码 |
| AC-B11 | 逐一核对后端全部已注册路由 | 除 FR-1.3 公开接口与 FR-1.4 仅登录接口外，每条路由均声明了权限码，不存在未保护接口 |

### 10.3 前端权限控制

| 编号 | 场景 | 预期结果 |
|------|------|---------|
| AC-C1 | `operator` 登录 | 侧边栏显示工作台、Agent管理、模型管理、Prompt管理、知识库、工具管理、对话日志、数据统计及系统管理下各菜单（只读可见）；Agent 列表无「新建 Agent」「删除」按钮，详情无「编辑」按钮 |
| AC-C2 | 自定义角色无 `tool:list` 的用户登录 | 侧边栏不显示「工具管理」；地址栏直接访问 `/tools` 显示 403 页面，且不发业务数据请求/不渲染列表 |
| AC-C3 | 用户仅有 `agent:list` 无 `agent:create` | 直接访问 `/agents/create` 显示 403 页面；列表中无「新建 Agent」按钮 |
| AC-C4 | 用户无 `knowledge:upload` 访问知识库详情 | 不显示「上传文档」按钮；无 `knowledge:test` 时「检索测试」入口不可见，直接访问 `/knowledge/{id}/test` 进入 403 页面 |
| AC-C5 | 用户无 `user:create` 但有 `user:list` 访问用户管理 | 可查看用户列表，不显示「添加用户」「删除」「分配角色」按钮（按各自权限码） |
| AC-C6 | 权限已在后端被收回但页面仍停留在旧界面，用户点击删除按钮（若仍可见） | 后端返回 403，前端提示「无权限执行该操作」，不退出登录、操作不生效 |
| AC-C7 | 刷新页面或直接打开有权限的站内 URL | 先加载当前用户权限后正常渲染；无权限时进入 403 页面 |
| AC-C8 | 403 页面 | 显示无权限说明与「返回首页」按钮，点击回到 `/` |
| AC-C9 | Mock 模式（`VITE_USE_MOCK` 未设为 `'false'`）登录 | 正常进入，全部菜单与按钮可见，页面行为与 V1 一致 |
| AC-C10 | 以管理员登录 | 所有页面、菜单、按钮与 V1 行为一致，原有业务流程回归通过 |

### 10.4 权限数据初始化

| 编号 | 场景 | 预期结果 |
|------|------|---------|
| AC-D1 | 全新数据库执行 `init_data.py` | 创建 48 条权限码；`admin` 角色绑定全部 48 条；`operator` 角色绑定 9 条只读权限；`admin` 用户 `is_superuser=true`；创建演示账号 `operator`（密码 `123456`，`is_superuser=false`，绑定 `operator` 角色） |
| AC-D2 | V1 已有数据库手动执行 `python init_data.py` | 5 条通配符权限码（`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`）及其在 `role_permissions` 中的关联行被移除（无残留关联行）；48 条权限码补齐且名称/描述与 FR-3.2 一致；`admin` 角色补齐全部；`operator` 角色补齐 9 条只读；演示账号 `operator` 被创建；现有用户、角色、业务数据（Agent/模型/Prompt/知识库/工具）数量与内容不变 |
| AC-D3 | 连续执行 `init_data.py` 两次 | 无重复权限码、无重复关联；第二次执行不改变第一次的结果 |
| AC-D4 | 管理员在角色管理中给 `operator` 追加 `tool:create` 后重新执行初始化 | 追加的权限保留；缺失的默认只读权限被补齐；不回收已有权限 |
| AC-D5 | 管理员创建自定义权限码 `report:export` 并分配角色 | 重新执行初始化不会删除该自定义权限码 |
| AC-D6 | 在权限管理页删除一条自定义权限码（已被某角色绑定） | 权限及其 `role_permissions` 关联行一并删除，无残留关联；该权限码从角色与用户 `permissions` 中消失，对应授权即失效（若删除的是 48 条默认权限码之一，则该角色用户下一次请求立即失去对应接口访问能力） |

### 10.5 业务模块回归

| 编号 | 场景 | 预期结果 |
|------|------|---------|
| AC-E1 | 管理员对各业务模块按实际能力执行回归：Agent（CRUD、分页搜索、启停、版本发布/回滚）、模型与供应商（CRUD、连接测试）、Prompt（CRUD、版本发布/回滚）、知识库（CRUD、文档上传/重试/删除、分段管理、配置保存、检索测试）、工具（CRUD、启停、测试） | 行为与 V1 一致，功能正常 |
| AC-E2 | 管理员管理用户/角色/权限（增删改查、分配角色、分配权限） | 行为与 V1 一致，功能正常 |

---

## 十一、风险、假设与遗留说明

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 权限码清单在文档（§6.3/§6.5/附录A 多处）、后端种子、前端路由/按钮三处出现，存在不一致风险 | 以 FR-3.2 为唯一定义（文档内部以 §6.3 为准）；实现后用 AC-B11 与前端逐页面核对；后续新增接口时按 §7.2「新增接口与权限码的维护步骤」同步登记。 |
| R2 | V1 的 `last_login` 写入使用本地时间，JWT `exp` 使用 UTC，不影响本版本功能 | 不在本版本修改。 |
| R3 | 现有 token 有效期 30 分钟且无刷新机制，用户操作中可能被要求重新登录 | 本版本接受；重新登录后继续操作。 |
| R4 | 权限校验实时查库，角色/权限调整立即生效，但高并发场景未做缓存优化 | 本版本数据规模小，可接受；后续按需引入缓存。 |
| R5 | 部分页面（模型创建、用户分配角色等）依赖其他资源的只读权限码（见 FR-4.4 说明），自定义角色需同时授予关联读权限 | 在角色配置时由管理员保证；PRD 已记录组合约束。 |
| R6 | 未实现后端的页面（工作台、对话日志、数据统计、API密钥、审计、告警、系统配置）本版本仅要求登录；这些模块没有后端路由，非 Mock 模式下页面内请求会失败，仅作演示 | 不涉及后端越权；后端落地时再纳入权限码。 |
| R7 | 管理员手动创建的非清单权限码无对应接口，不会生效 | 页面保留格式提示，PRD 说明其用途仅作扩展预留。 |
| R8 | 权限码删除需同时清理 `role_permissions` 关联行，SQLite 默认不启用外键约束，若沿用现有外键级联的假设会产生残留关联行；权限码删除后用户可能立即失去访问能力 | 服务层显式删除关联行或启用外键约束（AC-D2/AC-D6 验证）；权限管理页删除时保留现有二次确认提示。 |
| R9 | 模型测试页（`model/Test.tsx`）直接请求后端不存在的 `/api/v1/chat/stream`，且未走统一 `apiClient`、token 读取键名与项目不一致 | 属 V1 遗留演示代码，本版本不修改功能，仅按路由权限 `model:list` 控制访问；后续实现模型对话接口时统一整改。 |

---

## 十二、附录

### 附录A：权限码清单（FR-3.2 唯一定义，共 48 条）

| 权限码 | 名称 | 权限码 | 名称 |
|--------|------|--------|------|
| `user:list` | 查看用户 | `user:create` | 创建用户 |
| `user:update` | 修改用户 | `user:delete` | 删除用户 |
| `role:list` | 查看角色 | `role:create` | 创建角色 |
| `role:update` | 修改角色 | `role:delete` | 删除角色 |
| `role:assign` | 分配角色权限 | | |
| `permission:list` | 查看权限 | `permission:create` | 创建权限 |
| `permission:update` | 修改权限 | `permission:delete` | 删除权限 |
| `provider:list` | 查看供应商 | `provider:create` | 创建供应商 |
| `provider:update` | 修改供应商 | `provider:delete` | 删除供应商 |
| `provider:test` | 测试供应商连接 | | |
| `model:list` | 查看模型 | `model:create` | 创建模型 |
| `model:update` | 修改模型 | `model:delete` | 删除模型 |
| `prompt:list` | 查看 Prompt | `prompt:create` | 创建 Prompt |
| `prompt:update` | 修改 Prompt | `prompt:delete` | 删除 Prompt |
| `prompt:publish` | 发布 Prompt | `prompt:rollback` | 回滚 Prompt 版本 |
| `agent:list` | 查看 Agent | `agent:create` | 创建 Agent |
| `agent:update` | 修改 Agent | `agent:delete` | 删除 Agent |
| `agent:status` | 启停 Agent | `agent:publish` | 发布 Agent 版本 |
| `agent:rollback` | 回滚 Agent 版本 | | |
| `knowledge:list` | 查看知识库 | `knowledge:create` | 创建知识库 |
| `knowledge:update` | 修改知识库 | `knowledge:delete` | 删除知识库资源 |
| `knowledge:upload` | 上传文档 | `knowledge:retry` | 重试文档处理 |
| `knowledge:test` | 检索测试 | | |
| `tool:list` | 查看工具 | `tool:create` | 注册工具 |
| `tool:update` | 修改工具 | `tool:delete` | 删除工具 |
| `tool:status` | 启停工具 | `tool:test` | 测试工具 |

**内置角色默认权限**：

| 角色 | 默认权限 |
|------|---------|
| `admin` | 全部 48 条权限码 |
| `operator` | 只读 9 条：`user:list`、`role:list`、`permission:list`、`provider:list`、`model:list`、`prompt:list`、`agent:list`、`knowledge:list`、`tool:list` |

### 附录B：API 接口数量汇总（76 条 `/api/v1` + 1 条 `/health`）

| 分类 | 数量 | 说明 |
|------|------|------|
| 公开接口 | 3 | `GET /api/v1/captcha`、`POST /api/v1/captcha`、`POST /api/v1/auth/login`（另 `/health` 公开，不属于 `/api/v1`） |
| 仅需登录接口 | 1 | `GET /api/v1/users/me` |
| 需权限码接口 | 72 | 见 §6.3 各模块接口映射 |
| **合计** | **76** | 另有公开的 `GET /health` |

> 逐条接口与权限码的对应关系见 §6.3「权限码清单与接口映射」。

### 附录C：版本对照表

| 能力 | V1 现状 | V2 目标（已实现） | V3（本全量基线） |
|------|---------|------------------|-----------------|
| 登录（验证码 + 密码 + JWT） | 已实现 | 沿用 | 沿用（FR-1.1） |
| 登录态校验覆盖范围 | 仅 `/users/me` 与知识库上传文档接口 | 除公开接口外全部接口 | 全量接口（FR-1.2） |
| 接口级权限校验 | 无 | 全部业务接口声明权限码，统一校验 | 统一校验（FR-2） |
| 超级管理员放行 | 无 | `is_superuser` 直接放行 | 放行（FR-2.3） |
| 多角色权限并集 | 无 | 支持 | 支持（FR-2.4） |
| 未登录/无权限错误区分 | 仅 401，且前端只认 HTTP 401 | 401 未认证 / 403 无权限，前端统一处理 | 统一处理（FR-2.5/FR-4.5） |
| 权限码种子数据 | 12 条，含 5 条通配符，缺多个模块 | 48 条，统一 `资源:操作` | 48 条（FR-3.2） |
| 存量数据库升级 | 初始化仅在用户表为空时执行 | 权限同步独立且幂等，可重复执行补齐 | 幂等补齐（FR-3.4） |
| 前端菜单权限 | 无 | 按权限显隐 | 按权限显隐（FR-4.2） |
| 前端路由权限 | 仅检查 token 是否存在 | 登录 + 路由权限，403 页面 | 登录 + 权限 + 403（FR-4.3） |
| 前端按钮权限 | 无 | 按权限显隐 | 按权限显隐（FR-4.4） |
| 当前用户接口 | 仅基础用户字段 | 增加 `is_superuser`、`roles`、`permissions` | 扩展结构（FR-2.7） |
| 业务模块 | CRUD/版本/知识库上传与检索等已实现 | 管理员账号下行为不变 | 行为不变（§6.5） |
| 智能助手 | 无 | V3 规划 | V4 规划（§5.4） |

### 附录D：设计文档索引

| 文件 | 内容 |
|------|------|
| `app/docs/00-架构总览.md` | 系统架构、路由、技术栈、数据服务层设计、开发约定 |
| `app/docs/01-工作台.md` | Dashboard 数据大盘设计 |
| `app/docs/02-Agent管理.md` | Agent 全生命周期管理设计 |
| `app/docs/03-模型管理.md` | 模型和供应商管理设计 |
| `app/docs/04-Prompt管理.md` | Prompt 工程化管理设计 |
| `app/docs/05-知识库管理.md` | RAG 知识库全流程设计 |
| `app/docs/06-工具管理.md` | 工具注册和编排设计 |
| `app/docs/07-对话日志.md` | 对话记录和链路追踪设计 |
| `app/docs/08-数据统计.md` | 用量、费用、效果评估设计 |
| `app/docs/09-系统管理.md` | 用户、角色、安全、审计设计 |
| `app/docs/10-API接口规范.md` | 完整接口定义、Mock 层设计、切换方案 |
| `app/docs/知识库文档管理使用指南.md` | 知识库文档管理使用指南 |
| `app/docs/账户功能说明.md` | 账户（个人资料/设置）功能说明 |
| `app/docs/布局设计说明.md` | 布局设计说明 |
| `app/docs/删除确认对话框更新说明.md` | 删除确认对话框更新说明 |

---

## 十三、变更记录

| 版本 | 日期 | 说明 |
|------|------|------|
| V1.0 | 2026-03 | 项目说明书：产品概述、架构、数据模型、业务模块定义、开发约定。 |
| V2.0 | 2026-12-17 | 增量 PRD：RBAC 权限管理（认证 + 接口级授权 + 前端菜单/路由/按钮级控制 + 权限码体系与存量升级）。智能助手列为后续规划。 |
| V3.0 | 2026-12-18 | **全量 PRD**：整合 V1 项目说明书与 V2 RBAC 需求，形成单一全量需求基线；调整章节编号与交叉引用；智能助手顺延为 V4 规划。 |
