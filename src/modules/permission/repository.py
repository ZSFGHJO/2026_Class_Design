from sqlalchemy.ext.asyncio import AsyncSession

from src.core.base_repository import BaseRepository
from src.modules.permission.model import Permission
from src.modules.role.model import role_permissions
from sqlalchemy import delete, select


class PermissionRepository(BaseRepository[Permission]):
    SEARCH_FIELDS = ["code", "name"]

    def __init__(self,db: AsyncSession) -> None:
        super().__init__(Permission,db)

    # 按照权限码查找权限功能
    # 为了编码方便，好多语言才引入了强类型检查
    async def get_by_code(self, code: str) -> Permission | None:
        return await self.db.scalar(select(Permission).where(Permission.code == code))

    async def get_by_ids(self, ids: list[int]) -> list[Permission]:
        result = await self.db.scalars(select(Permission).where(Permission.id.in_(ids)))
        return result.all()

    async def get_all_codes(self) -> list[str]:
        result = await self.db.scalars(select(Permission.code).order_by(Permission.id))
        return list(result.all())

    async def delete_role_links(self, permission_id: int) -> None:
        await self.db.execute(
            delete(role_permissions).where(role_permissions.c.permission_id == permission_id)
        )

        # 分页搜索

    async def search_page(self, offset: int,
                          limit: int,
                          keyword: str | None) -> tuple[list[Permission], int]:
        return await self.get_page(offset, limit, keyword, self.SEARCH_FIELDS)
