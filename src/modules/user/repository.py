from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.base_repository import BaseRepository
from src.modules.role.model import user_roles
from src.modules.user.model import User

class UserRepository(BaseRepository[User]):
    SEARCH_FIELDS = [
        'username',
        'email'
    ]
    def __init__(self, db: AsyncSession):
        super().__init__(User, db)

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    # 分页搜索
    async def search_page(self, offset: int,
                          limit: int,
                          keyword: str | None) -> tuple[list[User], int]:
        return await self.get_page(offset, limit,keyword,self.SEARCH_FIELDS)

    async def delete_user_role_links(self, user_id: int) -> None:
        # 显式清理用户角色关联（SQLite 未开启外键级联）
        await self.db.execute(
            delete(user_roles).where(user_roles.c.user_id == user_id)
        )
