from pydantic import BaseModel, field_validator
from uuid import UUID
from datetime import datetime
from typing import Optional


class ReservationCreate(BaseModel):
    customer_name: str
    customer_phone: Optional[str] = None
    party_size: int
    reserved_at: datetime
    notes: Optional[str] = None
    table_ref: Optional[str] = None
    source: str = "direct"

    @field_validator("party_size")
    @classmethod
    def party_size_positive(cls, v: int) -> int:
        if v < 1 or v > 50:
            raise ValueError("party_size must be between 1 and 50")
        return v


class ReservationUpdate(BaseModel):
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    party_size: Optional[int] = None
    reserved_at: Optional[datetime] = None
    notes: Optional[str] = None
    table_ref: Optional[str] = None
    status: Optional[str] = None


class StatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        allowed = {"pending", "confirmed", "seated", "completed", "cancelled"}
        if v not in allowed:
            raise ValueError(f"status must be one of: {allowed}")
        return v


class CustomerSummary(BaseModel):
    id: UUID
    name: Optional[str]
    phone: str
    visit_count: int

    model_config = {"from_attributes": True}


class ReservationOut(BaseModel):
    id: UUID
    tenant_id: UUID
    customer_id: Optional[UUID]
    customer_name: str
    customer_phone: Optional[str]
    party_size: int
    reserved_at: datetime
    status: str
    source: Optional[str]
    table_ref: Optional[str]
    notes: Optional[str]
    reminder_sent: bool
    review_sent: bool
    created_at: datetime
    updated_at: datetime
    customer: Optional[CustomerSummary] = None

    model_config = {"from_attributes": True}


class ReservationListMeta(BaseModel):
    total: int
    page: int
    limit: int
    pages: int


class ReservationListResponse(BaseModel):
    items: list[ReservationOut]
    meta: ReservationListMeta
