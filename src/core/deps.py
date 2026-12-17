from collections.abc import Callable

from fastapi import Depends
from fastapi.params import Query
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.exceptions import (
    BizException,
    ERR_FORBIDDEN,
    ERR_FORBIDDEN_MSG,
    ERR_UNAUTHENTICATED,
    ERR_UNAUTHENTICATED_MSG,
)
from src.utils.jwt_utils import verify_jwt, oauth2_scheme
from src.modules.user.model import User


# oauth2_scheme  是  fastapi 自带的功能，从 Authorization 头中提取 bearer 开头的 token
# 以后前端发送请求；
# GET xxx
# Authorization: Bearer <你的令牌>

# 根据 token 的用户id ，查询用户的详细信息（未来包含角色、权限等）
async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """从 JWT token 中解析当前登录用户，用于保护接口"""
    if not token:
        raise BizException(code=ERR_UNAUTHENTICATED, message=ERR_UNAUTHENTICATED_MSG)

    try:
        payload = verify_jwt(token)
        user_id = int(payload.get("sub"))
    except Exception as e:
        logger.warning(f"token 校验失败: {e}")
        raise BizException(code=ERR_UNAUTHENTICATED, message=ERR_UNAUTHENTICATED_MSG)

    user = await db.get(User, user_id)
    if not user:
        raise BizException(code=ERR_UNAUTHENTICATED, message="用户不存在")
    if not user.is_active:
        raise BizException(code=ERR_UNAUTHENTICATED, message="账号已被禁用")

    return user


def get_user_permission_codes(user: User) -> set[str]:
    """取用户所有角色权限的并集（纯内存，依赖 roles/permissions 的 selectin 预加载）"""
    codes: set[str] = set()
    for role in user.roles:
        for permission in role.permissions:
            codes.add(permission.code)
    return codes


def require_permission(code: str) -> Callable:
    """生成接口级权限校验依赖；超管直接放行，权限取所有角色并集"""

    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.is_superuser or code in get_user_permission_codes(current_user):
            return current_user
        logger.warning(f"用户 {current_user.id} 缺少权限 {code}，拒绝访问")
        raise BizException(code=ERR_FORBIDDEN, message=ERR_FORBIDDEN_MSG)

    checker.permission_code = code  # type: ignore[attr-defined]
    return checker

# api/v1/users?page=1&page_size=10&keyword=张三
# select * from users where name like '%张三%' limit 20,10
class PageParams:
    """通用分页参数，通过 Depends 注入到接口中"""
    def __init__(
        self,
        page: int = Query(1, ge=1, description="页码，从1开始"),
        page_size: int = Query(10, ge=1, le=100, description="每页条数"),
        keyword: str | None = Query(None, description="搜索关键词"),
    ):
        self.page = page
        self.page_size = page_size
        self.keyword = keyword

    # 动态计算 offset 值，用于 SQL 查询中的 LIMIT 子句
    @property
    def offset(self) -> int:
        """计算 SQL OFFSET"""
        return (self.page - 1) * self.page_size