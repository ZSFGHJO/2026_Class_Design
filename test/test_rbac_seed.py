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
