"""RBAC 后端 API 集成测试：真实 FastAPI app + 真实 SQLAlchemy（内存 SQLite）。"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import jwt
import pytest
import pytest_asyncio
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.core.permissions import ALL_PERMISSION_CODES, READONLY_PERMISSION_CODES
from src.infra.database import get_db
from src.main import app
from src.modules.permission.model import Permission
from src.modules.role.model import Role
from src.modules.user.model import User
from src.utils.jwt_utils import ALGORITHM, SECRET_KEY, encode_jwt


# ---------------------------------------------------------------------------
# Fixtures & helpers
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def session_factory(test_engine):
    return async_sessionmaker(test_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def api(session_factory):
    """提供带依赖覆盖的真实 FastAPI 测试客户端。"""

    async def override_get_db():
        async with session_factory() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield SimpleNamespace(client=client, session_factory=session_factory)
    finally:
        app.dependency_overrides.clear()


def auth_header(user_id: int) -> dict[str, str]:
    return {"Authorization": f"Bearer {encode_jwt({'sub': str(user_id)})}"}


async def _ensure_permissions(session, codes: list[str]) -> list[Permission]:
    perms: list[Permission] = []
    for code in codes:
        perm = await session.scalar(select(Permission).where(Permission.code == code))
        if perm is None:
            perm = Permission(code=code, name=code, description="")
            session.add(perm)
            await session.flush()
        perms.append(perm)
    return perms


async def create_user(
    session_factory,
    username: str,
    *,
    is_superuser: bool = False,
    is_active: bool = True,
    role_specs: list[tuple[str, list[str]]] | None = None,
) -> dict:
    """创建用户；role_specs 为 [(role_code, [permission_code, ...]), ...]。返回 id 与角色映射。"""
    async with session_factory() as session:
        roles: list[Role] = []
        for role_code, perm_codes in role_specs or []:
            perms = await _ensure_permissions(session, perm_codes)
            role = Role(code=role_code, name=role_code, description="", permissions=perms)
            session.add(role)
            roles.append(role)
        user = User(
            username=username,
            email=f"{username}@example.com",
            hashed_password="x",
            is_superuser=is_superuser,
            is_active=is_active,
            roles=roles,
        )
        session.add(user)
        await session.commit()
        return {
            "id": user.id,
            "role_ids": {r.code: r.id for r in roles},
        }


async def seed_permissions(session_factory, codes: list[str]) -> dict[str, int]:
    async with session_factory() as session:
        perms = await _ensure_permissions(session, codes)
        await session.commit()
        return {p.code: p.id for p in perms}


async def get_permission_id(session_factory, code: str) -> int:
    async with session_factory() as session:
        perm_id = await session.scalar(select(Permission.id).where(Permission.code == code))
        assert perm_id is not None, f"权限 {code} 未初始化"
        return perm_id


async def get_role_permission_codes(session_factory, role_id: int) -> set[str]:
    async with session_factory() as session:
        role = await session.get(Role, role_id)
        assert role is not None
        return {p.code for p in role.permissions}


# ---------------------------------------------------------------------------
# A. 认证（AC-A1 ~ AC-A5）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_missing_authorization_returns_401(api):
    resp = await api.client.get("/api/v1/agents")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 401
    assert body["message"] == "未登录或 token 已过期"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "authorization",
    ["Bearer not-a-jwt", "Bearer", "Basic dXNlcjpwYXNz", "Token abc"],
)
async def test_malformed_authorization_headers_return_401(api, authorization):
    resp = await api.client.get("/api/v1/agents", headers={"Authorization": authorization})
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"code": 401, "message": "未登录或 token 已过期", "data": None}


@pytest.mark.asyncio
async def test_expired_and_forged_tokens_return_401(api):
    uid = (await create_user(api.session_factory, "expired_user"))["id"]

    expired_payload = {
        "sub": str(uid),
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
    }
    expired_token = jwt.encode(expired_payload, SECRET_KEY, algorithm=ALGORITHM)

    forged_payload = {
        "sub": str(uid),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
    }
    forged_token = jwt.encode(
        forged_payload,
        "wrong-secret-key-with-at-least-32-bytes!!",
        algorithm=ALGORITHM,
    )

    for token in (expired_token, forged_token):
        resp = await api.client.get(
            "/api/v1/agents", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        assert resp.json()["code"] == 401
        assert resp.json()["message"] == "未登录或 token 已过期"


@pytest.mark.asyncio
async def test_token_for_nonexistent_user_returns_401(api):
    resp = await api.client.get("/api/v1/agents", headers=auth_header(999999))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 401
    assert body["message"] == "用户不存在"


@pytest.mark.asyncio
async def test_disabled_user_token_returns_401(api):
    uid = (await create_user(api.session_factory, "disabled_user", is_active=False))["id"]
    resp = await api.client.get("/api/v1/agents", headers=auth_header(uid))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 401
    assert body["message"] == "账号已被禁用"


@pytest.mark.asyncio
async def test_public_endpoints_allow_anonymous(api):
    health = await api.client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    captcha = await api.client.get("/api/v1/captcha")
    assert captcha.status_code == 200
    captcha_body = captcha.json()
    assert captcha_body["code"] == 200
    assert captcha_body["data"]["key"]
    assert captcha_body["data"]["image"].startswith("data:image/png;base64,")

    verify = await api.client.post(
        "/api/v1/captcha", json={"key": "nonexistent-key", "code": "ABCD"}
    )
    assert verify.status_code == 200
    assert verify.json()["code"] == 10001

    login = await api.client.post(
        "/api/v1/auth/login",
        json={
            "username": "nobody",
            "password": "whatever",
            "captcha_key": "nonexistent-key",
            "captcha_code": "ABCD",
        },
    )
    assert login.status_code == 200
    assert login.json()["code"] == 10001


@pytest.mark.asyncio
async def test_users_me_with_valid_token(api):
    uid = (await create_user(api.session_factory, "plain_user"))["id"]
    resp = await api.client.get("/api/v1/users/me", headers=auth_header(uid))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    data = body["data"]
    for field in (
        "id", "username", "email", "is_active", "is_superuser", "roles", "permissions",
    ):
        assert field in data
    assert data["id"] == uid
    assert data["username"] == "plain_user"
    assert data["is_active"] is True
    assert data["is_superuser"] is False
    assert data["roles"] == []
    assert data["permissions"] == []


# ---------------------------------------------------------------------------
# B. 授权
# ---------------------------------------------------------------------------

READ_ENDPOINTS = [
    "/api/v1/agents",
    "/api/v1/providers",
    "/api/v1/models",
    "/api/v1/prompts",
    "/api/v1/knowledge-bases",
    "/api/v1/tools",
    "/api/v1/roles/",
    "/api/v1/permissions/",
    "/api/v1/users/search",
    "/api/v1/users/me",
]


@pytest.mark.asyncio
async def test_superuser_bypasses_all_permissions(api):
    """AC-B2：超管无任何角色时全部放行。"""
    uid = (await create_user(api.session_factory, "root", is_superuser=True))["id"]
    headers = auth_header(uid)

    for url in READ_ENDPOINTS:
        resp = await api.client.get(url, headers=headers)
        assert resp.status_code == 200, url
        assert resp.json()["code"] == 200, f"{url} -> {resp.json()}"

    write_cases = [
        ("DELETE", "/api/v1/agents/999999", {}),
        ("POST", "/api/v1/agents/999999/start", {}),
        ("POST", "/api/v1/agents/999999/stop", {}),
        ("POST", "/api/v1/agents/999999/publish", {"json": {"changelog": ""}}),
        ("POST", "/api/v1/agents/999999/rollback", {"json": {"version_id": 1}}),
        ("PUT", "/api/v1/providers/999999", {"json": {"name": "x"}}),
        ("POST", "/api/v1/providers/999999/test", {}),
        ("DELETE", "/api/v1/providers/999999", {}),
        ("PUT", "/api/v1/models/999999", {"json": {"name": "x"}}),
        ("DELETE", "/api/v1/models/999999", {}),
        ("PUT", "/api/v1/prompts/999999", {"json": {"name": "x"}}),
        ("DELETE", "/api/v1/prompts/999999", {}),
        ("POST", "/api/v1/prompts/999999/publish", {"json": {"changelog": ""}}),
        ("POST", "/api/v1/prompts/999999/rollback", {"json": {"version_id": 1}}),
        ("PUT", "/api/v1/knowledge-bases/999999", {"json": {"name": "x"}}),
        ("DELETE", "/api/v1/knowledge-bases/999999", {}),
        (
            "POST",
            "/api/v1/knowledge-bases/999999/documents",
            {"files": {"file": ("t.txt", b"hello", "text/plain")}},
        ),
        ("DELETE", "/api/v1/knowledge-bases/999999/documents/999999", {}),
        ("POST", "/api/v1/knowledge-bases/999999/documents/999999/retry", {}),
        (
            "PUT",
            "/api/v1/knowledge-bases/999999/segments/999999",
            {"json": {"content": "x"}},
        ),
        ("DELETE", "/api/v1/knowledge-bases/999999/segments/999999", {}),
        (
            "POST",
            "/api/v1/knowledge-bases/999999/retrieval-test",
            {"json": {"query": "q"}},
        ),
        ("PUT", "/api/v1/tools/999999", {"json": {"name": "x"}}),
        ("DELETE", "/api/v1/tools/999999", {}),
        ("POST", "/api/v1/tools/999999/enable", {}),
        ("POST", "/api/v1/tools/999999/disable", {}),
        ("POST", "/api/v1/tools/999999/test", {"json": {"input": {}}}),
        ("PUT", "/api/v1/users/999999/roles", {"json": {"role_ids": []}}),
        ("DELETE", "/api/v1/users/999999", {}),
        ("PUT", "/api/v1/roles/999999", {"json": {"name": "x"}}),
        ("DELETE", "/api/v1/roles/999999", {}),
        ("PUT", "/api/v1/roles/999999/permissions", {"json": {"permission_ids": []}}),
        ("PUT", "/api/v1/permissions/999999", {"json": {"name": "x"}}),
        ("DELETE", "/api/v1/permissions/999999", {}),
    ]
    for method, url, kwargs in write_cases:
        resp = await api.client.request(method, url, headers=headers, **kwargs)
        assert resp.status_code == 200, f"{method} {url} HTTP {resp.status_code}"
        assert resp.json()["code"] not in (401, 403), f"{method} {url} -> {resp.json()}"


@pytest.mark.asyncio
async def test_operator_readonly_endpoints_allowed(api):
    """AC-B3：只读角色可访问全部只读接口。"""
    uid = (
        await create_user(
            api.session_factory,
            "operator",
            role_specs=[("operator", list(READONLY_PERMISSION_CODES))],
        )
    )["id"]
    headers = auth_header(uid)

    for url in READ_ENDPOINTS:
        resp = await api.client.get(url, headers=headers)
        assert resp.status_code == 200, url
        assert resp.json()["code"] == 200, f"{url} -> {resp.json()}"


WRITE_CASES = [
    # agent
    pytest.param(
        "POST", "/api/v1/agents",
        {"json": {"name": "a", "type": "chat"}}, id="agent-create",
    ),
    pytest.param("POST", "/api/v1/agents/1/start", {}, id="agent-start"),
    pytest.param("POST", "/api/v1/agents/1/stop", {}, id="agent-stop"),
    pytest.param(
        "POST", "/api/v1/agents/1/publish",
        {"json": {"changelog": "v"}}, id="agent-publish",
    ),
    pytest.param(
        "POST", "/api/v1/agents/1/rollback",
        {"json": {"version_id": 1}}, id="agent-rollback",
    ),
    pytest.param(
        "PUT", "/api/v1/agents/1", {"json": {"name": "x"}}, id="agent-update",
    ),
    pytest.param("DELETE", "/api/v1/agents/1", {}, id="agent-delete"),
    # provider
    pytest.param(
        "POST", "/api/v1/providers",
        {"json": {"name": "p", "type": "openai", "endpoint": "http://x"}},
        id="provider-create",
    ),
    pytest.param("POST", "/api/v1/providers/1/test", {}, id="provider-test"),
    pytest.param(
        "PUT", "/api/v1/providers/1", {"json": {"name": "p2"}},
        id="provider-update",
    ),
    pytest.param("DELETE", "/api/v1/providers/1", {}, id="provider-delete"),
    # model
    pytest.param(
        "POST", "/api/v1/models",
        {"json": {"name": "m", "model_id": "gpt-4", "provider_id": 1}},
        id="model-create",
    ),
    pytest.param("PUT", "/api/v1/models/1", {"json": {"name": "m2"}}, id="model-update"),
    pytest.param("DELETE", "/api/v1/models/1", {}, id="model-delete"),
    # prompt
    pytest.param(
        "POST", "/api/v1/prompts", {"json": {"name": "p", "content": "hi"}},
        id="prompt-create",
    ),
    pytest.param(
        "PUT", "/api/v1/prompts/1", {"json": {"name": "p2"}}, id="prompt-update",
    ),
    pytest.param("DELETE", "/api/v1/prompts/1", {}, id="prompt-delete"),
    pytest.param(
        "POST", "/api/v1/prompts/1/publish",
        {"json": {"changelog": "v"}}, id="prompt-publish",
    ),
    pytest.param(
        "POST", "/api/v1/prompts/1/rollback",
        {"json": {"version_id": 1}}, id="prompt-rollback",
    ),
    # knowledge
    pytest.param(
        "POST", "/api/v1/knowledge-bases", {"json": {"name": "kb"}},
        id="knowledge-create",
    ),
    pytest.param(
        "PUT", "/api/v1/knowledge-bases/1", {"json": {"name": "kb2"}},
        id="knowledge-update",
    ),
    pytest.param(
        "PUT", "/api/v1/knowledge-bases/1/config",
        {"json": {"chunk_size": 500}}, id="knowledge-update-config",
    ),
    pytest.param(
        "DELETE", "/api/v1/knowledge-bases/1", {}, id="knowledge-delete",
    ),
    pytest.param(
        "POST", "/api/v1/knowledge-bases/1/documents",
        {"files": {"file": ("test.txt", b"hello", "text/plain")}},
        id="knowledge-upload",
    ),
    pytest.param(
        "DELETE", "/api/v1/knowledge-bases/1/documents/1", {},
        id="knowledge-delete-document",
    ),
    pytest.param(
        "POST", "/api/v1/knowledge-bases/1/documents/1/retry", {},
        id="knowledge-retry-document",
    ),
    pytest.param(
        "PUT", "/api/v1/knowledge-bases/1/segments/1",
        {"json": {"content": "c"}}, id="knowledge-update-segment",
    ),
    pytest.param(
        "DELETE", "/api/v1/knowledge-bases/1/segments/1", {},
        id="knowledge-delete-segment",
    ),
    pytest.param(
        "POST", "/api/v1/knowledge-bases/1/retrieval-test",
        {"json": {"query": "q"}}, id="knowledge-retrieval-test",
    ),
    # tool
    pytest.param(
        "POST", "/api/v1/tools", {"json": {"name": "t", "type": "builtin"}},
        id="tool-create",
    ),
    pytest.param("PUT", "/api/v1/tools/1", {"json": {"name": "t2"}}, id="tool-update"),
    pytest.param("DELETE", "/api/v1/tools/1", {}, id="tool-delete"),
    pytest.param("POST", "/api/v1/tools/1/enable", {}, id="tool-enable"),
    pytest.param("POST", "/api/v1/tools/1/disable", {}, id="tool-disable"),
    pytest.param(
        "POST", "/api/v1/tools/1/test", {"json": {"input": {}}}, id="tool-test",
    ),
    # user
    pytest.param(
        "POST", "/api/v1/users",
        {"json": {"username": "newu", "email": "newu@example.com", "password": "pw"}},
        id="user-create",
    ),
    pytest.param(
        "PUT", "/api/v1/users/1/roles", {"json": {"role_ids": [1]}},
        id="user-assign-roles",
    ),
    pytest.param("DELETE", "/api/v1/users/1", {}, id="user-delete"),
    # role
    pytest.param(
        "POST", "/api/v1/roles", {"json": {"code": "r1", "name": "n"}},
        id="role-create",
    ),
    pytest.param("PUT", "/api/v1/roles/1", {"json": {"name": "n2"}}, id="role-update"),
    pytest.param("DELETE", "/api/v1/roles/1", {}, id="role-delete"),
    pytest.param(
        "PUT", "/api/v1/roles/1/permissions",
        {"json": {"permission_ids": [1]}}, id="role-assign-permissions",
    ),
    # permission
    pytest.param(
        "POST", "/api/v1/permissions",
        {"json": {"code": "x:y", "name": "n"}}, id="permission-create",
    ),
    pytest.param(
        "PUT", "/api/v1/permissions/1", {"json": {"name": "n2"}},
        id="permission-update",
    ),
    pytest.param(
        "DELETE", "/api/v1/permissions/1", {}, id="permission-delete",
    ),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("method,url,kwargs", WRITE_CASES)
async def test_operator_write_endpoints_forbidden(api, method, url, kwargs):
    """AC-B4：operator 无写权限时全部返回 403。"""
    uid = (
        await create_user(
            api.session_factory,
            "operator",
            role_specs=[("operator", list(READONLY_PERMISSION_CODES))],
        )
    )["id"]
    resp = await api.client.request(method, url, headers=auth_header(uid), **kwargs)
    assert resp.status_code == 200, f"{method} {url} HTTP {resp.status_code}"
    body = resp.json()
    assert body["code"] == 403, f"{method} {url} -> {body}"
    assert body["message"] == "无权限执行该操作"


@pytest.mark.asyncio
async def test_single_permission_role(api):
    """AC-B5：仅含 agent:create 的角色可创建 Agent，但列表 403。"""
    uid = (
        await create_user(
            api.session_factory, "creator", role_specs=[("creator", ["agent:create"])]
        )
    )["id"]
    headers = auth_header(uid)

    created = await api.client.post(
        "/api/v1/agents", headers=headers, json={"name": "agent-a", "type": "chat"}
    )
    assert created.json()["code"] == 200
    assert created.json()["data"]["name"] == "agent-a"

    listed = await api.client.get("/api/v1/agents", headers=headers)
    assert listed.json()["code"] == 403
    assert listed.json()["message"] == "无权限执行该操作"


@pytest.mark.asyncio
async def test_role_permission_revocation_takes_effect_immediately(api):
    """AC-B6：角色权限被管理员收回后，同一 token 立即 403。"""
    created = await create_user(
        api.session_factory,
        "revokee",
        role_specs=[("revokee_role", ["agent:create", "agent:list"])],
    )
    uid = created["id"]
    role_id = created["role_ids"]["revokee_role"]
    headers = auth_header(uid)

    first = await api.client.post(
        "/api/v1/agents", headers=headers, json={"name": "before-revoke", "type": "chat"}
    )
    assert first.json()["code"] == 200

    admin_id = (await create_user(api.session_factory, "admin", is_superuser=True))["id"]
    agent_list_perm_id = await get_permission_id(api.session_factory, "agent:list")

    updated = await api.client.put(
        f"/api/v1/roles/{role_id}/permissions",
        headers=auth_header(admin_id),
        json={"permission_ids": [agent_list_perm_id]},
    )
    assert updated.json()["code"] == 200

    second = await api.client.post(
        "/api/v1/agents", headers=headers, json={"name": "after-revoke", "type": "chat"}
    )
    assert second.json()["code"] == 403
    assert second.json()["message"] == "无权限执行该操作"

    listed = await api.client.get("/api/v1/agents", headers=headers)
    assert listed.json()["code"] == 200


@pytest.mark.asyncio
async def test_multi_role_permission_union(api):
    """AC-B7：多角色权限取并集。"""
    uid = (
        await create_user(
            api.session_factory,
            "multi",
            role_specs=[
                ("role_a", ["agent:list"]),
                ("role_b", ["prompt:create"]),
            ],
        )
    )["id"]
    headers = auth_header(uid)

    agents = await api.client.get("/api/v1/agents", headers=headers)
    assert agents.json()["code"] == 200

    prompt = await api.client.post(
        "/api/v1/prompts", headers=headers, json={"name": "p1", "content": "hello"}
    )
    assert prompt.json()["code"] == 200

    denied = await api.client.delete("/api/v1/agents/1", headers=headers)
    assert denied.json()["code"] == 403


@pytest.mark.asyncio
async def test_forbidden_takes_precedence_over_not_found(api):
    """AC-B8：无权限优先于资源不存在，越权请求不泄露资源是否存在。"""
    no_perm_uid = (await create_user(api.session_factory, "nodel"))["id"]
    denied = await api.client.delete(
        "/api/v1/models/999999", headers=auth_header(no_perm_uid)
    )
    assert denied.json()["code"] == 403
    assert denied.json()["message"] == "无权限执行该操作"

    with_perm_uid = (
        await create_user(
            api.session_factory, "deleter", role_specs=[("deleter", ["model:delete"])]
        )
    )["id"]
    not_found = await api.client.delete(
        "/api/v1/models/999999", headers=auth_header(with_perm_uid)
    )
    assert not_found.status_code == 200
    assert not_found.json()["code"] not in (401, 403)


@pytest.mark.asyncio
async def test_assign_permissions_validation(api):
    """role-plan Task 2：分配权限校验无效 ID，合法 ID 生效并可查询。"""
    created = await create_user(
        api.session_factory,
        "holder",
        role_specs=[("target_role", [])],
    )
    role_id = created["role_ids"]["target_role"]
    admin_id = (await create_user(api.session_factory, "admin", is_superuser=True))["id"]
    admin_headers = auth_header(admin_id)

    invalid = await api.client.put(
        f"/api/v1/roles/{role_id}/permissions",
        headers=admin_headers,
        json={"permission_ids": [999999]},
    )
    assert invalid.status_code == 200
    assert invalid.json()["code"] != 200

    perm_ids = await seed_permissions(api.session_factory, ["role:list", "role:update"])
    valid = await api.client.put(
        f"/api/v1/roles/{role_id}/permissions",
        headers=admin_headers,
        json={"permission_ids": list(perm_ids.values())},
    )
    assert valid.json()["code"] == 200
    assert {p["code"] for p in valid.json()["data"]["permissions"]} == {
        "role:list",
        "role:update",
    }

    fetched = await api.client.get(
        f"/api/v1/roles/{role_id}", headers=admin_headers
    )
    assert fetched.json()["code"] == 200
    assert {p["code"] for p in fetched.json()["data"]["permissions"]} == {
        "role:list",
        "role:update",
    }
    assert await get_role_permission_codes(api.session_factory, role_id) == {
        "role:list",
        "role:update",
    }


@pytest.mark.asyncio
async def test_users_me_superuser_returns_all_db_codes(api):
    """AC-B9：超管无角色时 permissions 等于数据库全部权限码（含管理员自建码）。"""
    codes = list(ALL_PERMISSION_CODES) + ["report:export"]
    await seed_permissions(api.session_factory, codes)
    uid = (await create_user(api.session_factory, "root", is_superuser=True))["id"]

    resp = await api.client.get("/api/v1/users/me", headers=auth_header(uid))
    body = resp.json()
    assert body["code"] == 200
    data = body["data"]
    assert data["is_superuser"] is True
    assert data["roles"] == []
    assert len(data["permissions"]) == len(codes)
    assert set(data["permissions"]) == set(codes)
    assert "report:export" in data["permissions"]


@pytest.mark.asyncio
async def test_users_me_multi_role_union_dedup(api):
    """AC-B10：普通用户 permissions 为多角色并集、去重、不含其他权限。"""
    await seed_permissions(api.session_factory, ["model:delete"])
    uid = (
        await create_user(
            api.session_factory,
            "multi_me",
            role_specs=[
                ("r1", ["agent:list", "prompt:create"]),
                ("r2", ["agent:list", "prompt:list"]),
            ],
        )
    )["id"]

    resp = await api.client.get("/api/v1/users/me", headers=auth_header(uid))
    body = resp.json()
    assert body["code"] == 200
    data = body["data"]
    assert data["permissions"] == ["agent:list", "prompt:create", "prompt:list"]
    assert len(data["permissions"]) == len(set(data["permissions"]))
    assert "model:delete" not in data["permissions"]
    assert {r["code"] for r in data["roles"]} == {"r1", "r2"}


@pytest.mark.asyncio
async def test_denied_request_writes_warning_log(api):
    """拒绝日志：无权限请求记录用户 id 与所需权限码。"""
    uid = (
        await create_user(
            api.session_factory,
            "logged",
            role_specs=[("logged_role", list(READONLY_PERMISSION_CODES))],
        )
    )["id"]

    messages: list[str] = []
    sink_id = logger.add(messages.append, level="WARNING", format="{message}")
    try:
        resp = await api.client.post(
            "/api/v1/agents",
            headers=auth_header(uid),
            json={"name": "a", "type": "chat"},
        )
    finally:
        logger.remove(sink_id)

    assert resp.json()["code"] == 403
    expected = f"用户 {uid} 缺少权限 agent:create，拒绝访问"
    assert any(expected in msg for msg in messages), messages
