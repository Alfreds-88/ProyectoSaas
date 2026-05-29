"""
models/tenant.py — Tenant, TenantSettings
"""
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    plan: Mapped[str] = mapped_column(String(20), default="basic")
    status: Mapped[str] = mapped_column(String(20), default="active")
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)

    # Relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    customers: Mapped[list["Customer"]] = relationship("Customer", back_populates="tenant", cascade="all, delete-orphan")
    reservations: Mapped[list["Reservation"]] = relationship("Reservation", back_populates="tenant", cascade="all, delete-orphan")
    settings: Mapped["TenantSettings | None"] = relationship("TenantSettings", back_populates="tenant", uselist=False, cascade="all, delete-orphan")
    whatsapp_messages: Mapped[list["WhatsAppMessage"]] = relationship("WhatsAppMessage", back_populates="tenant", cascade="all, delete-orphan")
    review_requests: Mapped[list["ReviewRequest"]] = relationship("ReviewRequest", back_populates="tenant", cascade="all, delete-orphan")


class TenantSettings(Base):
    __tablename__ = "tenant_settings"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
    UUID(as_uuid=True),
    ForeignKey("tenants.id", ondelete="CASCADE"),
    primary_key=True,
)
    # WhatsApp Cloud API
    whatsapp_phone_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    whatsapp_token: Mapped[str | None] = mapped_column(Text, nullable=True)  # AES-256 encrypted

    # Email / IMAP
    email_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_password_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # AES-256 encrypted
    imap_server: Mapped[str | None] = mapped_column(String(255), nullable=True)
    imap_port: Mapped[int] = mapped_column(default=993)

    # Google Maps
    google_maps_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Message templates
    review_message_template: Mapped[str | None] = mapped_column(
        Text,
        default="¡Gracias por visitarnos, {customer_name}! 🍽️ Tu opinión nos ayuda a mejorar. Déjanos tu reseña aquí: {review_link}",
    )
    reminder_message_template: Mapped[str | None] = mapped_column(
        Text,
        default="¡Hola {customer_name}! Te recordamos tu reserva para {party_size} personas el {date} a las {time}. ¡Te esperamos! 🍽️",
    )

    # WhatsApp behavior
    auto_reply_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    keywords: Mapped[dict] = mapped_column(
        JSON,
        default=lambda: {
            "reserva": "¡Hola! Puedes hacer tu reserva aquí: {booking_link}",
            "menu": "Consulta nuestro menú en: {menu_link}",
            "horario": "Nuestro horario es de lunes a domingo de 13:00 a 23:00.",
        },
    )
    booking_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    menu_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    timezone: Mapped[str] = mapped_column(String(50), default="Europe/Madrid")

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="settings")
