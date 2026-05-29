from pydantic import BaseModel
from uuid import UUID
from datetime import datetime, date
from typing import Optional


# ─── Analytics ────────────────────────────────────────────────────────────────

class OverviewStats(BaseModel):
    period_start: date
    period_end: date
    total_reservations: int
    completed_reservations: int
    cancelled_reservations: int
    review_requests_sent: int
    new_customers: int
    returning_customers: int
    total_messages_sent: int
    total_messages_received: int


class ReservationStat(BaseModel):
    period: str  # "2024-03-15" | "2024-W11" | "2024-03"
    total: int
    confirmed: int
    completed: int
    cancelled: int


class ReviewStat(BaseModel):
    total_sent: int
    estimated_completed: int  # 15-20% industry avg
    by_date: list[dict]


class MessageStat(BaseModel):
    total_inbound: int
    total_outbound: int
    by_date: list[dict]


class CustomerStat(BaseModel):
    total: int
    new_this_period: int
    returning: int
    top_customers: list[dict]


# ─── WhatsApp ─────────────────────────────────────────────────────────────────

class SendMessageRequest(BaseModel):
    to_phone: str
    message_type: str = "text"  # text | template
    body: Optional[str] = None
    template_name: Optional[str] = None
    template_params: Optional[list[str]] = None


class WhatsAppMessageOut(BaseModel):
    id: UUID
    tenant_id: UUID
    customer_id: Optional[UUID]
    wamid: Optional[str]
    direction: str
    from_phone: str
    to_phone: str
    message_type: str
    body: Optional[str]
    status: str
    sent_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    customer_id: Optional[UUID]
    customer_name: Optional[str]
    customer_phone: str
    last_message: Optional[str]
    last_message_at: Optional[datetime]
    unread_count: int
    messages: list[WhatsAppMessageOut] = []
