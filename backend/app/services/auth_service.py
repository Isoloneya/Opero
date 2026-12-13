from functools import lru_cache

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest
from app.schemas.user import UserCreate
from app.services.audit_log_service import AuditLogService


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("dummy-password-for-timing")


class AuthService:
    def __init__(self, user_repository: UserRepository | None = None) -> None:
        self.user_repository = user_repository or UserRepository()

    def create_user(
        self,
        database_session: Session,
        payload: UserCreate,
        acting_user_id: int | None = None,
    ) -> User:
        if self.user_repository.get_by_email(database_session, str(payload.email)):
            raise ValueError("Користувач із таким email уже існує")

        user = User(
            full_name=payload.full_name.strip(),
            email=str(payload.email).lower(),
            password_hash=hash_password(payload.password),
            role=payload.role,
        )

        created_user = self.user_repository.create(database_session, user)

        if acting_user_id is not None:
            AuditLogService().record(
                database_session,
                user_id=acting_user_id,
                action="user_created",
                entity_type="user",
                entity_id=created_user.id,
                details={"email": created_user.email, "role": created_user.role.value},
            )

        database_session.commit()

        return created_user

    def register(
        self,
        database_session: Session,
        payload: RegisterRequest,
    ) -> str:
        if self.user_repository.get_by_email(database_session, str(payload.email)):
            raise ValueError("Користувач із таким email уже існує")

        settings = get_settings()

        role = (
            payload.role
            if settings.allow_demo_role_registration
            else UserRole.EMPLOYEE
        )

        user = User(
            full_name=payload.full_name.strip(),
            email=str(payload.email).lower(),
            password_hash=hash_password(payload.password),
            role=role,
        )

        created_user = self.user_repository.create(database_session, user)

        database_session.commit()

        return create_access_token(created_user.id)

    def login(self, database_session: Session, email: str, password: str) -> str:
        user = self.user_repository.get_by_email(database_session, email)

        if user is None:
            # Рахуємо хеш і для неіснуючого користувача, щоб час відповіді не видавав, чи є такий email.
            verify_password(password, _dummy_hash())
            raise PermissionError("Невірний email або пароль")

        if not user.is_active or not verify_password(password, user.password_hash):
            raise PermissionError("Невірний email або пароль")

        return create_access_token(user.id)