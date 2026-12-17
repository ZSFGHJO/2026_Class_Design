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
