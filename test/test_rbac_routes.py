from typing import Any

from fastapi.routing import APIRoute

from src.core.deps import get_current_user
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


def _iter_route_contexts() -> list[Any]:
    """兼容 APIRoute 与 FastAPI 0.168 `_IncludedRouter` 两种路由结构"""
    contexts: list[Any] = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            contexts.append(route)
        elif hasattr(route, "effective_route_contexts"):
            contexts.extend(route.effective_route_contexts())
    return contexts


def _declared_codes(route: Any) -> set[str]:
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


def _has_dependency(route: Any, target: Any) -> bool:
    def walk(dep) -> bool:
        if getattr(dep, "call", None) is target:
            return True
        return any(walk(sub) for sub in dep.dependencies)

    return any(walk(dep) for dep in route.dependant.dependencies)


def _route_contexts_by_key() -> dict[tuple[str, str], Any]:
    contexts: dict[tuple[str, str], Any] = {}
    for route in _iter_route_contexts():
        if not route.path.startswith("/api/v1"):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            contexts[(method, route.path)] = route
    return contexts


def test_all_api_routes_covered():
    seen = set()
    for route in _iter_route_contexts():
        if not route.path.startswith("/api/v1"):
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
    assert seen == set(PROTECTED) | set(UNPROTECTED)
    assert len(PROTECTED) == 72


def test_health_route_has_no_permission_code():
    health_routes = [
        route for route in app.routes
        if isinstance(route, APIRoute) and route.path == "/health"
    ]
    assert len(health_routes) == 1
    for route in health_routes:
        for method in route.methods - {"HEAD", "OPTIONS"}:
            assert _declared_codes(route) == set(), f"{(method, route.path)} 不应声明权限码"


def test_users_me_still_depends_on_authentication():
    route = _route_contexts_by_key()[("GET", "/api/v1/users/me")]
    assert _declared_codes(route) == set()
    assert _has_dependency(route, get_current_user), "GET /api/v1/users/me 必须依赖 get_current_user"


def test_public_routes_have_no_auth_or_permission_dependency():
    contexts = _route_contexts_by_key()
    for key in (
        ("GET", "/api/v1/captcha"),
        ("POST", "/api/v1/captcha"),
        ("POST", "/api/v1/auth/login"),
    ):
        route = contexts[key]
        assert _declared_codes(route) == set(), f"{key} 不应声明权限码"
        assert not _has_dependency(route, get_current_user), f"{key} 不应依赖 get_current_user"
