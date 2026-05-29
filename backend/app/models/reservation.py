"""
models/reservation.py — Reservation
"""
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, SmallInteger, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id"),
        nullable=True,
    )
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    party_size: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    reserved_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)

    # Status: pending | confirmed | seated | completed | cancelled
    status: Mapped[str] = mapped_column(String(20), default="confirmed", index=True)

    # Source: thefork | direct | phone | email | whatsapp
    source: Mapped[str | None] = mapped_column(String(30), nullable=True)
    table_ref: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Idempotency: prevents duplicate processing of the same email
    raw_email_id: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)

    reminder_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    review_sent: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="reservations")
    customer: Mapped["Customer | None"] = relationship("Customer", back_populates="reservations")
    whatsapp_messages: Mapped[list["WhatsAppMessage"]] = relationship("WhatsAppMessage", back_populates="reservation")
    review_request: Mapped["ReviewRequest | None"] = relationship("ReviewRequest", back_populates="reservation", uselist=False)
