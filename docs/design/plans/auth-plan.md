# 认证模块设计计划书（auth）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按 PRD V2 FR-1 完成后端认证链路（验证码、登录、JWT 签发与校验、统一 401 语义）与前端会话处理（登录页、token 存储、401 清态跳转、退出登录）的设计，保证除公开接口外所有后端接口必须先通过认证。

**Architecture:** 后端 `src/modules/captcha`（Redis/fakeredis 存验证码，5 分钟过期）与 `src/modules/auth`（校验验证码 → 用户存在 → 账号启用 → bcrypt 密码 → 更新 `last_login` → HS256 JWT 30 分钟）构成认证入口；`src/core/deps.py:get_current_user` 统一解析 Bearer token 并映射为 `code=401` 信封。前端 `Login.tsx` 调用公开接口获取验证码并登录，`services/api/client.ts` 统一处理业务码 401：清除本地 token 与用户缓存并跳转 `/login`。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、fakeredis、PyJWT（HS256）、bcrypt（`password_utils`）、Pillow/`captcha` 生成验证码图片；前端 React 19 + TypeScript + React Router v7。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（§1.1、FR-1.1~FR-1.6、FR-4.5、§6.1、AC-A1~A7）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（S4、I6）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 1、5、6）。

## 全局约束

- 认证先于授权：未登录访问需要权限的接口返回 `code=401` 而非 `code=403`。
- 公开接口（无需 token）仅：`GET /health`、`GET /api/v1/captcha`、`POST /api/v1/captcha`、`POST /api/v1/auth/login`。
- 仅需登录、不需要权限码：`GET /api/v1/users/me`；前端 `/profile`、`/settings` 仅要求登录。
- 统一响应：HTTP 200 + `{"code","message","data"}`；未认证 `code=401`，缺省 `message="未登录或 token 已过期"`；用户不存在 `"用户不存在"`；禁用 `"账号已被禁用"`。
- 登录业务错误码沿用 V1：`10001`、`10002`、`10003`、`10004`，本版本不调整。
- token 有效期 30 分钟（UTC `exp`），不提供 refresh token、不做 token 吊销/黑名单、不新增服务端登出接口。
- 前端必须依据响应体 `code` 判断 401（兼顾 HTTP 401）；权限/用户信息仅存内存，不写入 localStorage（localStorage 只存 `access_token`）。
- 本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **缺失/畸形 Authorization 头**：必须返回 HTTP 200 信封 `code=401`，不得由 FastAPI `OAuth2PasswordBearer` 默认返回 HTTP 401 `{"detail": ...}` → Task 1。
2. **token 过期/签名非法/用户不存在/账号被禁用**：均返回 `code=401` 且提示语正确；前端自动清态跳登录 → Task 1、Task 4、AC-A2/A3/A6。
3. **登录页收到 401**：`apiClient` 在 `window.location.pathname === '/login'` 时不重复跳转，避免刷新循环 → Task 3。
4. **已登录用户访问 `/login`**：直接跳转首页（沿用 V1）→ Task 2 登录页设计。
5. **验证码一次性使用**：校验成功后立即删除 Redis key；过期/不存在与错误使用不同错误码 → Task 1 设计核对。
6. **退出登录后已签发 token 在 30 分钟内仍有效**：PRD 明确接受，前端清 token 与用户缓存并跳 `/login` → Task 3。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/captcha/{api,service,schema}.py`、`src/modules/auth/{api,service,schema}.py`、`src/utils/jwt_utils.py`、`src/core/deps.py`、`src/core/exceptions.py` |
| 前端代码 | `app/src/pages/Login.tsx`、`app/src/services/api/auth.ts`、`app/src/services/mock/auth.ts`、`app/src/services/auth.ts`、`app/src/services/api/client.ts`、`app/src/components/AuthGuard.tsx`、`app/src/layouts/DashboardLayout.tsx`（退出登录） |
| 本版本范围 | 认证流程保持对外契约不变；统一 401 信封；前端 401 引导；登录页交互；`getCurrentUser` 方法扩展（与 `frontend-plan.md` 协作） |
| 不在范围 | 登录失败次数限制、密码策略升级、refresh token、token 吊销、SSO/LDAP、第三方登录、字段级审计日志 |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 |
|------|------|
| `captcha/service.py` | 生成 4 位验证码（去除易混字符），键为 `captcha:<uuid>` 存入 Redis/fakeredis，TTL 5 分钟；返回 `key` + base64 PNG 图片；校验时读取、比对（忽略大小写）、成功后删除 key |
| `auth/service.py` | `AuthService.login(data)`：校验验证码 → 按用户名查用户（不存在 `10002`）→ `is_active`（禁用 `10004`）→ bcrypt 校验密码（错误 `10003`）→ 更新 `last_login` → 签发 JWT |
| `utils/jwt_utils.py` | `encode_jwt(payload)`：HS256，`exp = now(UTC)+30min`，`iat`；`verify_jwt(token)`：区分过期与非法 token；`oauth2_scheme` 使用 `auto_error=False` |
| `core/deps.py` | `get_current_user`：无 token / 解析失败 / 用户不存在 / 禁用均抛 `BizException(401)`；认证通过返回 `User`（`roles`、`permissions` 由 `selectin` 预加载） |
| `core/exceptions.py` | `BizException` 处理器返回 HTTP 200 信封；401/403 常量 |
| `Login.tsx` | 登录表单：用户名、密码、验证码输入 + 验证码图片（点击刷新）；错误提示区；提交 loading；成功后保存 token 并跳转 `/` |
| `services/api/auth.ts` | `getCaptcha()`、`login(data)`（保存 token）、`getCurrentUser()`（`GET /users/me`）、`logout()`、`isLoggedIn()`；登录/验证码请求不携带 token、独立错误处理 |
| `services/mock/auth.ts` | Mock 验证码固定 key；Mock 登录写入 `access_token` 与 `localStorage.user`；`getCurrentUser` 返回全部 48 条权限码 |
| `services/api/client.ts` | 业务码/HTTP 401：清除 `access_token` 与 `localStorage.user`，非 `/login` 时跳转 `/login`；403 不清登录态 |
| `components/AuthGuard.tsx` | 无 token 重定向 `/login`（V2 升级为与 `AuthContext`/`RequirePermission` 协作，见 `frontend-plan.md`） |

### 2.2 登录时序

```mermaid
sequenceDiagram
    participant U as 用户（Login.tsx）
    participant API as 后端 /api/v1
    participant CACHE as fakeredis
    participant DB as SQLite users
    U->>API: GET /captcha
    API->>CACHE: SET captcha:<uuid> = code EX 300
    API-->>U: {key, image(base64)}
    U->>API: POST /auth/login {username, password, captcha_key, captcha_code}
    API->>CACHE: GET/DEL captcha:<key>
    alt 验证码不存在/过期
        API-->>U: code=10001
    else 验证码错误
        API-->>U: code=10002
    else 用户不存在
        API-->>U: code=10002
    else 账号禁用
        API-->>U: code=10004
    else 密码错误
        API-->>U: code=10003
    else 成功
        API->>DB: UPDATE last_login
        API-->>U: {access_token, token_type:"bearer"}
        U->>U: localStorage.access_token = token，跳转 /
    end
```

### 2.3 认证校验时序（每个受保护请求）

```mermaid
sequenceDiagram
    participant FE as 前端 apiClient
    participant API as 业务接口
    participant AUTH as get_current_user
    participant DB as SQLite
    FE->>API: 请求 + Authorization: Bearer <token>
    API->>AUTH: 解析 oauth2_scheme（auto_error=False）
    AUTH->>AUTH: token 为空 / verify_jwt 失败
    alt 无 token 或校验失败
        AUTH-->>FE: HTTP 200 {code:401, message:"未登录或 token 已过期"}
        FE->>FE: 清除 token 与 localStorage.user，跳转 /login（非 /login 时）
    else 解析成功
        AUTH->>DB: db.get(User, sub)（selectin 预加载 roles→permissions）
        alt 用户不存在
            AUTH-->>FE: code=401 "用户不存在"
        else is_active=false
            AUTH-->>FE: code=401 "账号已被禁用"
        else 通过
            AUTH-->>API: User
            API-->>FE: 交由 require_permission / 业务处理
        end
    end
```

### 2.4 认证错误码与提示

| 业务码 | 提示信息 | 触发场景 | 来源 |
|--------|----------|----------|------|
| 10001 | 验证码不存在或已过期 | `captcha_key` 不存在或已过期 | 登录接口 |
| 10002 | 验证码错误 | 验证码不匹配（忽略大小写后仍不同） | 登录接口 |
| 10002 | 用户不存在 | 用户名查询不到 | 登录接口（与验证码错误复用） |
| 10003 | 密码错误 | bcrypt 校验失败 | 登录接口 |
| 10004 | 用户已被禁用 | `is_active=false` | 登录接口 |
| 401 | 未登录或 token 已过期 | 无 Authorization 头、Bearer 格式非法、签名非法、已过期 | 任意非公开接口 |
| 401 | 用户不存在 | token 的 `sub` 对应用户不存在 | 任意非公开接口 |
| 401 | 账号已被禁用 | token 对应用户 `is_active=false` | 任意非公开接口 |

### 2.5 前端会话与 401 处理

- token 存储键固定为 `access_token`（`tokenStorage`）；`localStorage.user` 仅 Mock 登录/兼容旧代码使用，401 时一并清除。
- 登录成功后：保存 token → 跳转首页 `/`（不要求回跳登录前页面）→ 主布局内 `AuthProvider` 拉取 `/users/me`（见 `frontend-plan.md`）。
- 退出登录：仅前端清除 token 与用户/权限缓存并跳转 `/login`；不调用服务端接口。
- 401 处理规则（FR-1.5/FR-4.5）：
  - 任意接口响应体 `code=401` 或 HTTP 401：清除本地 token 与缓存的用户/权限信息；若当前路径不是 `/login` 则跳转 `/login`；抛出未认证错误；
  - 登录页、验证码请求不携带 token，不触发 401 跳转逻辑，仅展示自身业务错误码；
  - 登录页在已登录状态访问时直接跳转首页（沿用 V1）。

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class User {
        +int id
        +str username
        +str hashed_password
        +bool is_active
        +bool is_superuser
        +datetime last_login
    }
    class CaptchaSession {
        +str key
        +str code
        +int ttl_seconds
        +校验并销毁()
    }
    class JwtPayload {
        +str sub
        +str username
        +str email
        +datetime exp
        +datetime iat
    }
    User "1" --> "0..*" JwtPayload : 签发
    CaptchaSession ..> User : 登录时校验（非持久关联）
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    USERS {
        bigint id PK
        varchar username UK "50, index"
        varchar hashed_password "255"
        boolean is_active "default true"
        boolean is_superuser "default false"
        datetime last_login "nullable"
        datetime created_at
        datetime updated_at
    }
```

**非关系型存储（Redis/fakeredis）：**

| Key 模式 | Value | TTL | 说明 |
|----------|-------|-----|------|
| `captcha:<uuid>` | 4 位大写字母/数字验证码 | 300 秒 | 校验成功后立即 `DEL`；每次获取生成新 key |

**无持久化的认证数据：**

- JWT 为无状态令牌，不落库；服务端不维护会话表与黑名单。
- 完整 `users` 表字段见 `database-plan.md` 4.1；认证只读写上表所列字段。

## 四、UI 设计（页面设计）

### 4.1 登录页（`/login`）

- **原型文件**：计划新增 `docs/ui/v0_login.html`（单文件 HTML + 内嵌 CSS + 原生 JavaScript，无构建依赖）。
- **布局**：全屏浅灰背景（`--main-bg #F1F5F9`），垂直水平居中登录卡片（宽约 400px、白底、圆角 8px、阴影）；顶部品牌区「辰光 Agent」Logo + 副标题「企业级智能 Agent 管理平台」。
- **表单字段**：
  1. 用户名（`input`，placeholder「请输入用户名」，自动完成 `username`）；
  2. 密码（`password`，placeholder「请输入密码」，自动完成 `current-password`）；
  3. 验证码（`input` placeholder「请输入验证码」+ 右侧 162×54 验证码图片，点击图片或「刷新」按钮重新请求 `GET /captcha`）；
  4. 提交按钮「登录」（全宽主色 `--accent #2563EB`，提交中显示 loading 并禁用）。
- **状态与交互**：
  - 页面加载即请求验证码；验证码请求失败在错误区提示并保留刷新入口；
  - 空值校验在提交前本地提示「请输入用户名/密码/验证码」；
  - 登录失败在表单顶部错误区展示后端 `message`（验证码错误/用户不存在/密码错误/用户已被禁用），不清空已填用户名；
  - 登录成功保存 token 后跳转 `/`；已登录用户访问 `/login` 直接跳转 `/`；
  - Mock 模式（`VITE_USE_MOCK !== 'false'`）：前端本地生成/校验验证码（固定 key、任意用户名密码可登录），不发起真实请求。
- **权限态**：公开页面，无菜单/按钮权限控制。
- **可访问性**：`label` 与输入框关联；错误区 `role="alert"`；对比度满足 WCAG AA。

### 4.2 会话失效与退出登录交互

| 场景 | 交互 |
|------|------|
| 任意接口返回 401 | `apiClient` 清除 token 与 `localStorage.user`，跳转 `/login`；若已在 `/login` 不重复跳转 |
| 侧边栏底部用户下拉「退出登录」 | 清除 token 与用户/权限缓存，跳转 `/login`；再次访问受保护路由由 `AuthGuard` 重定向 `/login` |
| 401 后的登录页 | 不保留任何受保护页面内容；重新登录后进入首页 |
| 加载用户信息期间 | 401 同样清态跳转；非 401 失败显示「用户信息加载失败」+「重试」（见 `frontend-plan.md`） |

## 五、接口与权限映射

| 方法 | 路径 | 权限 | 请求 | 响应 `data` |
|------|------|------|------|-------------|
| GET | `/api/v1/captcha` | 公开 | - | `{key: str, image: base64}` |
| POST | `/api/v1/captcha` | 公开 | `{key, code}` | `bool` |
| POST | `/api/v1/auth/login` | 公开 | `{username, password, captcha_key, captcha_code}` | `{access_token, token_type: "bearer"}` |
| GET | `/api/v1/users/me` | 仅登录（`get_current_user`） | Header `Authorization: Bearer` | `CurrentUserRead`（见 `user-plan.md`） |
| GET | `/health` | 公开 | - | 健康状态 |

- `Authorization` 缺失/非法不返回 HTTP 401，而是统一信封 `code=401`。
- 本模块不新增任何接口；不改变登录请求/响应结构。

## 六、任务拆分与实施步骤

### Task 1: 后端认证统一处理（依赖核心部分）

**Files:**
- Modify: `src/utils/jwt_utils.py`、`src/core/deps.py`、`src/core/exceptions.py`
- Test: `test/test_rbac_core.py`

- [ ] **Step 1:** 将 `oauth2_scheme` 设为 `auto_error=False`；`get_current_user` 在 token 缺失/解析失败时抛 `BizException(401, "未登录或 token 已过期")`；用户不存在抛 `"用户不存在"`；禁用抛 `"账号已被禁用"`。
- [ ] **Step 2:** 确保异常处理器返回 HTTP 200 信封 `{"code":401,"message":...,"data":null}`。
- [ ] **Step 3:** 单测覆盖：缺失 token、畸形 token、过期 token、伪造签名、用户不存在、禁用账号。现状（提交 `3581202`）：`test/test_rbac_core.py` 仅覆盖 `oauth2_scheme.auto_error is False`、权限目录、并集计算与 `require_permission` 放行/拒绝，**上述 `get_current_user` 失败分支尚未直接测试**；随 `rbac-core-plan.md` Task 5 集成测试（AC-A1~A3）补齐或补充单测。状态：**核心实现已完成（提交 `3581202`）；认证失败分支测试待补齐**。

### Task 2: 登录页与认证服务对接

**Files:**
- Modify: `app/src/pages/Login.tsx`、`app/src/services/api/auth.ts`、`app/src/services/mock/auth.ts`、`app/src/services/auth.ts`
- 原型：`docs/ui/v0_login.html`（原型设计交付，由原型工具产出）

- [ ] **Step 1:** 核对登录页交互与四、UI 设计一致：验证码获取/点击刷新、必填校验、业务错误展示、loading、成功后跳转 `/`、已登录访问 `/login` 重定向 `/`。
- [ ] **Step 2:** `apiAuthService.getCurrentUser()` 调用 `apiClient.get('/users/me')` 返回 `CurrentUser`（含 `is_superuser`、`roles`、`permissions`）；`mockAuthService.getCurrentUser()` 返回 Mock 用户 + 全部 48 条权限码；`services/auth.ts` 导出 `CurrentUser` 类型。
- [ ] **Step 3:** `apiAuthService.logout()` 清除 `access_token` 与 `localStorage.user`；Mock 侧一致。
- [ ] **Step 4:** 手工验证 Mock 与真实模式登录流程、错误码提示。状态：**未完成**（`getCurrentUser` 属 `frontend-plan.md` Task 1）。

### Task 3: 全局 401/403 处理与退出登录

**Files:**
- Modify: `app/src/services/api/client.ts`、`app/src/layouts/DashboardLayout.tsx`

- [ ] **Step 1:** `handleResponse` 先解析响应体 JSON；以 `res.status === 401 || json.code === 401` 判定未认证：**先无条件清除** `access_token` 与 `localStorage.user`，再仅当 `window.location.pathname !== '/login'` 时跳转 `/login`，抛出未认证错误（携带业务码/HTTP 状态供 `/users/me` 分流）。
- [ ] **Step 2:** 403 判定 `res.status === 403 || json.code === 403`：普通业务接口不清除登录态，抛出携带 `code=403` 与后端 `message`（缺省「无权限执行该操作」）的错误并派发可见错误提示；`/users/me` 的 401/403 由 `AuthContext.refresh` 按 PRD FR-4.1 清除 token/用户缓存并跳转 `/login`（见 `frontend-plan.md`）。
- [ ] **Step 3:** 登录页/验证码请求保持 `apiAuthService` 独立错误处理，不携带 token。
- [ ] **Step 4:** 退出登录仅前端清 token 与用户/权限缓存并跳 `/login`。状态：**未完成**（与 `frontend-plan.md` Task 1/2 合并实施）。

### Task 4: 认证验收

- [ ] **Step 1:** 集成测试覆盖 AC-A1~A5（`test/test_rbac_api.py`，见 `rbac-core-plan.md` Task 5）。
- [ ] **Step 2:** 手工验收 AC-A6（过期 token 触发跳转）、AC-A7（退出登录）；Mock 模式登录（AC-C9）。
- [ ] **Step 3:** 记录验收结果。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-A1 | 未携带 token 调用 `GET /api/v1/agents` | `code=401`，`message="未登录或 token 已过期"` |
| AC-A2 | 携带伪造/过期 token 调用任意业务接口 | `code=401` |
| AC-A3 | 被禁用账号（`is_active=false`）已签发 token 调用接口 | `code=401`，`message="账号已被禁用"` |
| AC-A4 | 未登录调用 `GET /health`、`GET/POST /api/v1/captcha`、`POST /api/v1/auth/login` | 正常响应（公开接口） |
| AC-A5 | 登录成功返回 token；携带 token 调用 `/users/me` | 返回 id、username、email、is_active、is_superuser、roles、permissions |
| AC-A6 | 前端持有已过期 token 访问任意页面或触发任意接口 | 自动清除本地 token 与权限缓存并跳转 `/login` |
| AC-A7 | 退出登录 | 清除 token 与缓存，跳转 `/login`，再访问受保护路由回登录页 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | `last_login` 写本地时间，JWT `exp` 用 UTC | 不影响 V2 认证判定；PRD 风险 R2，不在本版本修改 |
| R2 | token 30 分钟有效且无刷新机制 | PRD 接受；过期后前端统一引导重新登录 |
| R3 | 退出登录后 token 在有效期内仍可使用 | 本版本不做服务端吊销；前端清除本地状态 |
| R4 | 登录失败次数未限制 | 不在本版本范围；后续安全加固 |
| R5 | Mock 模式登录用户固定拥有全部权限 | 保证 Mock 页面行为与 V1 一致（AC-C9）；真实模式以 `/users/me` 为准 |
| R6 | `10002` 在验证码错误与用户不存在两场景复用 | 沿用 V1 契约，PRD 已说明；前端直接展示后端 message |
