# 前端权限公共模块设计计划书（frontend）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成前端权限公共基础设施设计：登录后拉取 `/users/me` 并在内存维护权限集合；侧边栏菜单按权限过滤；路由守卫升级为「登录 + 权限」并新增 403 页面；API 客户端统一处理业务码 401/403；页面写操作失败展示可见错误提示；Mock 模式兼容全部 48 条权限码。

**Architecture:** 前端为 PC 端 React 19 + TypeScript(strict) + Vite SPA。新增 `AuthContext`（`AuthProvider` / `useAuth`）置于路由外层，登录后调用 `authService.getCurrentUser()` 获取 `CurrentUser`（含 `is_superuser`、`roles`、`permissions`），权限集合仅保存在内存 `Set<string>`；`RequirePermission` 负责加载态、失败重试态、无权态（渲染 `Forbidden` 403 页面）；`DashboardLayout` 菜单配置增加 `permission` 字段并过滤；`services/api/client.ts` 解析响应体 `code` 处理 401/403 并派发 `cg:api-error` 事件，由 `ApiErrorToast` 展示。

**Tech Stack:** React 19、TypeScript（`strict`、`noUnusedLocals`、`noUnusedParameters`）、Vite、React Router v7、Tailwind + shadcn/ui、`lucide-react` 图标；Mock/真实服务通过 `VITE_USE_MOCK !== 'false'` 切换。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-1.5、FR-1.6、FR-2.5、FR-2.7、FR-4.1~FR-4.5、§6.2、AC-A6、AC-A7、AC-C1~C10）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（I5、I9、I10）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 6、7、8、9）。

## 全局约束

- 前后端分离，前端仅面向 PC 浏览器；不设计移动端、鸿蒙、Android、iOS、微信小程序。
- 前端权限集合只保存在内存（Context），**不持久化到 localStorage**；localStorage 只存 `access_token`（`localStorage.user` 为 Mock/旧代码兼容项，401 时一并清除）。
- 后端是唯一安全边界；前端隐藏仅用于体验，不作为安全边界。
- `GET /api/v1/users/me` 是前端权限的唯一数据来源；加载完成前不渲染受保护页面内容。
- 401：先清除 token 与缓存的用户/权限，再仅当当前路径不是 `/login` 时跳转 `/login`；普通业务接口 403：不清除登录态，抛出带后端 `message`（缺省「无权限执行该操作」）的错误并展示提示；**`GET /users/me` 加载失败返回 401/403 时按 PRD FR-4.1 由 `AuthContext.refresh` 清除 token/用户缓存并跳转 `/login`**（网络异常或其他错误则显示「用户信息加载失败」+ 重试）。
- Mock 模式开关实际为 `VITE_USE_MOCK !== 'false'`；Mock 登录用户返回全部 48 条权限码，页面行为与 V1 一致。
- TypeScript 严格模式；新增文件不得新增 lint error/warning，改动文件不得新增 TS 编译错误（以现有基线对比）。
- 本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **直接输入无权 URL 或刷新页面**：权限未加载完成显示「加载中...」，不渲染受保护内容、不发起业务列表请求；无权进入 403 页面 → Task 3/4、AC-C2/C7。
2. **`/login` 页面收到 401**：仍清除本地 token 与 `localStorage.user`，但 `window.location.pathname === '/login'` 时不再跳转，避免循环 → Task 2。
3. **401 与 403 响应体业务码**：后端返回 HTTP 200 + `code=401/403`；必须依据响应体 `code` 判断，同时兼容 HTTP 401/403；普通业务接口 403 只提示错误，`/users/me` 返回 403 由 `AuthContext.refresh` 按 PRD FR-4.1 清态跳登录 → Task 2/3、AC-C6。
4. **`/users/me` 加载失败分流**：401/403 按未认证清 token/用户缓存并跳登录（由 `AuthContext.refresh` 识别 `ApiError.code` 执行）；网络异常或其他错误显示「用户信息加载失败」+ 重试按钮，不渲染受保护页面 → Task 3。
5. **Mock 与真实实现双侧一致**：`mockAuthService` 与 `apiAuthService` 同时提供 `getCurrentUser()`；`services/auth.ts` 导出 `CurrentUser` 类型；`apiSystemService.getCurrentUser` 等调用方类型同步扩展 → Task 1。
6. **超管无前端特殊分支**：后端 `/users/me` 返回全部权限码，前端统一按集合判断 → Task 3。
7. **写操作失败可见提示**：列表页现有 `console.error` 静默失败不允许保留；403 优先展示后端 `message` → Task 5、AC-C6。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 新增文件 | `app/src/services/permissions.ts`、`app/src/contexts/AuthContext.tsx`、`app/src/components/RequirePermission.tsx`、`app/src/components/ApiErrorToast.tsx`、`app/src/pages/Forbidden.tsx` |
| 修改文件 | `app/src/services/api/client.ts`、`services/api/auth.ts`、`services/mock/auth.ts`、`services/auth.ts`、`services/api/system.ts`、`services/system.ts`、`app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx`、各业务页面（见各模块计划书） |
| 本版本范围 | 权限数据获取、Context、菜单过滤、路由守卫、403 页面、API 客户端 401/403、全局错误提示、Mock 兼容、页面按钮权限接入规范 |
| 不在范围 | 移动端响应式适配、国际化、权限集合持久化、token 刷新、前端单元测试框架引入（当前未配置 Vitest/Jest） |

## 二、架构设计

### 2.1 前端分层与文件职责

| 层 | 文件 | 职责 | V2 变化 |
|----|------|------|---------|
| 配置 | `app/src/services/config.ts` | `USE_MOCK = VITE_USE_MOCK !== 'false'`；`API_BASE` | 不变 |
| 权限码常量 | `app/src/services/permissions.ts` | 导出 48 条权限码常量（`ALL_PERMISSION_CODES` 及按资源分组常量，与 PRD FR-3.2 一致）；Mock 与菜单/路由/按钮权限配置统一引用，禁止页面散落硬编码权限字符串 | 新增 |
| 认证服务接口 | `app/src/services/api/auth.ts` | `LoginRequest`、`TokenResponse`、`CaptchaResponse`、`CurrentUser`；`apiAuthService.getCurrentUser()`（`apiClient.get('/users/me')`） | 扩展 `CurrentUser` 与 `getCurrentUser` |
| Mock 认证服务 | `app/src/services/mock/auth.ts` | `mockAuthService.getCurrentUser()` 返回 Mock 用户 + 全部 48 条权限码 + `is_superuser: true` | 扩展 |
| 服务选择 | `app/src/services/auth.ts` | 按 `USE_MOCK` 导出 `authService`；导出 `CurrentUser` 类型 | 扩展 |
| API 客户端 | `app/src/services/api/client.ts` | 注入 `Authorization: Bearer <access_token>`；`handleResponse` 统一解析 401/403/其他错误并派发 `cg:api-error` | 重写 `handleResponse` |
| 系统服务 | `app/src/services/api/system.ts`、`services/system.ts` | `apiSystemService.getCurrentUser()` 返回类型改为 `CurrentUser`；`BackendUser` 保留给其他接口 | 类型同步 |
| 权限上下文 | `app/src/contexts/AuthContext.tsx` | `AuthProvider`、`useAuth()`：`user`、`permissions: Set<string>`、`loading`、`error`、`hasPermission(code?)`、`refresh()` | 新增 |
| 路由守卫 | `app/src/components/AuthGuard.tsx` | 无 token → `/login` | 保持，与 `RequirePermission` 协作 |
| 权限守卫 | `app/src/components/RequirePermission.tsx` | 加载态 / 错误重试态 / 无权态（`<Forbidden />`）/ 有权限渲染 children | 新增 |
| 403 页面 | `app/src/pages/Forbidden.tsx` | 「403 无权限访问」+ 说明 + 「返回首页」按钮 | 新增 |
| 错误提示 | `app/src/components/ApiErrorToast.tsx` | 监听 `cg:api-error` 事件，右上角固定展示 4 秒 | 新增 |
| 路由装配 | `app/src/App.tsx` | 根布局外层 `AuthProvider`；为受保护路由包裹 `RequirePermission`；注册 `/403` | 修改 |
| 布局与菜单 | `app/src/layouts/DashboardLayout.tsx` | 挂载 `ApiErrorToast`；菜单配置增加 `permission` 字段并过滤；系统管理子菜单按可见项渲染；底部用户信息取 `user` | 修改 |
| 业务页面 | `app/src/pages/**` | 操作按钮按权限显隐；写操作失败展示错误提示 | 修改（见各模块计划书） |

### 2.2 权限获取与渲染时序

```mermaid
sequenceDiagram
    participant U as 用户
    participant Router as App / AuthGuard
    participant Ctx as AuthProvider（AuthContext）
    participant Svc as authService.getCurrentUser()
    participant API as GET /api/v1/users/me
    participant Page as RequirePermission + 页面
    U->>Router: 打开站内地址（或刷新）
    Router->>Router: AuthGuard 检查 access_token
    alt 无 token
        Router-->>U: 重定向 /login
    else 有 token
        Router->>Ctx: 渲染 AuthProvider
        Ctx->>Svc: refresh()
        Svc->>API: Authorization: Bearer token
        alt 200 成功
            API-->>Ctx: CurrentUser { roles, permissions, is_superuser }
            Ctx->>Ctx: permissions = new Set(me.permissions)，loading=false
            Ctx->>Page: hasPermission(routePermission)
            alt 有权限
                Page-->>U: 渲染页面内容并加载业务数据
            else 无权限
                Page-->>U: 渲染 Forbidden 403 页面（不发业务数据请求）
            end
        else 401（响应体 code=401 或 HTTP 401）
            API-->>Ctx: code=401
            Ctx->>Ctx: client.ts 清除 token/用户缓存；仅 pathname !== '/login' 时跳转 /login
        else /users/me 返回 403
            API-->>Ctx: code=403（ApiError 携带 code）
            Ctx->>Ctx: AuthContext.refresh 按 FR-4.1 清除 token/用户缓存并跳转 /login
            Note over Ctx: 普通业务接口的 403 由页面捕获并提示，不清登录态
        else 网络异常或其他错误
            API-->>Ctx: 请求失败
            Ctx->>Ctx: error 置为「用户信息加载失败」，loading=false
            Page-->>U: 显示错误提示 + 重试按钮，不渲染受保护内容
        end
    end
```

### 2.3 公共接口契约（无代码描述）

| 产物 | 结构/签名 | 说明 |
|------|-----------|------|
| `CurrentUser` | `{ id: number; username: string; email: string; is_active: boolean; is_superuser: boolean; roles: { id: number; code: string; name: string }[]; permissions: string[] }` | 镜像后端 `CurrentUserRead` |
| `apiAuthService.getCurrentUser()` | `() => Promise<CurrentUser>` | 走 `apiClient.get('/users/me')`，携带 token |
| `mockAuthService.getCurrentUser()` | `() => Promise<CurrentUser>` | 读取 `localStorage.user` 基本信息（缺省 `admin`/`admin@example.com`），`is_superuser: true`，`permissions: [...ALL_PERMISSION_CODES]` |
| `AuthProvider` | `({ children }: { children: React.ReactNode })` | 路由外层提供上下文；挂载时调用 `refresh()` |
| `useAuth()` | 返回 `{ user, permissions: Set<string>, loading, error, hasPermission(code?: string): boolean, refresh(): Promise<void> }` | 在 Provider 外调用抛错 `useAuth must be used within AuthProvider` |
| `hasPermission(code?)` | `code` 为 `undefined`/空字符串时返回 `true`（仅登录）；`user?.is_superuser` 为 `true` 时返回 `true`；否则 `permissions.has(code)` | 页面按钮与布局菜单统一使用 |
| `RequirePermission` | `({ permission?: string; children: React.ReactNode })` | `loading` → 「加载中...」；`error` → 错误提示 + 「重试」按钮；`!hasPermission(permission)` → `<Forbidden />`；否则渲染 children |
| `Forbidden` | 无 props | 显示 403 说明 + 「返回首页」按钮（`useNavigate` 到 `/`） |
| `ApiErrorToast` | 无 props | 监听 `window` 的 `cg:api-error` 事件；显示 4 秒后清除；无错误时不渲染 |
| `ApiError`（`apiClient` 抛出的错误类型） | 继承 `Error`，附带 `code: number \| undefined`（业务码）与 `status: number`（HTTP 状态码） | 供 `AuthContext.refresh` 识别 `/users/me` 的 401/403 与页面区分错误类型 |
| `apiClient.handleResponse` | 内部方法 | 先解析 `res.json()`；按 2.4 规则处理；成功返回 `json.data`（若存在） |

### 2.4 API 客户端 `handleResponse` 规则

| 条件 | 行为 |
|------|------|
| `res.status === 401` 或 `json?.code === 401` | **先无条件**执行 `tokenStorage.remove()`、`localStorage.removeItem('user')`；再仅当 `window.location.pathname !== '/login'` 时跳转 `window.location.href = '/login'`；抛出携带 `code=401`/`status` 的 `ApiError`（消息 `json?.message \|\| '未登录或 token 已过期'`） |
| `res.status === 403` 或 `json?.code === 403` | 不清除登录态；`message = json?.message \|\| '无权限执行该操作'`；派发 `cg:api-error`；抛出携带 `code=403`/`status` 的 `ApiError(message)`（`AuthContext.refresh` 对 `/users/me` 的 403 另按 FR-4.1 清态跳登录） |
| `!res.ok`（其他 HTTP 错误） | 派发错误事件；抛出携带 `status` 的 `ApiError(\`API Error: ${res.status}\`)` |
| 其他非 200 业务码（`json.code !== undefined && json.code !== 200 && json.code !== 0`） | 派发错误事件（`json.message || '请求失败'`）；抛出携带 `code` 的 `ApiError(...)` |
| 成功 | 返回 `json.data !== undefined ? json.data : json` |

- `services/api/auth.ts` 的登录/验证码请求保持独立实现，不携带 token，不触发 401 跳转，仅展示业务错误。
- 401 判断必须读响应体 `code`（后端 HTTP 状态码恒为 200）。

### 2.5 菜单与路由权限映射

**侧边栏菜单（`DashboardLayout`）**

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

- 用户下拉「个人资料」（`/profile`）、「设置」（`/settings`）对所有登录用户可见。
- 系统管理子菜单：过滤后的可见项为空时整块不渲染（本版本 API密钥/审计/告警/系统配置仅登录可见，因此该子菜单对登录用户仍显示，其中用户/角色/权限按权限隐藏）。
- 面包屑使用全量菜单配置，不受权限过滤影响。

**路由守卫（`App.tsx`）**

| 路由 | 所需权限 |
|------|---------|
| `/`、`/profile`、`/settings`、`/conversations`、`/conversations/:id`、`/analytics`、`/analytics/costs`、`/analytics/evaluation`、`/system/api-keys`、`/system/audit`、`/system/alerts`、`/system/settings`、`/403`、`*` | 仅登录（不包裹 `RequirePermission`） |
| `/agents`、`/agents/:id`、`/agents/:id/test`、`/agents/:id/versions`、`/agents/:id/monitor` | `agent:list` |
| `/agents/create` | `agent:create` |
| `/agents/:id/edit` | `agent:update` |
| `/models`、`/models/:id/test` | `model:list` |
| `/models/create` | `model:create` |
| `/models/:id/edit` | `model:update` |
| `/models/providers` | `provider:list` |
| `/prompts`、`/prompts/:id/versions` | `prompt:list` |
| `/prompts/create` | `prompt:create` |
| `/prompts/:id/edit` | `prompt:update` |
| `/knowledge`、`/knowledge/:id`、`/knowledge/:id/documents`、`/knowledge/:id/segments` | `knowledge:list` |
| `/knowledge/create` | `knowledge:create` |
| `/knowledge/:id/test` | `knowledge:test` |
| `/tools`、`/tools/:id` | `tool:list` |
| `/tools/create` | `tool:create` |
| `/system/users` | `user:list` |
| `/system/roles` | `role:list` |
| `/system/permissions` | `permission:list` |

**页面按钮权限**：按 PRD FR-4.4 映射由各业务模块计划书承载（Agent/模型/Prompt/知识库/工具/系统管理）。

### 2.6 Mock 模式兼容

- `USE_MOCK` 为 `true` 时：`authService` 指向 `mockAuthService`；`getCurrentUser()` 返回 `is_superuser: true` 与全部 48 条权限码；`hasPermission` 全部为 `true`，菜单与按钮全部可见，边界行为与 V1 一致（AC-C9）。
- `mockAuthService.login` 保持现有写入 `access_token` 与 `localStorage.user` 的行为。
- 系统管理页面的 Mock 分支不受影响；模型测试页（`model/Test.tsx`）请求逻辑本版本不修改。

## 三、数据库设计

前端无独立关系数据库；以下用概念类图与本地存储模型描述前端权限数据的结构与流向。

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class CurrentUser {
        +number id
        +string username
        +string email
        +boolean is_active
        +boolean is_superuser
        +RoleBrief[] roles
        +string[] permissions
    }
    class RoleBrief {
        +number id
        +string code
        +string name
    }
    class AuthState {
        +CurrentUser or null user
        +Set~string~ permissions
        +boolean loading
        +string or null error
        +hasPermission(code?) boolean
        +refresh() Promise~void~
    }
    class RoutePermission {
        +string path
        +string or undefined permission
    }
    class MenuItem {
        +string path
        +string label
        +string or undefined permission
    }
    class TokenStorage {
        +string key
    }
    CurrentUser "1" --> "0..*" RoleBrief : roles
    AuthState "1" --> "0..1" CurrentUser : user
    AuthState --> RoutePermission : 判断路由权限
    AuthState --> MenuItem : 过滤菜单
    AuthState --> TokenStorage : 读取 token 触发 refresh
    CurrentUser ..> AuthState : permissions 转为 Set
```

### 3.2 物理存储模型（浏览器存储与内存）

| 存储位置 | Key | 值 | 生命周期 | 说明 |
|----------|-----|----|----------|------|
| `localStorage` | `access_token` | JWT 字符串 | 直到主动退出或 401 清除 | 唯一持久化认证信息 |
| `localStorage` | `user` | `{id, username, email, is_active}` JSON | Mock 登录写入 / 401 清除 | 兼容旧代码与 Mock 用户信息，不存权限集合 |
| 内存（React Context） | - | `user: CurrentUser \| null`、`permissions: Set<string>`、`loading`、`error` | 页面刷新即重置 | 权限唯一运行时来源，每次刷新重新请求 `/users/me` |
| `window` 事件 | `cg:api-error` | `CustomEvent<string>` 错误文案 | 瞬时 | API 客户端 → `ApiErrorToast` 的错误提示通道 |

### 3.3 数据映射

| 后端 `CurrentUserRead` 字段 | 前端使用 |
|-----------------------------|----------|
| `id`、`username`、`email` | 侧边栏底部用户区展示 |
| `is_active`、`is_superuser` | `is_superuser` 用于 `hasPermission` 直接放行（超管后端已返回全部权限码，前端无需额外分支，但保留兜底） |
| `roles` | 用户信息展示/调试；权限判断不依赖角色名 |
| `permissions` | 转为 `Set<string>` 存入 `AuthState.permissions`，供菜单、路由、按钮判断 |

## 四、UI 设计（页面设计）

### 4.1 403 无权限页面（新增原型 `docs/ui/v10_403.html`）

| 项 | 规格 |
|----|------|
| 路由 | `/403`；无权限访问任意受保护路由时由 `RequirePermission` 直接渲染 `<Forbidden />`（不跳回首页） |
| 布局 | 保留 `DashboardLayout` 侧边栏与顶栏；内容区垂直水平居中卡片（最大宽度约 480px、白底、圆角 8px、阴影） |
| 内容 | 大号「403」标识；标题「无权限访问」；说明「您没有权限访问此页面」；可附当前请求路径的灰色小字 |
| 操作 | 主按钮「返回首页」→ `/` |
| 数据 | 不展示任何受保护数据；不发起业务列表请求 |
| 权限态 | 仅要求登录；未登录访问 `/403` 由 `AuthGuard` 重定向 `/login` |
| 原型形态 | 单文件 HTML + 内嵌 CSS + 原生 JavaScript；复用 `docs/ui/v9_system.html` 的 `:root` 变量与侧边栏结构；JS 仅实现按钮跳转演示 |

### 4.2 全局状态与交互

| 场景 | 展示/交互 |
|------|-----------|
| 权限加载中 | `RequirePermission` 显示「加载中...」占位（居中文本/骨架），不渲染受保护页面内容 |
| `/users/me` 加载失败（非 401） | 显示「用户信息加载失败」+「重试」按钮（调用 `refresh()`），不渲染受保护页面内容 |
| 401 | 清除 token 与 `localStorage.user`，跳转 `/login`；登录页不重复跳转 |
| 403（接口调用） | 不清除登录态；右上角 fixed toast 显示后端 `message`（缺省「无权限执行该操作」）4 秒；页面级错误提示同步展示；操作不生效 |
| 写操作失败（其他业务错误） | 同样展示可见错误提示，不得仅 `console.error` |
| 退出登录 | 清除 token 与用户/权限缓存，跳转 `/login` |
| 登录成功 | 保存 token → 跳转 `/` → `AuthProvider` 拉取 `/users/me` |
| 已登录访问 `/login` | 直接跳转首页（沿用 V1） |
| Mock 模式 | 全部菜单与按钮可见；不发起真实请求 |

### 4.3 静态原型更新清单

| 原型文件 | V2 调整 |
|----------|---------|
| `docs/ui/v0_login.html`（新增） | 登录页原型：用户名/密码/验证码、点击刷新、错误提示、loading（见 `auth-plan.md`） |
| `docs/ui/v10_403.html`（新增） | 403 无权限页原型 |
| `docs/ui/v1_dashboard.html` | 保持（仅登录） |
| `docs/ui/v2_agents.html` ~ `v6_tools.html` | 在各模块计划书规定的页面补充按钮隐藏态与 403 说明 |
| `docs/ui/v7_conversations.html`、`v8_analytics.html` | 保持（仅登录，后端未实现） |
| `docs/ui/v9_system.html` | 系统管理用户/角色/权限页面补充按钮隐藏态；系统管理子菜单权限隐藏演示 |

- 所有原型保持单文件 HTML + 内嵌 CSS + 原生 JavaScript；视觉变量沿用现有 `docs/ui/*.html` 的 `:root` 定义。

## 五、接口与权限映射

| 接口 | 使用方 | 权限 | 说明 |
|------|--------|------|------|
| `GET /api/v1/users/me` | `AuthContext.refresh` ← `authService.getCurrentUser` | 仅登录 | 返回 `CurrentUser`，前端权限唯一来源 |
| `GET /api/v1/captcha`、`POST /api/v1/captcha`、`POST /api/v1/auth/login` | `Login.tsx` / `apiAuthService` | 公开 | 不带 token，独立错误处理 |
| 其余 72 条业务接口 | 各页面页面内请求 | 对应权限码 | 由 `apiClient` 统一附带 token 并处理 401/403 |

前端不新增后端路由。

## 六、任务拆分与实施步骤

### Task 1: 权限常量与认证服务扩展

**Files:**
- Create: `app/src/services/permissions.ts`
- Modify: `app/src/services/api/auth.ts`、`app/src/services/mock/auth.ts`、`app/src/services/auth.ts`、`app/src/services/api/system.ts`、`app/src/services/system.ts`

**Interfaces:**
- Produces: `ALL_PERMISSION_CODES: string[]`（48 条）；`CurrentUser` 类型；`apiAuthService.getCurrentUser(): Promise<CurrentUser>`；`mockAuthService.getCurrentUser(): Promise<CurrentUser>`；`services/auth.ts` 导出 `CurrentUser`。

- [ ] **Step 1:** 在 `permissions.ts` 写入与 PRD FR-3.2 一致的 48 条权限码数组（9 个资源，可按资源分组导出），供 Mock、菜单/路由/按钮权限配置统一引用，避免页面散落硬编码字符串。
- [ ] **Step 2:** 在 `services/api/auth.ts` 定义 `CurrentUser` 与角色精简类型；`apiAuthService` 导入 `apiClient` 并新增 `getCurrentUser()` 调用 `apiClient.get('/users/me')`。
- [ ] **Step 3:** `mockAuthService.getCurrentUser()` 返回 Mock 用户 + 全部 48 条权限码 + `is_superuser: true`（username/email 取 `localStorage.user`，缺省 `admin`/`admin@example.com`）。
- [ ] **Step 4:** `services/auth.ts` 导出 `CurrentUser`；`apiSystemService.getCurrentUser` 返回类型改为 `CurrentUser`（`BackendUser` 保留给其他接口），`services/system.ts` 同步导出类型。
- [ ] **Step 5:** 验证：`npm run lint` 新增/改动文件无新增问题。状态：**未完成**。

### Task 2: API 客户端统一处理 401/403/错误事件

**Files:**
- Modify: `app/src/services/api/client.ts`

- [ ] **Step 1:** 重写 `handleResponse`：先解析响应体 JSON，按 2.4 规则实现 401 先清 token/用户缓存再按 `pathname !== '/login'` 跳转、403 派发 `cg:api-error` 且不清登录态、其他错误派发事件并抛错、成功返回 `data`；抛出附带 `code`/`status` 的 `ApiError` 类型。
- [ ] **Step 2:** 保留 `tokenStorage`（`access_token`）；登录页/验证码请求不经过 `apiClient`。
- [ ] **Step 3:** 验证：手动构造 401/403 响应场景，确认登录页收到 401 时清 token 但不循环跳转、普通业务接口 403 不退出登录、`/users/me` 401/403 由 `AuthContext` 清态跳登录。状态：**未完成**。

### Task 3: 权限上下文、守卫、403 页面与错误提示组件

**Files:**
- Create: `app/src/contexts/AuthContext.tsx`、`app/src/components/RequirePermission.tsx`、`app/src/components/ApiErrorToast.tsx`、`app/src/pages/Forbidden.tsx`

**Interfaces:**
- Consumes: `tokenStorage`、`authService.getCurrentUser`。
- Produces: `AuthProvider`、`useAuth()`（2.3 契约）、`RequirePermission`、`Forbidden`、`ApiErrorToast`。

- [ ] **Step 1:** 实现 `AuthContext`：`refresh()` 无 token 时清空并结束 loading；有 token 时调用 `getCurrentUser`，成功设置 `user` 与 `permissions = new Set(me.permissions)`；catch 中若错误为 `ApiError` 且 `code` 为 401/403（按 PRD FR-4.1 `/users/me` 加载失败分流）则清除 token 与 `localStorage.user` 并跳转 `/login`（`pathname !== '/login'` 时），否则设置 `error = '用户信息加载失败'`（非 `ApiError` 的网络异常等不直接展示浏览器英文错误文案）；`finally` 置 `loading=false`；挂载时执行一次 `refresh`；`hasPermission` 按 2.3 规则实现；`useAuth` 在 Provider 外调用抛错。
- [ ] **Step 2:** 实现 `RequirePermission`：`loading` 占位；`error` 提示 + 「重试」；无权渲染 `<Forbidden />`；有权渲染 children。
- [ ] **Step 3:** 实现 `Forbidden` 页面（文案 + 「返回首页」按钮）。
- [ ] **Step 4:** 实现 `ApiErrorToast`：注册/清理 `cg:api-error` 监听；右上角 fixed 展示 4 秒自动消失。
- [ ] **Step 5:** 验证：`npm run lint` 新增文件 0 error 0 warning；`npm run build` 新增文件无 `error TS`。状态：**未完成**。

### Task 4: 路由与布局接入权限

**Files:**
- Modify: `app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx`

- [ ] **Step 1:** `App.tsx` 根布局路由改为 `AuthProvider` 包裹 `AuthGuard` 与 `DashboardLayout`；新增 `/403` 路由；按 2.5 路由表为受保护路由包裹 `RequirePermission`。
- [ ] **Step 2:** `DashboardLayout` 最外层渲染 `<ApiErrorToast />`；`menuItems`/`systemMenuItems` 增加 `permission` 字段（按 2.5 菜单表）；渲染前过滤；系统管理子菜单在可见项为空时不渲染；面包屑使用全量配置。
- [ ] **Step 3:** 底部用户区使用 `useAuth()` 的 `user?.username` / `user?.email` 展示（缺省保持「管理员」/空），头像首字取用户名首字符；退出登录沿用 `authService.logout()` + `navigate('/login')`。
- [ ] **Step 4:** 验证：手工以管理员、`operator`、自定义无权限角色登录，核对菜单与直接访问 URL 的 403 行为。状态：**未完成**。

### Task 5: 页面按钮权限与错误提示接入

**Files:**
- Modify: 各业务页面（详见 `agent-plan.md`、`model-plan.md`、`provider-plan.md`、`prompt-plan.md`、`knowledge-plan.md`、`tool-plan.md`、`user-plan.md`、`role-plan.md`、`permission-plan.md` 的任务）

- [ ] **Step 1:** 每个页面调用 `useAuth()`，按 PRD FR-4.4 映射包裹操作入口（无权限不渲染）。
- [ ] **Step 2:** 写操作失败统一展示可见错误提示（403 优先后端 `message`），移除仅 `console.error` 的静默失败。
- [ ] **Step 3:** 状态：**未完成**。

### Task 6: 前端整体验证

- [ ] **Step 1:** 运行 `cd app && npm run lint`，预期新增文件 0 error 0 warning，改动文件无新增问题。
- [ ] **Step 2:** 运行 `cd app && npm run build`，对比改动前后 `error TS` 文件清单，预期无新增错误文件（既有基线错误不新增）。
- [ ] **Step 3:** 手工验收 AC-C1~C10、AC-A6、AC-A7、AC-C9（Mock 模式）。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-A6 | 持有已过期 token 访问任意页面或触发任意接口 | 自动清除本地 token 与权限缓存并跳转 `/login` |
| AC-A7 | 退出登录 | 清除 token 与缓存，跳转 `/login`，再访问受保护路由回登录页 |
| AC-C1 | `operator` 登录 | 侧边栏显示工作台、Agent管理、模型管理、Prompt管理、知识库、工具管理、对话日志、数据统计及系统管理下各菜单（只读可见）；Agent 列表无「新建 Agent」「删除」按钮，详情无「编辑」按钮 |
| AC-C2 | 自定义角色无 `tool:list` 的用户登录 | 侧边栏不显示「工具管理」；地址栏直接访问 `/tools` 显示 403 页面，且不发业务数据请求/不渲染列表 |
| AC-C3 | 用户仅有 `agent:list` 无 `agent:create` | 直接访问 `/agents/create` 显示 403 页面；列表中无「新建 Agent」按钮 |
| AC-C4 | 用户无 `knowledge:upload` 访问知识库详情 | 不显示「上传文档」按钮；无 `knowledge:test` 时「检索测试」入口不可见，直接访问 `/knowledge/{id}/test` 进入 403 页面 |
| AC-C5 | 用户无 `user:create` 但有 `user:list` 访问用户管理 | 可查看用户列表，不显示「创建用户」「删除」「分配角色」按钮（按各自权限码） |
| AC-C6 | 权限已在后端被收回但页面仍停留旧界面，点击删除按钮（若仍可见） | 后端返回 403，前端提示「无权限执行该操作」，不退出登录、操作不生效 |
| AC-C7 | 刷新页面或直接打开有权限的站内 URL | 先加载当前用户权限后正常渲染；无权限时进入 403 页面 |
| AC-C8 | 403 页面 | 显示无权限说明与「返回首页」按钮，点击回到 `/` |
| AC-C9 | Mock 模式（`VITE_USE_MOCK` 未设为 `'false'`）登录 | 正常进入，全部菜单与按钮可见，页面行为与 V1 一致 |
| AC-C10 | 以管理员登录 | 所有页面、菜单、按钮与 V1 行为一致，原有业务流程回归通过 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 前端存在既有 TS 编译错误与 lint 问题（V1 遗留） | 以基线对比为准：新增文件零问题，改动文件不新增错误；不在本版本集中修复既有问题 |
| R2 | 权限集合仅存内存，每次刷新重新请求 `/users/me` | 符合 PRD FR-4.1 设计；刷新期间显示加载占位避免闪现 |
| R3 | 页面停留期间后端权限已被收回，按钮仍可见 | 后端 403 兜底，前端展示「无权限执行该操作」且不清登录态（AC-C6） |
| R4 | 模型测试页（`model/Test.tsx`）直接请求不存在的 `/api/v1/chat/stream` 且读取 localStorage `token` | PRD R9：本版本不修改功能，仅受路由 `model:list` 保护 |
| R5 | 未实现后端模块页面（工作台、对话日志、数据统计、API密钥、审计、告警、系统配置）非 Mock 下请求失败 | 仅要求登录，不定义权限码；PRD R6 已说明 |
| R6 | 权限组合依赖（分配角色需 `role:list`/`user:list`；分配权限需 `permission:list`；模型创建需 `provider:list`） | PRD R5 记录；角色配置时同时授予；页面展示后端 403 提示 |
| R7 | `localStorage.user` 为 V1 遗留键 | 仅 Mock/兼容使用；401 与退出登录时一并清除；不存权限集合 |
| R8 | 面包屑使用全量菜单配置，可能显示无权限页面的名称 | 面包屑仅展示当前位置文本，不暴露数据；如需可后续按权限过滤 |
