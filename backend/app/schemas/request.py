from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.types import Quantity, trimmed

from app.models.request import RequestStatus, RequestType


class RequestItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: Quantity


class RequestCreate(BaseModel):
    type: RequestType
    warehouse_id: int = Field(gt=0)
    reason: trimmed(1, 2000)
    items: list[RequestItemCreate] = Field(min_length=1)


class RequestDecision(BaseModel):
    status: RequestStatus
    decision_comment: trimmed(0, 2000) | None = None


class RequestItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: Decimal


class RequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_number: str
    type: RequestType
    status: RequestStatus
    warehouse_id: int
    requested_by: int
    decided_by: int | None
    reason: str
    decision_comment: str | None
    decided_at: datetime | None
    created_at: datetime
    items: list[RequestItemResponse]


class RequestsPageResponse(BaseModel):
    items: list[RequestResponse]
    total: int
    page: int
    page_size: int