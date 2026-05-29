from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional


class CustomerCreate(BaseModel):
    phone: str
    name: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None
    opt_out_whatsapp: Optional[bool] = None


class CustomerOut(BaseModel):
    id: UUID
    tenant_id: UUID
    phone: str
    name: Optional[str]
    email: Optional[str]
    visit_count: int
    last_visit: Optional[datetime]
    last_contact_at: Optional[datetime]
    opt_out_whatsapp: bool
    notes: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerListMeta(BaseModel):
    total: int
    page: int
    limit: int


class CustomerListResponse(BaseModel):
    items: list[CustomerOut]
    meta: CustomerListMeta
