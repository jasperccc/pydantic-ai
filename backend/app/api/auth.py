from fastapi import APIRouter, Depends, Request, Response

from app.core.config import settings
from app.dependencies.auth import current_user, is_admin
from app.dependencies.services import get_auth_service
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn, UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_days * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


@router.post("/register", response_model=UserOut, status_code=201)
async def register(
    payload: RegisterIn,
    response: Response,
    service: AuthService = Depends(get_auth_service),
):
    user, token = await service.register(
        payload.email, payload.password, payload.display_name
    )
    _set_session_cookie(response, token)
    return user


@router.post("/login", response_model=UserOut)
async def login(
    payload: LoginIn,
    response: Response,
    service: AuthService = Depends(get_auth_service),
):
    user, token = await service.login(payload.email, payload.password)
    _set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    service: AuthService = Depends(get_auth_service),
):
    await service.logout(request.cookies.get(settings.session_cookie_name))
    response = Response(status_code=204)
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return response


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return UserOut.model_validate(user).model_copy(update={"is_admin": is_admin(user)})
