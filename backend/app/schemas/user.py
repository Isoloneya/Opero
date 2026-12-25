from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.types import trimmed

from app.models.user import UserRole


class UserCreate(BaseModel):
    full_name: trimmed(2, 120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole


class UserUpdate(BaseModel):
    full_name: trimmed(2, 120) | None = None
    role: UserRole | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: UserRole
    is_active: bool

class UserDirectoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    role: UserRole
    is_active: bool


class UsersPageResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int