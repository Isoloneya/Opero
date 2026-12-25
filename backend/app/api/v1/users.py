from typing import Annotated
from fastapi import Response
from fastapi import APIRouter, Depends, HTTPException, Query, status

from sqlalchemy.exc import IntegrityError

from app.api.deps import DatabaseSession, get_current_user, require_roles
from app.services.audit_log_service import AuditLogService
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from sqlalchemy import select

from app.schemas.user import (
    UserCreate,
    UserDirectoryItem,
    UserResponse,
    UserUpdate,
    UsersPageResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/users", tags=["users"])

CurrentAdmin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/directory", response_model=list[UserDirectoryItem])
def get_user_directory(
    database_session: DatabaseSession,
    current_user: CurrentUser,
) -> list[User]:
    return list(database_session.scalars(select(User).order_by(User.full_name, User.id)))


@router.get("", response_model=UsersPageResponse)
def get_users(
    database_session: DatabaseSession,
    current_admin: CurrentAdmin,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> UsersPageResponse:
    users, total = UserRepository().get_page(
        database_session=database_session,
        page=page,
        page_size=page_size,
    )

    return UsersPageResponse(
        items=users,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    database_session: DatabaseSession,
    current_admin: CurrentAdmin,
) -> User:
    try:
        return AuthService().create_user(database_session, payload, acting_user_id=current_admin.id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    database_session: DatabaseSession,
    current_admin: CurrentAdmin,
) -> User:
    user_repository = UserRepository()
    user = user_repository.get_by_id(database_session, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Користувача не знайдено",
        )

    if user.id == current_admin.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неможливо деактивувати власний обліковий запис",
        )

    if user.id == current_admin.id and payload.role is not None and payload.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неможливо змінити власну роль",
        )

    changes: dict[str, str | int | float] = {}

    if payload.full_name is not None and payload.full_name != user.full_name:
        user.full_name = payload.full_name
        changes["full_name"] = payload.full_name

    if payload.role is not None and payload.role != user.role:
        changes["role"] = f"{user.role.value} -> {payload.role.value}"
        user.role = payload.role

    if payload.is_active is not None and payload.is_active != user.is_active:
        changes["is_active"] = str(payload.is_active).lower()
        user.is_active = payload.is_active

    if changes:
        # Зміни ролей і доступів — найважливіші події для журналу дій.
        AuditLogService().record(
            database_session,
            user_id=current_admin.id,
            action="user_updated",
            entity_type="user",
            entity_id=user.id,
            details=changes,
        )

    database_session.commit()
    database_session.refresh(user)

    return user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    database_session: DatabaseSession,
    current_admin: CurrentAdmin,
) -> Response:
    user_repository = UserRepository()
    user = user_repository.get_by_id(database_session, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Користувача не знайдено",
        )

    if user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неможливо видалити власний обліковий запис",
        )

    if user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Спершу деактивуй користувача",
        )

    deleted_email = user.email

    try:
        user_repository.delete(database_session, user)
        AuditLogService().record(
            database_session,
            user_id=current_admin.id,
            action="user_deleted",
            entity_type="user",
            entity_id=user_id,
            details={"email": deleted_email},
        )
        database_session.commit()
    except IntegrityError as error:
        database_session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="У користувача є пов'язані записи (заявки, задачі, журнал). Залиште його деактивованим.",
        ) from error

    return Response(status_code=status.HTTP_204_NO_CONTENT)