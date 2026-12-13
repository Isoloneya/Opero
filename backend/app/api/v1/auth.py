from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import DatabaseSession, get_current_user
from app.core.rate_limit import client_ip, enforce
from app.models.user import User
from app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    database_session: DatabaseSession,
    request: Request,
) -> TokenResponse:
    enforce("register", client_ip(request), limit=10, window_seconds=60 * 60)
    try:
        token = AuthService().register(database_session, payload)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, database_session: DatabaseSession, request: Request) -> TokenResponse:
    enforce("login-ip", client_ip(request), limit=30, window_seconds=15 * 60)
    enforce("login-email", str(payload.email).lower(), limit=10, window_seconds=15 * 60)
    try:
        token = AuthService().login(
            database_session,
            str(payload.email),
            payload.password,
        )
    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error

    return TokenResponse(access_token=token)


@router.get("/me", response_model=CurrentUserResponse)
def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user