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
