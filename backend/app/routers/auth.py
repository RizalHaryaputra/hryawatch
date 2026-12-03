from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.auth import (
    SESSION_COOKIE_NAME,
    create_session_token,
    require_auth,
    verify_credentials,
)
from app.config import Settings
from app.models import AuthUserResponse, LoginRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=AuthUserResponse)
async def login(payload: LoginRequest, request: Request, response: Response) -> AuthUserResponse:
    settings: Settings = request.app.state.settings
    if not verify_credentials(payload.username, payload.password, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_session_token(payload.username, settings)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    return AuthUserResponse(authenticated=True, username=payload.username)


@router.post("/logout")
async def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me", response_model=AuthUserResponse)
async def me(username: str = Depends(require_auth)) -> AuthUserResponse:
    return AuthUserResponse(authenticated=True, username=username)
