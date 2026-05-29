"""
models/analytics.py — ReviewRequest
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class ReviewRequest(Base):
    __tablename__ = "review_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    reservation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reservations.id"),
        nullable=False,
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id"),
        nullable=True,
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    message_wamid: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # sent | clicked | reviewed
    status: Mapped[str] = mapped_column(String(20), default="sent")

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="review_requests")
    reservation: Mapped["Reservation"] = relationship("Reservation", back_populates="review_request")
    customer: Mapped["Customer | None"] = relationship("Customer", back_populates="review_requests")
