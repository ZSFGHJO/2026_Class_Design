import pytest
from sqlalchemy import func, insert as sa_insert, select

from src.modules.permission.model import Permission
from src.modules.permission.repository import PermissionRepository
from src.modules.prompt.model import Prompt, PromptVersion
from src.modules.prompt.service import PromptService
from src.modules.role.model import Role, role_permissions
from src.modules.role.service import RoleService
from src.modules.user.model import User, user_roles
from src.modules.user.service import UserService


async def _count(db, stmt) -> int:
    return (await db.execute(stmt)).scalar() or 0


@pytest.mark.asyncio
async def test_delete_user_cleans_user_roles(db_session):
    role = Role(code="r1", name="r1", description="")
    user = User(username="u1", email="u1@example.com", hashed_password="x")
    db_session.add_all([role, user])
    await db_session.flush()
    await db_session.execute(
        sa_insert(user_roles).values(user_id=user.id, role_id=role.id)
    )
    await db_session.commit()

    await UserService(db_session).delete_user(user.id)
    await db_session.commit()

    assert await db_session.get(User, user.id) is None
    cnt = await _count(
        db_session,
        select(func.count()).select_from(user_roles).where(
            user_roles.c.user_id == user.id
        ),
    )
    assert cnt == 0


@pytest.mark.asyncio
async def test_delete_role_cleans_role_permissions_and_user_roles(db_session):
    role = Role(code="r1", name="r1", description="")
    perm = Permission(code="x:y", name="x", description=None)
    user = User(username="u1", email="u1@example.com", hashed_password="x")
    db_session.add_all([role, perm, user])
    await db_session.flush()
    await db_session.execute(
        sa_insert(role_permissions).values(role_id=role.id, permission_id=perm.id)
    )
    await db_session.execute(
        sa_insert(user_roles).values(user_id=user.id, role_id=role.id)
    )
    await db_session.commit()

    await RoleService(db_session).delete_role(role.id)
    await db_session.commit()

    assert await db_session.get(Role, role.id) is None
    rp_cnt = await _count(
        db_session,
        select(func.count()).select_from(role_permissions).where(
            role_permissions.c.role_id == role.id
        ),
    )
    assert rp_cnt == 0
    ur_cnt = await _count(
        db_session,
        select(func.count()).select_from(user_roles).where(
            user_roles.c.role_id == role.id
        ),
    )
    assert ur_cnt == 0


@pytest.mark.asyncio
async def test_delete_prompt_cleans_prompt_versions(db_session):
    prompt = Prompt(name="p1", content="hello")
    db_session.add(prompt)
    await db_session.flush()
    db_session.add_all([
        PromptVersion(prompt_id=prompt.id, version="v1.0", content="c1"),
        PromptVersion(prompt_id=prompt.id, version="v1.1", content="c2"),
    ])
    await db_session.commit()

    await PromptService(db_session).delete_prompt(prompt.id)
    await db_session.commit()

    assert await db_session.get(Prompt, prompt.id) is None
    cnt = await _count(
        db_session,
        select(func.count()).select_from(PromptVersion).where(
            PromptVersion.prompt_id == prompt.id
        ),
    )
    assert cnt == 0


@pytest.mark.asyncio
async def test_get_all_codes_ordered_by_id(db_session):
    db_session.add_all([
        Permission(code="z:z", name="z", description=None),
        Permission(code="a:a", name="a", description=None),
        Permission(code="m:m", name="m", description=None),
    ])
    await db_session.commit()

    codes = await PermissionRepository(db_session).get_all_codes()
    assert codes == ["z:z", "a:a", "m:m"]
