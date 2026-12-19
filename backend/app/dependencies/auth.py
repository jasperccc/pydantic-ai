from fastapi import Depends, Request

from app.core.config import settings
from app.core.exceptions import Forbidden, Unauthenticated
from app.dependencies.services import get_auth_service
from app.models import User
from app.services.auth_service import AuthService


async def current_user(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
) -> User:
    """从 HttpOnly Cookie 里取会话 token，校验通过才返回当前用户。"""
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise Unauthenticated()
    return await auth.authenticate(token)


def is_admin(user: User) -> bool:
    if user.role == "admin":
        return True
    return bool(user.email and user.email.lower() in settings.admin_email_set)


async def require_admin(user: User = Depends(current_user)) -> User:
    if not is_admin(user):
        raise Forbidden("需要管理员权限")
    return user
