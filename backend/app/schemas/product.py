from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.types import trimmed


class ProductCreate(BaseModel):
    sku: trimmed(1, 64)
    name: trimmed(2, 160)
    unit: trimmed(1, 20)
    minimum_stock: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=3)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    unit: str
    minimum_stock: Decimal
    is_active: bool
    created_at: datetime


class ProductsPageResponse(BaseModel):
    items: list[ProductResponse]
    total: int
    page: int
    page_size: int