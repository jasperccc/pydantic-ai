from fastapi import Depends, Request

from app.core.config import settings
from app.core.exceptions import Unauthenticated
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
