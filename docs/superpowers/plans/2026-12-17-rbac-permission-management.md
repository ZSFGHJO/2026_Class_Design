# RBAC 权限管理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按已评审通过的 PRD V2 落地 RBAC：后端 72 个 `/api/v1` 接口按权限码做接口级授权（认证 + 401/403 + 超管放行 + 多角色并集），权限种子数据幂等升级，前端按 `/users/me` 返回的权限集合控制菜单、路由与按钮。

**Architecture:** 后端在 `src/core/permissions.py` 建立唯一权限码目录（48 条），`src/core/deps.py` 提供 `require_permission(code)` 依赖，各模块 `api.py` 逐接口声明；`init_data.py` 改为幂等同步权限/角色/演示账号。前端新增 `AuthContext`（登录后拉取 `/users/me`，内存持有权限集合）与 `RequirePermission`、`Forbidden`、`ApiErrorToast`，`client.ts` 按响应体 `code` 统一处理 401/403。

**Tech Stack:** FastAPI + SQLAlchemy 2.0 async + SQLite(aiosqlite) + pytest/pytest-asyncio + httpx；React 19 + TypeScript(strict) + React Router v7 + Vite。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-1~FR-4、第六章约束、第八章 AC-A/B/C/D）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`。

## Global Constraints

- 权限码清单以 PRD FR-3.2 为唯一定义：共 48 条，分布 user 4 / role 5 / permission 4 / provider 5 / model 4 / prompt 6 / agent 7 / knowledge 7 / tool 6；不得增删或改名。
- 路由覆盖：76 条 `/api/v1` 路由 = 3 条公开（`GET/POST /captcha`、`POST /auth/login`）+ 1 条仅登录（`GET /users/me`）+ 72 条声明权限码；`GET /health` 公开。
- 统一响应信封为 HTTP 200 + `{"code","message","data"}`；未认证 `code=401` 缺省 `message="未登录或 token 已过期"`；无权限 `code=403` 固定 `message="无权限执行该操作"`。
- 超级管理员（`is_superuser=true`）直接放行；权限取用户所有角色权限的并集；每次请求实时判定，不引入缓存。
- 缺失/非法 Authorization 头也必须返回信封 `code=401`（`OAuth2PasswordBearer(auto_error=False)`）。
- 不做：数据级权限、刷新 token/token 吊销、SSO、API Key 鉴权、V3 智能助手、未实现后端模块（工作台/对话日志/数据统计/API密钥/审计/告警/系统配置）的权限码。
- 前端权限集合只存内存（Context），不写入 localStorage；localStorage 仅存 `access_token`。
- 前端 TS 严格模式（`strict`、`noUnusedLocals`、`noUnusedParameters`）。
- 不修改 `start.bat`（必须保持 GBK + CRLF）；不修改既有失败测试 `test/test_jwt.py::test_my_token`、`test/test_file_uploader.py::test_upload`。
- **不执行 git commit**：按项目 `CLAUDE.md`，提交须在用户触发 `rongchuang-review-commit-push` 流程并由用户指定 commit message 后执行。本计划所有任务完成后保留未提交变更。

## Baseline（2026-12-17，改动前实测）

- `python -m pytest -q`：7 passed，2 failed（`test_jwt.py::test_my_token` 硬编码 token 已过期；`test_file_uploader.py::test_upload` 需 MinIO）。本计划新增测试必须全绿，且上述两失败不得新增。
- `cd app && npm.cmd run build`：存在既有 TS 错误（分布于 `mock/system.ts`、`mock/data/system.ts`、`conversation/*`、`analytics/*`、`Dashboard.tsx`、`knowledge/Detail.tsx`、`tool/Detail.tsx`、`system/Roles.tsx`、`system/Permissions.tsx` 等 25 个文件）。验收口径：新增/改动文件不得产生新的 `error TS`，用改动前后 `grep -E "error TS" | sed -E 's/\(.*//' | sort | uniq -c` 对比。
- `cd app && npm.cmd run lint`：既有 98 problems（74 errors）。新增文件必须 0 error 0 warning；改动文件不得新增问题。
- `chenguang.db` 在 `.gitignore` 中，不受版本控制。

## Review Focus

以下是没有单测直接覆盖、但最容易伤到使用者的输入/条件；每条都在对应任务里有验证：

1. **缺失或畸形 Authorization 头**：期望 HTTP 200 信封 `code=401`（而非框架默认 HTTP 401 `{"detail":...}`）→ Task 1 单测 + Task 5 API 测试。
2. **过期/伪造 token、被禁用账号**：期望 `code=401`，前端清 token 跳 `/login` → Task 5 API 测试 + Task 6 client 逻辑。
3. **权限被收回后不重新登录**：下一次请求立即 `code=403` → Task 5 实时生效测试。
4. **超管未绑定任何角色**：仍可访问全部接口，`/users/me` 返回数据库全部权限码（含管理员自建权限码）→ Task 3 单测 + Task 5。
5. **SQLite 未开启外键**：删除旧通配符权限码或管理员删除自定义权限码时不得残留 `role_permissions` 关联行 → Task 2 测试。
6. **重复执行 `init_data.py`**：不产生重复权限/关联；管理员追加给内置角色的权限、自建权限码不被回收/删除 → Task 2 测试。
7. **前端直接输入无权 URL / 刷新页面**：权限未加载完不渲染受保护内容，无权进入 403 页，不发起业务列表请求 → Task 6 + Task 9 手工验收；Mock 模式下权限全量、页面全部可见 → Task 6。
8. **`/login` 页收到 401**：不得循环跳转 → Task 6 client 判断 `window.location.pathname !== '/login'`。

---

## 文件结构

**后端（新增）**
- `src/core/permissions.py` — 48 条权限码目录、只读集合、旧通配符列表、内置角色默认权限映射。
- `test/conftest.py` — 内存 SQLite 引擎/session fixture。
- `test/test_rbac_core.py` — 权限目录与 `require_permission` 单测。
- `test/test_rbac_seed.py` — 种子同步/幂等/权限删除关联清理测试。
- `test/test_rbac_me.py` — `/users/me` 服务逻辑测试。
- `test/test_rbac_routes.py` — 72 条路由权限声明覆盖测试。
- `test/test_rbac_api.py` — 401/403/超管/并集/实时生效 API 集成测试。

**后端（修改）**
- `src/core/exceptions.py`、`src/utils/jwt_utils.py`、`src/core/deps.py`
- `src/modules/user/schema.py`、`service.py`、`api.py`
- `src/modules/permission/repository.py`、`service.py`、`api.py`
- `src/modules/role/api.py`、`provider/api.py`、`model/api.py`、`prompt/api.py`、`knowledge/api.py`、`tool/api.py`、`agent/api.py`
- `init_data.py`

**前端（新增）**
- `app/src/services/permissions.ts` — 48 条权限码常量（供 Mock 使用）。
- `app/src/contexts/AuthContext.tsx` — `AuthProvider` / `useAuth`。
- `app/src/components/RequirePermission.tsx` — 路由/区块权限守卫。
- `app/src/components/ApiErrorToast.tsx` — 全局 API 错误提示。
- `app/src/pages/Forbidden.tsx` — 403 页面。

**前端（修改）**
- `app/src/services/api/auth.ts`、`app/src/services/mock/auth.ts`、`app/src/services/auth.ts`、`app/src/services/api/client.ts`
- `app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx`
- `app/src/pages/agent/List.tsx`、`Detail.tsx`、`Versions.tsx`
- `app/src/pages/model/List.tsx`、`Providers.tsx`、`Create.tsx`
- `app/src/pages/prompt/List.tsx`、`Create.tsx`、`Versions.tsx`
- `app/src/pages/knowledge/List.tsx`、`Detail.tsx`、`Documents.tsx`、`Segments.tsx`
- `app/src/pages/tool/List.tsx`、`Detail.tsx`
- `app/src/pages/system/Users.tsx`、`Roles.tsx`、`Permissions.tsx`

---

### Task 1: 权限码目录与认证/授权核心依赖

**Files:**
- Create: `src/core/permissions.py`
- Modify: `src/core/exceptions.py`、`src/utils/jwt_utils.py`、`src/core/deps.py`
- Test: `test/test_rbac_core.py`

**Interfaces:**
- Produces:
  - `src/core/permissions.py`：`PERMISSION_DEFS: list[tuple[str, str, str]]`（48 条，按 PRD FR-3.2 的 code/name，description 无则 `""`）、`ALL_PERMISSION_CODES: list[str]`、`READONLY_PERMISSION_CODES: list[str]`（9 条只读）、`LEGACY_WILDCARD_CODES: list[str]`（5 条）、`ROLE_DEFAULT_PERMISSIONS: dict[str, list[str]]`（`admin`→全部 48，`operator`→9 条只读）。
  - `src/core/exceptions.py`：`ERR_UNAUTHENTICATED = 401`、`ERR_UNAUTHENTICATED_MSG = "未登录或 token 已过期"`、`ERR_FORBIDDEN = 403`、`ERR_FORBIDDEN_MSG = "无权限执行该操作"`。
  - `src/core/deps.py`：`get_current_user(token: str | None = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User`；`get_user_permission_codes(user: User) -> set[str]`；`require_permission(code: str) -> Callable`（返回的依赖函数带属性 `permission_code: str`）。
  - `src/utils/jwt_utils.py`：`oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)`。

- [ ] **Step 1: 写失败测试 `test/test_rbac_core.py`**

```python
from types import SimpleNamespace

import pytest

from src.core.deps import get_user_permission_codes, require_permission
from src.core.exceptions import BizException
from src.core.permissions import (
    ALL_PERMISSION_CODES, LEGACY_WILDCARD_CODES, PERMISSION_DEFS, READONLY_PERMISSION_CODES,
    ROLE_DEFAULT_PERMISSIONS,
)
from src.utils.jwt_utils import oauth2_scheme


def _fake_user(*codes: str, is_superuser: bool = False):
    return SimpleNamespace(
        id=1, is_superuser=is_superuser,
        roles=[SimpleNamespace(permissions=[SimpleNamespace(code=c) for c in codes])],
    )


def test_permission_catalog():
    assert len(PERMISSION_DEFS) == 48
    assert len(ALL_PERMISSION_CODES) == 48 and len(set(ALL_PERMISSION_CODES)) == 48
    assert set(READONLY_PERMISSION_CODES) == {
        "user:list", "role:list", "permission:list", "provider:list", "model:list",
        "prompt:list", "agent:list", "knowledge:list", "tool:list",
    }
    assert LEGACY_WILDCARD_CODES == ["agent:*", "model:*", "prompt:*", "knowledge:*", "tool:*"]
    assert ROLE_DEFAULT_PERMISSIONS["admin"] == ALL_PERMISSION_CODES
    assert ROLE_DEFAULT_PERMISSIONS["operator"] == READONLY_PERMISSION_CODES


def test_get_user_permission_codes_unions_and_dedupes():
    user = SimpleNamespace(roles=[
        SimpleNamespace(permissions=[SimpleNamespace(code="agent:list"), SimpleNamespace(code="agent:create")]),
        SimpleNamespace(permissions=[SimpleNamespace(code="agent:list"), SimpleNamespace(code="prompt:list")]),
    ])
    assert get_user_permission_codes(user) == {"agent:list", "agent:create", "prompt:list"}


@pytest.mark.asyncio
async def test_require_permission_allows_superuser_and_denies_missing():
    checker = require_permission("agent:create")
    assert checker.permission_code == "agent:create"
    allowed = _fake_user("agent:create")
    assert await checker(current_user=allowed) is allowed
    superuser = _fake_user(is_superuser=True)
    assert await checker(current_user=superuser) is superuser
    with pytest.raises(BizException) as exc:
        await checker(current_user=_fake_user("agent:list"))
    assert exc.value.code == 403 and exc.value.message == "无权限执行该操作"


def test_oauth_scheme_does_not_auto_error():
    assert oauth2_scheme.auto_error is False
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest test/test_rbac_core.py -v`
Expected: FAIL（`ModuleNotFoundError: src.core.permissions` / ImportError）。

- [ ] **Step 3: 实现核心文件**

1. `src/core/permissions.py`：按 PRD FR-3.2 五行表格逐条写 `PERMISSION_DEFS`（code、name、description 可 `""`），然后推导出四个常量。48 条 code 必须与 PRD 完全一致，例如：
```python
PERMISSION_DEFS: list[tuple[str, str, str]] = [
    ("user:list", "查看用户", "用户列表与详情查询"),
    # ... 其余 47 条按 PRD FR-3.2 顺序 ...
]
ALL_PERMISSION_CODES: list[str] = [code for code, _, _ in PERMISSION_DEFS]
READONLY_PERMISSION_CODES: list[str] = ["user:list", "role:list", "permission:list", "provider:list", "model:list", "prompt:list", "agent:list", "knowledge:list", "tool:list"]
LEGACY_WILDCARD_CODES: list[str] = ["agent:*", "model:*", "prompt:*", "knowledge:*", "tool:*"]
ROLE_DEFAULT_PERMISSIONS: dict[str, list[str]] = {"admin": ALL_PERMISSION_CODES, "operator": READONLY_PERMISSION_CODES}
```
2. `src/core/exceptions.py`：在 `ERROR_CODE_*` 常量附近新增 `ERR_UNAUTHENTICATED/ERR_UNAUTHENTICATED_MSG/ERR_FORBIDDEN/ERR_FORBIDDEN_MSG`。
3. `src/utils/jwt_utils.py`：`oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)`。
4. `src/core/deps.py`：
   - `get_current_user`：`token: str | None = Depends(oauth2_scheme)`；`if not token: raise BizException(code=ERR_UNAUTHENTICATED, message=ERR_UNAUTHENTICATED_MSG)`；解码/用户不存在/禁用沿用现有 401 逻辑并改用常量；移除调试 `print`。
   - `get_user_permission_codes(user: User) -> set[str]`：遍历 `user.roles` 与 `role.permissions` 收集 `p.code`（纯内存，不再查库）。
   - `require_permission(code: str)`：内部 `async def checker(current_user: User = Depends(get_current_user)) -> User:`；`is_superuser` 或 `code in get_user_permission_codes(current_user)` 返回用户；否则 `logger.warning(...)` 记录 `user_id` 与权限码后抛 `BizException(code=ERR_FORBIDDEN, message=ERR_FORBIDDEN_MSG)`；返回前设置 `checker.permission_code = code` 并在返回类型上用 `Callable`。

- [ ] **Step 4: 运行通过**

Run: `python -m pytest test/test_rbac_core.py -v`
Expected: 4 passed。

---

### Task 2: 权限种子同步、演示账号与权限删除关联清理

**Files:**
- Create: `test/conftest.py`、`test/test_rbac_seed.py`
- Modify: `init_data.py`、`src/modules/permission/repository.py`、`src/modules/permission/service.py`

**Interfaces:**
- Consumes: Task 1 的 `PERMISSION_DEFS`、`LEGACY_WILDCARD_CODES`、`ROLE_DEFAULT_PERMISSIONS`。
- Produces:
  - `init_data.OPERATOR_CREDENTIALS = ("operator", "123456", "operator@example.com")`
  - `init_data.sync_permissions(db, roles: dict[str, Role]) -> None`
  - `init_data.seed_auth(db) -> None`（幂等，不再因存在用户而提前返回）
  - `PermissionRepository.get_all_codes(self) -> list[str]`（按 id 排序）
  - `PermissionRepository.delete_role_links(self, permission_id: int) -> None`
  - `PermissionService.delete_permission(self, permission_id: int) -> None`（先删关联再删权限）

- [ ] **Step 1: 写测试 fixture `test/conftest.py` 与失败测试 `test/test_rbac_seed.py`**

`test/conftest.py`：
```python
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.core.base_model import Base
import init_data  # noqa: F401  确保全部 ORM 模型已导入 Base.metadata


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    Session = async_sessionmaker(test_engine, expire_on_commit=False)
    async with Session() as session:
        yield session
```

`test/test_rbac_seed.py`（关键用例与断言）：
```python
import pytest
from sqlalchemy import func, select, insert as sa_insert

from init_data import seed_auth
from src.core.permissions import ALL_PERMISSION_CODES, LEGACY_WILDCARD_CODES, READONLY_PERMISSION_CODES
from src.modules.permission.model import Permission
from src.modules.permission.service import PermissionService
from src.modules.role.model import Role, role_permissions
from src.modules.user.model import User, user_roles
from src.utils.password_utils import hash_password


async def _count(db, stmt):
    return (await db.execute(stmt)).scalar() or 0


@pytest.mark.asyncio
async def test_seed_auth_from_empty(db_session):
    await seed_auth(db_session)
    await db_session.commit()
    codes = sorted((await db_session.scalars(select(Permission.code))).all())
    assert codes == sorted(ALL_PERMISSION_CODES)
    admin_role = await db_session.scalar(select(Role).where(Role.code == "admin"))
    operator_role = await db_session.scalar(select(Role).where(Role.code == "operator"))
    assert {p.code for p in admin_role.permissions} == set(ALL_PERMISSION_CODES)
    assert {p.code for p in operator_role.permissions} == set(READONLY_PERMISSION_CODES)
    admin = await db_session.scalar(select(User).where(User.username == "admin"))
    operator = await db_session.scalar(select(User).where(User.username == "operator"))
    assert admin.is_superuser is True
    assert operator.is_superuser is False
    assert [r.code for r in operator.roles] == ["operator"]


@pytest.mark.asyncio
async def test_seed_upgrades_legacy_without_fk_cascade(db_session):
    # 构造 V1 数据：2 角色 + 12 旧权限（含 5 个通配符）+ admin 用户 + 自定义权限
    admin_role = Role(code="admin", name="管理员", description="")
    operator_role = Role(code="operator", name="运营人员", description="")
    db_session.add_all([admin_role, operator_role])
    await db_session.flush()
    old_codes = ["user:list", "user:create", "user:update", "user:delete", "role:list",
                 "role:assign", "permission:list", "agent:*", "model:*", "prompt:*",
                 "knowledge:*", "tool:*"]
    old_perms = [Permission(code=c, name=c, description=None) for c in old_codes]
    db_session.add_all(old_perms)
    await db_session.flush()
    for p in old_perms:
        await db_session.execute(sa_insert(role_permissions).values(role_id=admin_role.id, permission_id=p.id))
        if p.code in {"user:list", "role:list", "permission:list"}:
            await db_session.execute(sa_insert(role_permissions).values(role_id=operator_role.id, permission_id=p.id))
    custom = Permission(code="report:export", name="导出报表", description=None)
    db_session.add(custom)
    await db_session.flush()
    await db_session.execute(sa_insert(role_permissions).values(role_id=admin_role.id, permission_id=custom.id))
    admin_user = User(username="admin", email="admin@example.com", hashed_password=hash_password("123456"), is_superuser=True)
    db_session.add(admin_user)
    await db_session.flush()
    await db_session.execute(sa_insert(user_roles).values(user_id=admin_user.id, role_id=admin_role.id))
    legacy_ids = [p.id for p in old_perms if p.code in LEGACY_WILDCARD_CODES]
    await db_session.commit()

    await seed_auth(db_session)
    await db_session.commit()

    codes = set((await db_session.scalars(select(Permission.code))).all())
    assert set(ALL_PERMISSION_CODES) <= codes and "report:export" in codes
    assert not (codes & set(LEGACY_WILDCARD_CODES))
    orphan = await _count(db_session, select(func.count()).select_from(role_permissions).where(
        role_permissions.c.permission_id.in_(legacy_ids)))
    assert orphan == 0
    admin_role = await db_session.scalar(select(Role).where(Role.code == "admin"))
    operator_role = await db_session.scalar(select(Role).where(Role.code == "operator"))
    assert set(ALL_PERMISSION_CODES) <= {p.code for p in admin_role.permissions}
    assert "report:export" in {p.code for p in admin_role.permissions}
    assert {p.code for p in operator_role.permissions} == set(READONLY_PERMISSION_CODES)
    assert await _count(db_session, select(func.count()).select_from(User).where(User.username == "admin")) == 1
    operator = await db_session.scalar(select(User).where(User.username == "operator"))
    assert operator is not None and operator.is_superuser is False


@pytest.mark.asyncio
async def test_seed_auth_is_idempotent_and_keeps_extra_role_perm(db_session):
    await seed_auth(db_session)
    await db_session.commit()
    operator_role = await db_session.scalar(select(Role).where(Role.code == "operator"))
    tool_create = await db_session.scalar(select(Permission).where(Permission.code == "tool:create"))
    await db_session.execute(sa_insert(role_permissions).values(role_id=operator_role.id, permission_id=tool_create.id))
    await db_session.commit()
    snapshot = (
        await _count(db_session, select(func.count()).select_from(Permission)),
        await _count(db_session, select(func.count()).select_from(Role)),
        await _count(db_session, select(func.count()).select_from(User)),
        await _count(db_session, select(func.count()).select_from(role_permissions)),
        await _count(db_session, select(func.count()).select_from(user_roles)),
    )
    await seed_auth(db_session)
    await db_session.commit()
    snapshot2 = (
        await _count(db_session, select(func.count()).select_from(Permission)),
        await _count(db_session, select(func.count()).select_from(Role)),
        await _count(db_session, select(func.count()).select_from(User)),
        await _count(db_session, select(func.count()).select_from(role_permissions)),
        await _count(db_session, select(func.count()).select_from(user_roles)),
    )
    assert snapshot == snapshot2
    operator_role = await db_session.scalar(select(Role).where(Role.code == "operator"))
    assert "tool:create" in {p.code for p in operator_role.permissions}


@pytest.mark.asyncio
async def test_delete_permission_removes_role_links(db_session):
    role = Role(code="r1", name="r1", description="")
    perm = Permission(code="x:y", name="x", description=None)
    db_session.add_all([role, perm])
    await db_session.flush()
    await db_session.execute(sa_insert(role_permissions).values(role_id=role.id, permission_id=perm.id))
    await db_session.commit()
    await PermissionService(db_session).delete_permission(perm.id)
    await db_session.commit()
    assert await db_session.get(Permission, perm.id) is None
    cnt = await _count(db_session, select(func.count()).select_from(role_permissions).where(
        role_permissions.c.permission_id == perm.id))
    assert cnt == 0
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest test/test_rbac_seed.py -v`
Expected: FAIL（`OPERATOR` 未创建 / 通配符未清理 / 关联残留 / 属性缺失）。

- [ ] **Step 3: 实现**

1. `init_data.py`：
   - 删除本地 `PERM_DEFS`（12 条），改 `from src.core.permissions import ALL_PERMISSION_CODES, LEGACY_WILDCARD_CODES, PERMISSION_DEFS, ROLE_DEFAULT_PERMISSIONS`（保留 `ROLE_DEFS`、`ADMIN_CREDENTIALS`，新增 `OPERATOR_CREDENTIALS`）；新增 `from sqlalchemy import delete`。`seed_providers_and_models` 等业务种子保持不变。
   - 写 `async def sync_permissions(db, roles: dict[str, Role]) -> None`：
     1. 查 `Permission.code.in_(LEGACY_WILDCARD_CODES)` 的 id；若有，先 `delete(role_permissions).where(role_permissions.c.permission_id.in_(ids))`，再 `delete(Permission).where(Permission.id.in_(ids))`，`await db.flush()`（**显式删关联，不依赖外键级联**）。
     2. 按 `PERMISSION_DEFS` 逐条 `select(Permission).where(Permission.code == code)`：不存在则 `db.add(Permission(...))`；存在则把 `name`/`description` 更新为清单值。`flush`。
     3. 查询 `{code: id}`；对 `roles` 中每个内置角色（`ROLE_DEFAULT_PERMISSIONS` 的 key），查询其现有 `role_permissions` 的 `permission_id` 集合，对缺的用 `sa_insert(role_permissions)` 补齐（不回收多余的）。
   - 重写 `async def seed_auth(db)`：
     - 对 `ROLE_DEFS` 逐条按 `code` 查角色，缺失则创建，得到 `roles: dict[str, Role]`；`flush`。
     - `await sync_permissions(db, roles)`。
     - 若 `username == ADMIN_CREDENTIALS[0]` 用户不存在：创建 `is_superuser=True` 用户并绑定 `admin` 角色；存在则不动。
     - 若 `username == "operator"` 用户不存在：用 `hash_password("123456")` 创建 `is_superuser=False`、邮箱 `operator@example.com` 用户并绑定 `operator` 角色；存在则不动（不重置密码/角色）。
     - 打印一条汇总日志。
2. `src/modules/permission/repository.py`：
   - `async def get_all_codes(self) -> list[str]`：`select(Permission.code).order_by(Permission.id)`，返回 `list((await self.db.scalars(...)).all())`。
   - `async def delete_role_links(self, permission_id: int) -> None`：`delete(role_permissions).where(role_permissions.c.permission_id == permission_id)`（从 `src.modules.role.model` 导入 `role_permissions`）。
3. `src/modules/permission/service.py`：`delete_permission` 改为先 `perm = await self.get_permission(permission_id)`，再 `await self.repo.delete_role_links(perm.id)`，最后 `await self.repo.delete_by_id(perm.id)`。

- [ ] **Step 4: 运行通过**

Run: `python -m pytest test/test_rbac_seed.py test/test_rbac_core.py -v`
Expected: 全部 passed。

---

### Task 3: `/users/me` 返回角色与生效权限集合

**Files:**
- Create: `test/test_rbac_me.py`
- Modify: `src/modules/user/schema.py`、`src/modules/user/service.py`、`src/modules/user/api.py`（仅 `/me` 接口）

**Interfaces:**
- Consumes: Task 1 的 `get_user_permission_codes`；Task 2 的 `PermissionRepository.get_all_codes`。
- Produces:
  - `src/modules/user/schema.py`：`RoleBrief(id: int, code: str, name: str)`（`from_attributes=True`）；`CurrentUserRead(id, username, email, is_active, is_superuser, roles: list[RoleBrief], permissions: list[str])`。
  - `UserService.__init__` 增加 `self.permission_repo = PermissionRepository(db)`；新增 `async def get_current_user_info(self, user: User) -> CurrentUserRead`。
  - 路由函数 `get_me(current_user: User = Depends(get_current_user), svc: UserService = Depends(get_user_service))`，`response_model=ResponseSchema[CurrentUserRead]`，路径仍为 `GET /api/v1/users/me`（仅登录，不加权限码）。

- [ ] **Step 1: 写失败测试 `test/test_rbac_me.py`**

```python
from types import SimpleNamespace

import pytest

from src.core.permissions import ALL_PERMISSION_CODES
from src.modules.permission.model import Permission
from src.modules.user.service import UserService


@pytest.mark.asyncio
async def test_current_user_info_unions_role_permissions(db_session):
    user = SimpleNamespace(
        id=7, username="u", email="u@example.com", is_active=True, is_superuser=False,
        roles=[
            SimpleNamespace(id=1, code="r1", name="角色1", permissions=[SimpleNamespace(code="prompt:create")]),
            SimpleNamespace(id=2, code="r2", name="角色2", permissions=[SimpleNamespace(code="agent:list")]),
        ],
    )
    info = await UserService(db_session).get_current_user_info(user)
    assert info.permissions == ["agent:list", "prompt:create"]
    assert [(r.code, r.name) for r in info.roles] == [("r1", "角色1"), ("r2", "角色2")]
    assert info.is_superuser is False


@pytest.mark.asyncio
async def test_current_user_info_superuser_returns_all_db_codes(db_session):
    db_session.add_all([Permission(code=c, name=c, description=None) for c in ALL_PERMISSION_CODES])
    await db_session.commit()
    user = SimpleNamespace(id=1, username="admin", email="a@example.com", is_active=True,
                           is_superuser=True, roles=[])
    info = await UserService(db_session).get_current_user_info(user)
    assert info.permissions == ALL_PERMISSION_CODES
    assert info.roles == []
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest test/test_rbac_me.py -v`
Expected: FAIL（`CurrentUserRead` / `get_current_user_info` 不存在）。

- [ ] **Step 3: 实现**

1. `src/modules/user/schema.py`：新增 `RoleBrief`、`CurrentUserRead`（保留 `UserRead`、`UserWithRolesRead` 不变）。
2. `src/modules/user/service.py`：`__init__` 注入 `PermissionRepository(db)`；实现 `get_current_user_info`：`is_superuser` 时 `codes = await self.permission_repo.get_all_codes()`，否则 `codes = sorted(get_user_permission_codes(user))`；返回 `CurrentUserRead(..., roles=[RoleBrief.model_validate(r) for r in user.roles], permissions=codes)`。
3. `src/modules/user/api.py`：把现有 `get_current_user` 路由函数改名为 `get_me`，签名改为上面 Interfaces，返回 `ResponseSchema(data=await svc.get_current_user_info(current_user))`；导入 `CurrentUserRead`。其余接口的保护在 Task 4 处理。

- [ ] **Step 4: 运行通过**

Run: `python -m pytest test/test_rbac_me.py -v`
Expected: 2 passed。

---

### Task 4: 72 个接口声明权限码 + 路由覆盖测试

**Files:**
- Create: `test/test_rbac_routes.py`
- Modify: `src/modules/agent/api.py`、`prompt/api.py`、`provider/api.py`、`model/api.py`、`tool/api.py`、`knowledge/api.py`、`role/api.py`、`permission/api.py`、`user/api.py`

**Interfaces:**
- Consumes: Task 1 的 `require_permission(code)`（带 `permission_code` 属性）。
- Produces: 全部受保护接口的依赖中声明了对应权限码（每个接口恰好一个）。

- [ ] **Step 1: 写失败测试 `test/test_rbac_routes.py`**

```python
from fastapi.routing import APIRoute

from src.main import app

PROTECTED = {
    ("POST", "/api/v1/agents"): "agent:create",
    ("GET", "/api/v1/agents"): "agent:list",
    ("GET", "/api/v1/agents/{agent_id}"): "agent:list",
    ("PUT", "/api/v1/agents/{agent_id}"): "agent:update",
    ("DELETE", "/api/v1/agents/{agent_id}"): "agent:delete",
    ("POST", "/api/v1/agents/{agent_id}/start"): "agent:status",
    ("POST", "/api/v1/agents/{agent_id}/stop"): "agent:status",
    ("POST", "/api/v1/agents/{agent_id}/publish"): "agent:publish",
    ("GET", "/api/v1/agents/{agent_id}/versions"): "agent:list",
    ("POST", "/api/v1/agents/{agent_id}/rollback"): "agent:rollback",
    ("POST", "/api/v1/knowledge-bases"): "knowledge:create",
    ("GET", "/api/v1/knowledge-bases"): "knowledge:list",
    ("GET", "/api/v1/knowledge-bases/{kb_id}"): "knowledge:list",
    ("PUT", "/api/v1/knowledge-bases/{kb_id}"): "knowledge:update",
    ("PUT", "/api/v1/knowledge-bases/{kb_id}/config"): "knowledge:update",
    ("DELETE", "/api/v1/knowledge-bases/{kb_id}"): "knowledge:delete",
    ("POST", "/api/v1/knowledge-bases/{kb_id}/documents"): "knowledge:upload",
    ("GET", "/api/v1/knowledge-bases/{kb_id}/documents"): "knowledge:list",
    ("DELETE", "/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}"): "knowledge:delete",
    ("POST", "/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/retry"): "knowledge:retry",
    ("GET", "/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/segments"): "knowledge:list",
    ("GET", "/api/v1/knowledge-bases/{kb_id}/segments"): "knowledge:list",
    ("PUT", "/api/v1/knowledge-bases/{kb_id}/segments/{seg_id}"): "knowledge:update",
    ("DELETE", "/api/v1/knowledge-bases/{kb_id}/segments/{seg_id}"): "knowledge:delete",
    ("POST", "/api/v1/knowledge-bases/{kb_id}/retrieval-test"): "knowledge:test",
    ("POST", "/api/v1/models"): "model:create",
    ("GET", "/api/v1/models"): "model:list",
    ("GET", "/api/v1/models/{model_id}"): "model:list",
    ("PUT", "/api/v1/models/{model_id}"): "model:update",
    ("DELETE", "/api/v1/models/{model_id}"): "model:delete",
    ("GET", "/api/v1/permissions/search"): "permission:list",
    ("GET", "/api/v1/permissions/{permission_id}"): "permission:list",
    ("GET", "/api/v1/permissions/"): "permission:list",
    ("POST", "/api/v1/permissions"): "permission:create",
    ("PUT", "/api/v1/permissions/{permission_id}"): "permission:update",
    ("DELETE", "/api/v1/permissions/{permission_id}"): "permission:delete",
    ("POST", "/api/v1/prompts"): "prompt:create",
    ("GET", "/api/v1/prompts"): "prompt:list",
    ("GET", "/api/v1/prompts/{prompt_id}"): "prompt:list",
    ("PUT", "/api/v1/prompts/{prompt_id}"): "prompt:update",
    ("DELETE", "/api/v1/prompts/{prompt_id}"): "prompt:delete",
    ("POST", "/api/v1/prompts/{prompt_id}/publish"): "prompt:publish",
    ("GET", "/api/v1/prompts/{prompt_id}/versions"): "prompt:list",
    ("POST", "/api/v1/prompts/{prompt_id}/rollback"): "prompt:rollback",
    ("POST", "/api/v1/providers"): "provider:create",
    ("GET", "/api/v1/providers"): "provider:list",
    ("GET", "/api/v1/providers/{provider_id}"): "provider:list",
    ("PUT", "/api/v1/providers/{provider_id}"): "provider:update",
    ("DELETE", "/api/v1/providers/{provider_id}"): "provider:delete",
    ("POST", "/api/v1/providers/{provider_id}/test"): "provider:test",
    ("GET", "/api/v1/roles/search"): "role:list",
    ("POST", "/api/v1/roles"): "role:create",
    ("GET", "/api/v1/roles/{role_id}"): "role:list",
    ("GET", "/api/v1/roles/"): "role:list",
    ("PUT", "/api/v1/roles/{role_id}"): "role:update",
    ("DELETE", "/api/v1/roles/{role_id}"): "role:delete",
    ("PUT", "/api/v1/roles/{role_id}/permissions"): "role:assign",
    ("POST", "/api/v1/tools"): "tool:create",
    ("GET", "/api/v1/tools"): "tool:list",
    ("GET", "/api/v1/tools/{tool_id}"): "tool:list",
    ("PUT", "/api/v1/tools/{tool_id}"): "tool:update",
    ("DELETE", "/api/v1/tools/{tool_id}"): "tool:delete",
    ("POST", "/api/v1/tools/{tool_id}/enable"): "tool:status",
    ("POST", "/api/v1/tools/{tool_id}/disable"): "tool:status",
    ("POST", "/api/v1/tools/{tool_id}/test"): "tool:test",
    ("POST", "/api/v1/users"): "user:create",
    ("GET", "/api/v1/users/search"): "user:list",
    ("GET", "/api/v1/users/{user_id}"): "user:list",
    ("GET", "/api/v1/users"): "user:list",
    ("PUT", "/api/v1/users/{user_id}/roles"): "user:update",
    ("GET", "/api/v1/users/{user_id}/roles"): "user:list",
    ("DELETE", "/api/v1/users/{user_id}"): "user:delete",
}
UNPROTECTED = {
    ("GET", "/api/v1/captcha"), ("POST", "/api/v1/captcha"),
    ("POST", "/api/v1/auth/login"), ("GET", "/api/v1/users/me"),
}


def _declared_codes(route: APIRoute) -> set[str]:
    found: set[str] = set()

    def walk(dep):
        code = getattr(getattr(dep, "call", None), "permission_code", None)
        if code:
            found.add(code)
        for sub in dep.dependencies:
            walk(sub)

    for dep in route.dependant.dependencies:
        walk(dep)
    return found


def test_all_api_routes_covered():
    seen = set()
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/v1"):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            key = (method, route.path)
            seen.add(key)
            codes = _declared_codes(route)
            if key in PROTECTED:
                assert codes == {PROTECTED[key]}, f"{key} 声明权限码 {codes}，期望 {PROTECTED[key]}"
            else:
                assert key in UNPROTECTED, f"未登记的路由 {key}"
                assert codes == set(), f"{key} 不应声明权限码，实际 {codes}"
    assert seen == set(PROTECTED) | UNPROTECTED
    assert len(PROTECTED) == 72
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest test/test_rbac_routes.py -v`
Expected: FAIL（绝大多数受保护路由 `codes == set()`）。

- [ ] **Step 3: 逐模块接入权限依赖**

统一改法：在各 `api.py` 顶部 `from src.core.deps import require_permission`、`from src.modules.user.model import User`；在每个接口函数参数表末尾加 `_user: User = Depends(require_permission("<code>"))`。映射如下（函数名 → 权限码）：

| 文件 | 函数 → 权限码 |
|------|--------------|
| `agent/api.py` | create_agent→agent:create；list_agents→agent:list；get_agent→agent:list；update_agent→agent:update；delete_agent→agent:delete；start_agent→agent:status；stop_agent→agent:status；publish_agent→agent:publish；get_versions→agent:list；rollback_agent→agent:rollback |
| `prompt/api.py` | create_prompt→prompt:create；list_prompts→prompt:list；get_prompt→prompt:list；update_prompt→prompt:update；delete_prompt→prompt:delete；publish_prompt→prompt:publish；get_versions→prompt:list；rollback_prompt→prompt:rollback |
| `provider/api.py` | create_provider→provider:create；list_providers→provider:list；get_provider→provider:list；update_provider→provider:update；delete_provider→provider:delete；test_connection→provider:test |
| `model/api.py` | create_model→model:create；list_models→model:list；get_model→model:list；update_model→model:update；delete_model→model:delete |
| `tool/api.py` | create_tool→tool:create；list_tools→tool:list；get_tool→tool:list；update_tool→tool:update；delete_tool→tool:delete；enable_tool→tool:status；disable_tool→tool:status；test_tool→tool:test |
| `knowledge/api.py` | create_kb→knowledge:create；list_kbs→knowledge:list；get_kb→knowledge:list；update_kb→knowledge:update；update_kb_config→knowledge:update；delete_kb→knowledge:delete；upload_document→knowledge:upload（把现有 `user: User = Depends(get_current_user)` 直接替换为 `Depends(require_permission("knowledge:upload"))`，保留 `user` 变量名供 `current_user=str(user.id)` 使用）；list_documents→knowledge:list；delete_document→knowledge:delete；retry_document→knowledge:retry；list_document_segments→knowledge:list；list_segments→knowledge:list；update_segment→knowledge:update；delete_segment→knowledge:delete；retrieval_test→knowledge:test。移除不再使用的 `get_current_user` 导入 |
| `role/api.py` | list_search_results→role:list；create_role→role:create；get_role→role:list；get_roles→role:list；update_role→role:update；delete_role→role:delete；update_role_permissions→role:assign |
| `permission/api.py` | list_search_results→permission:list；get_permission→permission:list；list_permissions→permission:list；create_permission→permission:create；update_permission→permission:update；delete_permission→permission:delete |
| `user/api.py` | create_user→user:create；list_search_results→user:list；get_user→user:list；list_users→user:list；user_assign_roles→user:update；get_user_roles_list→user:list；delete_user→user:delete。`get_me` 保持 `Depends(get_current_user)`，不加权限码 |

- [ ] **Step 4: 运行通过**

Run: `python -m pytest test/test_rbac_routes.py -v`
Expected: 1 passed（72 条受保护路由与 4 条公开/仅登录路由全部匹配）。

---

### Task 5: 后端 API 集成测试（401 / 403 / 超管 / 并集 / 实时生效）

**Files:**
- Create: `test/test_rbac_api.py`

**Interfaces:**
- Consumes: Task 1~4 的全部后端实现；`test_engine` fixture（Task 2）。
- Produces: 覆盖 AC-A1/A2/A3/A5、AC-B1/B2/B3/B4/B6/B7/B9/B10 的自动化测试。

- [ ] **Step 1: 写测试 `test/test_rbac_api.py`**

```python
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.infra.database import get_db
from src.main import app
from src.core.permissions import ALL_PERMISSION_CODES, READONLY_PERMISSION_CODES
from src.modules.permission.model import Permission
from src.modules.role.model import Role, role_permissions
from src.modules.role.model import user_roles
from src.modules.user.model import User
from src.utils.jwt_utils import encode_jwt
from src.utils.password_utils import hash_password


def _token(user_id: int) -> str:
    return encode_jwt({"sub": str(user_id)})


@pytest_asyncio.fixture
async def client(test_engine):
    Session = async_sessionmaker(test_engine, expire_on_commit=False)

    async def override_get_db():
        async with Session() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        c.session_factory = Session  # 供测试准备数据
        yield c
    app.dependency_overrides.clear()


async def _make_user(client, username, codes=(), superuser=False):
    async with client.session_factory() as db:
        user = User(username=username, email=f"{username}@example.com",
                    hashed_password=hash_password("123456"), is_superuser=superuser)
        db.add(user)
        await db.flush()
        if codes:
            role = Role(code=f"role_{username}", name=f"角色_{username}", description="")
            db.add(role)
            await db.flush()
            perms = []
            for code in codes:
                perm = await db.scalar(select(Permission).where(Permission.code == code))
                if perm is None:
                    perm = Permission(code=code, name=code, description=None)
                    db.add(perm)
                    await db.flush()
                perms.append(perm)
            role.permissions = perms
            user.roles = [role]
        await db.commit()
        return user.id
```
> 文件顶部补 `from sqlalchemy import select`。

测试用例（同文件）：

```python
@pytest.mark.asyncio
async def test_missing_and_invalid_token_return_401_envelope(client):
    r = await client.get("/api/v1/agents")
    assert r.status_code == 200 and r.json()["code"] == 401
    assert r.json()["message"] == "未登录或 token 已过期"
    r = await client.get("/api/v1/agents", headers={"Authorization": "Bearer bad.token.value"})
    assert r.json()["code"] == 401


@pytest.mark.asyncio
async def test_disabled_user_returns_401(client):
    uid = await _make_user(client, "disabled_u")
    async with client.session_factory() as db:
        u = await db.get(User, uid)
        u.is_active = False
        await db.commit()
    r = await client.get("/api/v1/agents", headers={"Authorization": f"Bearer {_token(uid)}"})
    assert r.json()["code"] == 401 and r.json()["message"] == "账号已被禁用"


@pytest.mark.asyncio
async def test_operator_readonly_vs_write_forbidden(client):
    async with client.session_factory() as db:
        for code in ALL_PERMISSION_CODES:
            db.add(Permission(code=code, name=code, description=None))
        await db.commit()
    uid = await _make_user(client, "operator_u", READONLY_PERMISSION_CODES)
    h = {"Authorization": f"Bearer {_token(uid)}"}
    assert (await client.get("/api/v1/agents", headers=h)).json()["code"] == 200
    r = await client.delete("/api/v1/agents/1", headers=h)
    assert r.status_code == 200 and r.json()["code"] == 403
    assert r.json()["message"] == "无权限执行该操作"


@pytest.mark.asyncio
async def test_superuser_bypasses_without_roles(client):
    uid = await _make_user(client, "root_u", superuser=True)
    h = {"Authorization": f"Bearer {_token(uid)}"}
    r = await client.get("/api/v1/roles/", headers=h)
    assert r.json()["code"] == 200
    r = await client.delete("/api/v1/agents/999999", headers=h)
    assert r.json()["code"] not in (401, 403)


@pytest.mark.asyncio
async def test_multi_role_union(client):
    # _make_user 只建一个角色；直接构造双角色用户
    async with client.session_factory() as db:
        p_list = Permission(code="agent:list", name="查看Agent", description=None)
        p_prompt = Permission(code="prompt:list", name="查看Prompt", description=None)
        r1 = Role(code="ra", name="A", description=""); r2 = Role(code="rb", name="B", description="")
        db.add_all([p_list, p_prompt, r1, r2]); await db.flush()
        r1.permissions = [p_list]; r2.permissions = [p_prompt]
        u = User(username="multi_u", email="m@example.com", hashed_password=hash_password("123456"))
        db.add(u); await db.flush(); u.roles = [r1, r2]
        await db.commit(); uid = u.id
    h = {"Authorization": f"Bearer {_token(uid)}"}
    assert (await client.get("/api/v1/agents", headers=h)).json()["code"] == 200
    assert (await client.get("/api/v1/prompts", headers=h)).json()["code"] == 200
    assert (await client.delete("/api/v1/agents/1", headers=h)).json()["code"] == 403


@pytest.mark.asyncio
async def test_permission_revocation_is_immediate(client):
    async with client.session_factory() as db:
        p = Permission(code="agent:delete", name="删除Agent", description=None)
        role = Role(code="deleter", name="删除者", description="")
        db.add_all([p, role]); await db.flush(); role.permissions = [p]
        u = User(username="revoke_u", email="r@example.com", hashed_password=hash_password("123456"))
        db.add(u); await db.flush(); u.roles = [role]
        await db.commit(); uid, rid = u.id, role.id
    h = {"Authorization": f"Bearer {_token(uid)}"}
    assert (await client.delete("/api/v1/agents/999999", headers=h)).json()["code"] not in (401, 403)
    async with client.session_factory() as db:
        await db.execute(delete(role_permissions).where(role_permissions.c.role_id == rid))
        await db.commit()
    assert (await client.delete("/api/v1/agents/999999", headers=h)).json()["code"] == 403


@pytest.mark.asyncio
async def test_me_returns_permissions_and_requires_login(client):
    assert (await client.get("/api/v1/users/me")).json()["code"] == 401
    admin_id = await _make_user(client, "me_admin", superuser=True)
    async with client.session_factory() as db:
        for code in ALL_PERMISSION_CODES:
            db.add(Permission(code=code, name=code, description=None))
        await db.commit()
    r = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {_token(admin_id)}"})
    assert r.json()["code"] == 200
    assert r.json()["data"]["permissions"] == ALL_PERMISSION_CODES
    uid = await _make_user(client, "me_user", ["agent:list", "prompt:create"])
    r = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {_token(uid)}"})
    data = r.json()["data"]
    assert data["permissions"] == ["agent:list", "prompt:create"]
    assert data["is_superuser"] is False
```
> 每个测试用例使用独立的 `client`（函数级 fixture，独立内存库），无需清理数据。

- [ ] **Step 2: 运行确认失败（在 Task 1~4 之前此文件会失败；若按顺序执行应在 Task 4 后直接通过，保留此步作为回归确认）**

Run: `python -m pytest test/test_rbac_api.py -v`
Expected: 全部 passed（若失败按实现缺陷修复，不修改断言语义）。

- [ ] **Step 3: 回归全部新增测试**

Run: `python -m pytest test/test_rbac_core.py test/test_rbac_seed.py test/test_rbac_me.py test/test_rbac_routes.py test/test_rbac_api.py -v`
Expected: 全部 passed。

---

### Task 6: 前端权限基础设施（服务层 + AuthContext + 守卫 + 403 + 错误提示 + 布局）

**Files:**
- Create: `app/src/services/permissions.ts`、`app/src/contexts/AuthContext.tsx`、`app/src/components/RequirePermission.tsx`、`app/src/components/ApiErrorToast.tsx`、`app/src/pages/Forbidden.tsx`
- Modify: `app/src/services/api/auth.ts`、`app/src/services/mock/auth.ts`、`app/src/services/auth.ts`、`app/src/services/api/client.ts`、`app/src/services/api/system.ts`、`app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx`

**Interfaces:**
- Produces:
  - `services/api/auth.ts`：`export interface CurrentUser { id: number; username: string; email: string; is_active: boolean; is_superuser: boolean; roles: { id: number; code: string; name: string }[]; permissions: string[] }`；`apiAuthService.getCurrentUser(): Promise<CurrentUser>`（`apiClient.get('/users/me')`）。
  - `services/mock/auth.ts`：`mockAuthService.getCurrentUser(): Promise<CurrentUser>`（从 localStorage `user` 读取基本信息 + 全部 48 权限码 + `is_superuser: true`）。
  - `services/auth.ts`：额外 `export type { CurrentUser } from './api/auth'`。
  - `contexts/AuthContext.tsx`：`AuthProvider({children})`、`useAuth()` 返回 `{ user, permissions: Set<string>, loading, error, hasPermission(code?: string): boolean, refresh(): Promise<void> }`；`hasPermission` 对 `undefined`/空返回 `true`，`user?.is_superuser` 返回 `true`。
  - `components/RequirePermission.tsx`：`default function RequirePermission({ permission, children }: { permission?: string; children: React.ReactNode })`。
  - `components/ApiErrorToast.tsx`：监听 `window` 的 `cg:api-error` 自定义事件并显示顶部浮动错误提示（4 秒自动消失）。
  - `pages/Forbidden.tsx`：403 说明 + 「返回首页」按钮（`useNavigate` 到 `/`）。

- [ ] **Step 1: 服务层实现**

1. `app/src/services/permissions.ts`：写 48 条完整权限码数组 `ALL_PERMISSION_CODES: string[]`（与 PRD FR-3.2 一致）。
2. `app/src/services/api/auth.ts`：定义 `CurrentUser`；导入 `apiClient`（来自 `./client`）；`apiAuthService` 增加 `getCurrentUser`。
3. `app/src/services/mock/auth.ts`：导入 `ALL_PERMISSION_CODES` 与 `CurrentUser` 类型；增加 `getCurrentUser` 返回 `{ id, username, email, is_active: true, is_superuser: true, roles: [{id:1, code:'admin', name:'管理员'}], permissions: [...ALL_PERMISSION_CODES] }`（username/email 取 localStorage `user`，无则默认 `admin`/`admin@example.com`）。
4. `app/src/services/auth.ts`：补充导出 `CurrentUser` 类型。
4.1 `app/src/services/api/system.ts`：`getCurrentUser()` 的返回类型改为从 `./auth` 导入的 `CurrentUser`（原 `BackendUser` 保留给其他接口使用）；`app/src/services/system.ts` 同步导出 `CurrentUser` 类型。
5. `app/src/services/api/client.ts`：重写 `handleResponse`：
   - 先尝试 `await res.json()` 得到 `json`（失败则 `null`）；
   - `const code = json?.code`；
   - 401 判断：`res.status === 401 || code === 401` → 若 `window.location.pathname !== '/login'` 则 `tokenStorage.remove()`、`localStorage.removeItem('user')`、`window.location.href = '/login'`；`throw new Error(json?.message || '未登录或 token 已过期')`；
   - 403 判断：`res.status === 403 || code === 403` → `message = json?.message || '无权限执行该操作'`；`window.dispatchEvent(new CustomEvent('cg:api-error', { detail: message }))`；`throw new Error(message)`；
   - `!res.ok` → 同样 dispatch 错误事件后 `throw new Error(\`API Error: ${res.status}\`)`；
   - 其他非 200 业务码 → dispatch 事件（`json.message || '请求失败'`）后 `throw new Error(...)`；
   - 成功返回 `json.data !== undefined ? json.data : json`。

- [ ] **Step 2: Context、守卫、403、错误提示组件**

1. `AuthContext.tsx`：
   - `refresh`：无 `tokenStorage.get()` 时置空并 `loading=false`；有 token 时 `setLoading(true)` → `await authService.getCurrentUser()` → 设置 `user` 与 `permissions = new Set(me.permissions)`；catch 设置 `error`（`e instanceof Error ? e.message : '用户信息加载失败'`）；finally `loading=false`。
   - `useEffect(() => { refresh() }, [refresh])`；`hasPermission` 用 `useCallback`；`useAuth` 在 Provider 外抛 `Error('useAuth must be used within AuthProvider')`。
   - `AuthProvider` 要 import `tokenStorage` from `@/services/api/client` 与 `authService` from `@/services/auth`。
2. `RequirePermission.tsx`：`loading` → `<div className="p-6 text-center text-muted-foreground">加载中...</div>`；`error` → 提示 + 「重试」按钮调用 `refresh`；`!hasPermission(permission)` → `<Forbidden />`；否则渲染 children。
3. `Forbidden.tsx`：居中的卡片，文案「403 无权限访问」/「您没有权限访问此页面」，`<Button onClick={() => navigate('/')}>返回首页</Button>`。
4. `ApiErrorToast.tsx`：`useState<string | null>`，`useEffect` 注册/清理 `window.addEventListener('cg:api-error', handler)`；非空时右上角固定定位显示（`fixed top-4 right-4 z-50 ...`），`setTimeout` 4 秒清除。

- [ ] **Step 3: 路由与布局接入**

1. `App.tsx`：
   - 导入 `AuthProvider`、`RequirePermission`、`Forbidden`。
   - 根布局路由改为：`<Route path="/" element={<AuthProvider><AuthGuard><DashboardLayout /></AuthGuard></AuthProvider>}>`。
   - 增加 `<Route path="403" element={<Forbidden />} />`。
   - 按下表用 `<RequirePermission permission="...">` 包裹页面元素（无权限/仅登录的路由直接渲染）：

| 路由 | 包裹权限 |
|------|---------|
| `agents` | `agent:list` |
| `agents/create` | `agent:create` |
| `agents/:id` | `agent:list` |
| `agents/:id/edit` | `agent:update` |
| `agents/:id/test` | `agent:list` |
| `agents/:id/versions` | `agent:list` |
| `agents/:id/monitor` | `agent:list` |
| `models` | `model:list` |
| `models/create` | `model:create` |
| `models/:id/edit` | `model:update` |
| `models/:id/test` | `model:list` |
| `models/providers` | `provider:list` |
| `prompts` | `prompt:list` |
| `prompts/create` | `prompt:create` |
| `prompts/:id/edit` | `prompt:update` |
| `prompts/:id/versions` | `prompt:list` |
| `knowledge` | `knowledge:list` |
| `knowledge/create` | `knowledge:create` |
| `knowledge/:id` | `knowledge:list` |
| `knowledge/:id/documents` | `knowledge:list` |
| `knowledge/:id/segments` | `knowledge:list` |
| `knowledge/:id/test` | `knowledge:test` |
| `tools` | `tool:list` |
| `tools/create` | `tool:create` |
| `tools/:id` | `tool:list` |
| `system/users` | `user:list` |
| `system/roles` | `role:list` |
| `system/permissions` | `permission:list` |
| 其他（index、profile、settings、conversations、analytics、system/api-keys/audit/alerts/settings、403、`*`） | 不包裹（仅登录） |

2. `App.tsx` 路由顺序注意：`models/providers` 必须保持位于 `models/:id/edit` 之外的正确匹配（现有顺序 `models/create`、`models/:id/edit`、`models/:id/test`、`models/providers` 中 `/models/providers` 不匹配 `:id/edit`/`:id/test`，保持不变即可）。
3. `DashboardLayout.tsx`：
   - `const { user, hasPermission } = useAuth()`；容器内最外层渲染 `<ApiErrorToast />`。
   - `menuItems` 增加可选 `permission`：Agent管理 `agent:list`、模型管理 `model:list`、Prompt管理 `prompt:list`、知识库 `knowledge:list`、工具管理 `tool:list`；其余无。
   - `systemMenuItems` 增加：用户管理 `user:list`、角色管理 `role:list`、权限管理 `permission:list`；其余无。
   - 渲染时过滤：`const visibleMenuItems = menuItems.filter(i => hasPermission(i.permission))`、`const visibleSystemItems = systemMenuItems.filter(i => hasPermission(i.permission))`；系统管理子菜单仅在 `visibleSystemItems.length > 0` 时渲染；面包屑仍用全量 `menuItems`/`systemMenuItems`。
   - 左下角用户区域显示 `user?.username` / `user?.email`（缺省保持「管理员」/空），头像首字取用户名首字符。
   - 退出登录沿用 `authService.logout()` + `navigate('/login')`。

- [ ] **Step 4: 验证**

Run: `cd app && npm.cmd run lint`
Expected: 新增文件 0 errors；改动的 `App.tsx`/`DashboardLayout.tsx`/`client.ts`/`auth.ts` 无新增 error。
Run: `cd app && npm.cmd run build 2>&1 | grep -E "error TS" | sed -E 's/\(.*//' | sort | uniq -c`
Expected: 新增文件（permissions.ts、AuthContext.tsx、RequirePermission.tsx、ApiErrorToast.tsx、Forbidden.tsx）不出现在错误清单中；对比 Baseline 无新增错误文件。

---

### Task 7: 页面按钮权限显隐（Agent / 模型 / Prompt / 工具）

**Files:**
- Modify: `app/src/pages/agent/List.tsx`、`agent/Detail.tsx`、`agent/Versions.tsx`
- Modify: `app/src/pages/model/List.tsx`、`model/Providers.tsx`、`model/Create.tsx`
- Modify: `app/src/pages/prompt/List.tsx`、`prompt/Create.tsx`、`prompt/Versions.tsx`
- Modify: `app/src/pages/tool/List.tsx`、`tool/Detail.tsx`

**Interfaces:**
- Consumes: `useAuth()`（`const { hasPermission } = useAuth()`）。

**改法：** 每个页面组件内调用 `useAuth()`，把下表对应 JSX 按钮包成 `{hasPermission('<code>') && ( ... )}`；弹窗内部确认按钮无需单独包裹（入口按钮已隐藏），但列表行的图标按钮（启停/编辑/删除）必须逐个包裹。

| 页面文件 | 需要包裹的操作元素 | 权限码 |
|---------|------------------|--------|
| `agent/List.tsx` | 「新建 Agent」按钮 | `agent:create` |
| `agent/List.tsx` | 行内启停图标按钮（Play/Pause） | `agent:status` |
| `agent/List.tsx` | 行内编辑图标按钮（Settings，跳 `/agents/:id/edit`） | `agent:update` |
| `agent/List.tsx` | 行内删除图标按钮（Trash2） | `agent:delete` |
| `agent/Detail.tsx` | 「编辑」按钮 | `agent:update` |
| `agent/Detail.tsx` | 启用/停用状态切换按钮（`handleToggleStatus`） | `agent:status` |
| `agent/Detail.tsx` | 「查看版本历史」按钮 | `agent:list`（页面已有，保持） |
| `agent/Versions.tsx` | 行内「回滚」按钮 | `agent:rollback` |
| `model/List.tsx` | 「供应商管理」按钮 | `provider:list` |
| `model/List.tsx` | 「添加模型」按钮 | `model:create` |
| `model/List.tsx` | 行内「编辑」按钮 | `model:update` |
| `model/List.tsx` | 行内「删除」按钮 | `model:delete` |
| `model/List.tsx` | 行内「测试」按钮 | `model:list`（页面已有，保持） |
| `model/Providers.tsx` | 「新增供应商」按钮 | `provider:create` |
| `model/Providers.tsx` | 行内「测试」按钮 | `provider:test` |
| `model/Providers.tsx` | 行内「编辑」按钮 | `provider:update` |
| `model/Providers.tsx` | 行内「删除」按钮 | `provider:delete` |
| `model/Create.tsx` | 「暂无供应商，请先添加供应商」链接按钮 | `provider:list` |
| `prompt/List.tsx` | 「创建 Prompt」按钮 | `prompt:create` |
| `prompt/List.tsx` | 行内草稿「发布」按钮（BookOpen 图标） | `prompt:publish` |
| `prompt/List.tsx` | 行内「编辑」按钮（Edit 图标） | `prompt:update` |
| `prompt/List.tsx` | 行内「版本」按钮 | `prompt:list`（页面已有，保持） |
| `prompt/List.tsx` | 行内「删除」按钮 | `prompt:delete` |
| `prompt/Create.tsx` | 顶部「发布」按钮 | `prompt:publish` |
| `prompt/Versions.tsx` | 行内「回滚」按钮 | `prompt:rollback` |
| `tool/List.tsx` | 「创建工具」按钮 | `tool:create` |
| `tool/List.tsx` | 行内启停图标按钮（ToggleRight/ToggleLeft） | `tool:status` |
| `tool/List.tsx` | 行内「编辑」按钮（Edit 图标，跳 `/tools/:id/edit`） | `tool:update` |
| `tool/List.tsx` | 行内「删除」按钮 | `tool:delete` |
| `tool/Detail.tsx` | 「编辑」按钮 | `tool:update` |
| `tool/Detail.tsx` | 「测试」按钮 | `tool:test` |

- [ ] **Step 1: 按上表修改各页面 JSX**
- [ ] **Step 2: 验证**

Run: `cd app && npm.cmd run lint`
Expected: 上述改动文件无新增 lint error（基线问题不计）。
Run: `cd app && npm.cmd run build 2>&1 | grep -E "error TS" | sed -E 's/\(.*//' | sort | uniq -c`
Expected: 与 Baseline 对比无新增错误文件/无明显新增行数（`knowledge/Detail.tsx`、`tool/Detail.tsx` 有基线错误，注意不新增）。

---

### Task 8: 页面按钮权限显隐（知识库 / 系统管理）

**Files:**
- Modify: `app/src/pages/knowledge/List.tsx`、`knowledge/Detail.tsx`、`knowledge/Documents.tsx`、`knowledge/Segments.tsx`
- Modify: `app/src/pages/system/Users.tsx`、`system/Roles.tsx`、`system/Permissions.tsx`

**Interfaces:**
- Consumes: `useAuth()`。

| 页面文件 | 需要包裹的操作元素 | 权限码 |
|---------|------------------|--------|
| `knowledge/List.tsx` | 「创建知识库」按钮 | `knowledge:create` |
| `knowledge/List.tsx` | 行内「删除」按钮 | `knowledge:delete` |
| `knowledge/Detail.tsx` | 「检索测试」跳转按钮 | `knowledge:test` |
| `knowledge/Detail.tsx` | 「上传文档」按钮（含对应隐藏 file input 一起包裹） | `knowledge:upload` |
| `knowledge/Detail.tsx` | 行内「重试」按钮（title="重试"） | `knowledge:retry` |
| `knowledge/Detail.tsx` | 行内「删除」按钮（title="删除"） | `knowledge:delete` |
| `knowledge/Detail.tsx` | 配置页签「保存配置」按钮 | `knowledge:update` |
| `knowledge/Documents.tsx` | 「上传文档」按钮（含对应隐藏 file input 一起包裹） | `knowledge:upload` |
| `knowledge/Documents.tsx` | 行内「重试」按钮（title="重试"） | `knowledge:retry` |
| `knowledge/Documents.tsx` | 行内「删除」按钮（title="删除"） | `knowledge:delete` |
| `knowledge/Segments.tsx` | 行内「编辑」按钮（Edit） | `knowledge:update` |
| `system/Users.tsx` | 「添加用户」按钮 | `user:create` |
| `system/Users.tsx` | 行内「分配角色」按钮（title="分配角色"） | `user:update` |
| `system/Users.tsx` | 行内「删除」按钮（title="删除"） | `user:delete` |
| `system/Roles.tsx` | 「创建角色」按钮 | `role:create` |
| `system/Roles.tsx` | 行内「编辑」按钮（title="编辑"） | `role:update` |
| `system/Roles.tsx` | 行内「分配权限」按钮（title="分配权限"） | `role:assign` |
| `system/Roles.tsx` | 行内「删除」按钮（title="删除"） | `role:delete` |
| `system/Permissions.tsx` | 「创建权限」按钮 | `permission:create` |
| `system/Permissions.tsx` | 行内「编辑」按钮（title="编辑"） | `permission:update` |
| `system/Permissions.tsx` | 行内「删除」按钮（title="删除"） | `permission:delete` |

- [ ] **Step 1: 按上表修改各页面 JSX**
- [ ] **Step 2: 验证**

Run: `cd app && npm.cmd run lint`
Expected: 改动文件无新增 lint error。
Run: `cd app && npm.cmd run build 2>&1 | grep -E "error TS" | sed -E 's/\(.*//' | sort | uniq -c`
Expected: 与 Baseline 对比无新增错误文件（`system/Roles.tsx`、`system/Permissions.tsx`、`knowledge/Detail.tsx` 有基线错误，不新增）。

---

### Task 9: 全量回归、初始化升级与手工验收

**Files:** 无新增（只验证；若发现缺陷回到对应任务修复）。

- [ ] **Step 1: 后端测试回归**

Run: `python -m pytest -q`
Expected: 除基线 2 个既有失败外全部 passed；新增 `test/test_rbac_*.py` 全部 passed。

- [ ] **Step 2: 对本地数据库执行初始化升级（AC-D2）**

Run: `python init_data.py`
Expected: 执行成功、无报错；再用 Python 检查 `chenguang.db`：
- `permissions` 表 48 条清单权限 + 保留管理员自建权限（若有）；5 条通配符权限不存在；
- `role_permissions` 无指向不存在权限的残留行；
- `admin` 角色关联全部 48 条；`operator` 角色含 9 条只读（及可能的手工追加）；
- `users` 存在 `admin`（`is_superuser=1`）与 `operator`（`is_superuser=0`，绑定 `operator` 角色）；
- 再执行一次 `python init_data.py` 无重复数据（幂等）。

- [ ] **Step 3: 前端检查**

Run: `cd app && npm.cmd run lint` 与 `npm.cmd run build`（对比 Baseline，不新增错误）。

- [ ] **Step 4: 手工验收（启动 `uvicorn src.main:app --port 8080 --reload` 与 `cd app && npm.cmd run dev`，`.env.local` 保持 `VITE_USE_MOCK=false`）**

按 PRD 第八章逐项确认（可参考 AC 表）：
1. 未登录调用 `GET /api/v1/agents`（浏览器或 curl）→ `{"code":401,"message":"未登录或 token 已过期",...}`。
2. `admin / 123456` 登录：所有菜单、按钮、业务流程与 V1 一致。
3. `operator / 123456` 登录：可见只读页面与列表；Agent 列表无新建/启停/编辑/删除按钮；知识库详情无上传/删除/重试，配置保存按钮不可见；用户/角色/权限管理页无创建/编辑/删除/分配按钮。
4. 直接访问 `/tools`（对无 `tool:list` 的测试角色）显示 403 页；直接访问 `/agents/create`（对仅 `agent:list` 的用户）显示 403 页；403 页「返回首页」可用。
5. 管理员在角色管理中给某角色移除权限后，该角色用户不重新登录刷新页面即进入 403 / 按钮消失（重新拉取 `/users/me` 后立即生效；后端接口即时 403）。
6. 篡改或删除 localStorage `access_token` 后访问任意页面 → 跳转 `/login`，不出现死循环。
7. 切换 `VITE_USE_MOCK=true` 重启前端（或临时环境变量）→ Mock 登录后所有菜单/按钮可见。

- [ ] **Step 5: 收尾**

确认 `git status` 仅包含本次预期变更，**不执行 git commit / push**；等待用户触发 `rongchuang-review-commit-push` 流程并提供 commit message。
