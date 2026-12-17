from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_user_permission_codes
from src.core.exceptions import BizException
from src.modules.permission.repository import PermissionRepository
from src.modules.role.repository import RoleRepository
from src.modules.user.model import User
from src.modules.user.schema import CurrentUserRead, RoleBrief, UserCreate
from src.modules.user.repository import UserRepository
from src.utils.password_utils import hash_password

class UserService:
    def __init__(self, db: AsyncSession):
        self.repo = UserRepository(db)
        self.role_repo = RoleRepository(db)
        self.permission_repo = PermissionRepository(db)

    async def get_current_user_info(self, user: User) -> CurrentUserRead:
        if user.is_superuser:
            codes = await self.permission_repo.get_all_codes()
        else:
            codes = sorted(get_user_permission_codes(user))
        return CurrentUserRead(
            id=user.id,
            username=user.username,
            email=user.email,
            is_active=user.is_active,
            is_superuser=user.is_superuser,
            roles=[RoleBrief.model_validate(r) for r in user.roles],
            permissions=codes,
        )

    async def create_user(self, data: UserCreate) -> User:
        if await self.repo.get_by_username(data.username):
            raise BizException(code=400, message="用户名已存在")
        if await self.repo.get_by_email(data.email):
            raise BizException(code=400, message="邮箱已存在")

        user = User(
            username=data.username,
            email=data.email,
            hashed_password=hash_password(data.password),  # 项目开发时用 bcrypt 等加密
        )
        return await self.repo.create(user)

    async def get_user(self, user_id: int) -> User:
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise BizException(code=404, message="用户不存在")
        return user

    async def list_users(self, offset: int = 0, limit: int = 100):
        return await self.repo.get_all(offset=offset, limit=limit)

    async def assign_roles(self, user_id: int, role_ids: list[int]) -> User:
        # 1. 查找用户，不存在抛异常
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise BizException(code=30001, message="用户不存在")

        # 2. 通过 RoleRepository.get_by_ids(role_ids) 批量查询角色
        role_list = await self.role_repo.get_by_ids(role_ids)

        # 3. 校验数量是否匹配
        if len(role_list) != len(role_ids):
            raise BizException(code=30002, message="有部分角色不存在")

        # 4. user.roles = role_list（整体替换）
        user.roles = role_list
        # 5. flush + refresh
        await self.repo.update(user)
        # 6. 返回 user
        return user

    async def get_user_with_roles(self, user_id: int) -> User:
        # 和 get_user 一样，但返回的 User 对象会自动带上 roles
        user = await self.repo.get_by_id(user_id)

        # 因为 User.roles 设置了 lazy="selectin"，所以不需要额外操作
        # user.roles  # 如果懒加载模式， . 一下，触发数据库查询即可
        # 直接复用 get_user 即可
        return user

    async def search_page(self, offset: int,
                          limit: int,
                          keyword: str | None) -> tuple[list[User], int]:
        return await self.repo.search_page(offset, limit, keyword)

    async def delete_user(self, user_id: int) -> None:
        # 先显式清理用户角色关联（SQLite 未开启外键级联），再删除用户
        await self.repo.delete_user_role_links(user_id)
        await self.repo.delete_by_id(user_id)