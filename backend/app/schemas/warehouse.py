from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.types import trimmed


class WarehouseCreate(BaseModel):
    name: trimmed(2, 120)
    location: trimmed(0, 255) | None = None


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str | None
    is_active: bool
    created_at: datetime


class WarehousesPageResponse(BaseModel):
    items: list[WarehouseResponse]
    total: int
    page: int
    page_size: int