"""
services/reservation_service.py

Core business logic for reservations:
  - create_manual: staff creates from dashboard
  - create_from_email: idempotent creation from parsed email data
  - complete_reservation: marks as completed + triggers review
  - cancel_reservation: soft cancel + optional WhatsApp notification
"""
import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.customer import Customer
from app.models.reservation import Reservation
from app.models.tenant import TenantSettings
from app.schemas.reservation import ReservationCreate, ReservationUpdate
from app.services.email_parser import ReservationData

logger = logging.getLogger(__name__)


async def get_or_create_customer(
    db: AsyncSession,
    tenant_id: UUID,
    phone: Optional[str],
    name: Optional[str] = None,
) -> Optional[Customer]:
    """
    Look up customer by (tenant_id, phone).
    Creates a new record if not found.
    Returns None if phone is empty.
    """
    if not phone:
        return None

    # Normalize phone: strip spaces/dashes, ensure + prefix
    phone = phone.strip().replace(" ", "").replace("-", "")
    if not phone.startswith("+"):
        phone = f"+{phone}"

    result = await db.execute(
        select(Customer).where(
            and_(Customer.tenant_id == tenant_id, Customer.phone == phone)
        )
    )
    customer = result.scalar_one_or_none()

    if not customer:
        customer = Customer(tenant_id=tenant_id, phone=phone, name=name)
        db.add(customer)
        await db.flush()

    elif name and not customer.name:
        customer.name = name

    return customer


async def create_manual(
    db: AsyncSession,
    tenant_id: UUID,
    data: ReservationCreate,
) -> Reservation:
    customer = await get_or_create_customer(
        db, tenant_id, data.customer_phone, data.customer_name
    )

    reservation = Reservation(
        tenant_id=tenant_id,
        customer_id=customer.id if customer else None,
        customer_name=data.customer_name,
        customer_phone=data.customer_phone,
        party_size=data.party_size,
        reserved_at=data.reserved_at,
        notes=data.notes,
        table_ref=data.table_ref,
        source=data.source,
        status="confirmed",
    )
    db.add(reservation)
    await db.flush()

    # Update customer visit stats
    if customer:
        customer.visit_count = (customer.visit_count or 0) + 1
        customer.last_visit = data.reserved_at

    await db.commit()
    await db.refresh(reservation)
    return reservation


async def create_from_email(
    db: AsyncSession,
    tenant_id: UUID,
    parsed: ReservationData,
) -> Optional[Reservation]:
    """
    Idempotent creation: if a reservation with the same raw_email_id
    already exists, return it without creating a duplicate.
    """
    # Idempotency check
    if parsed.raw_email_id:
        existing = await db.execute(
            select(Reservation).where(
                Reservation.raw_email_id == parsed.raw_email_id
            )
        )
        if existing.scalar_one_or_none():
            logger.info("Duplicate email_id=%s, skipping", parsed.raw_email_id)
            return None

    customer = await get_or_create_customer(
        db, tenant_id, parsed.customer_phone, parsed.customer_name
    )

    reservation = Reservation(
        tenant_id=tenant_id,
        customer_id=customer.id if customer else None,
        customer_name=parsed.customer_name or "Guest",
        customer_phone=parsed.customer_phone,
        party_size=parsed.party_size,
        reserved_at=parsed.reserved_at,
        source=parsed.source,
        raw_email_id=parsed.raw_email_id,
        status="confirmed",
        notes=parsed.notes,
    )
    db.add(reservation)
    await db.flush()

    if customer:
        customer.visit_count = (customer.visit_count or 0) + 1
        customer.last_visit = parsed.reserved_at

    await db.commit()
    await db.refresh(reservation)
    logger.info("Created reservation %s from email (party=%s, at=%s)", reservation.id, reservation.party_size, reservation.reserved_at)
    return reservation


async def complete_reservation(
    db: AsyncSession,
    reservation_id: UUID,
    tenant_id: UUID,
) -> Reservation:
    """
    Mark reservation as completed.
    Triggers Celery task for review request if eligible.
    Returns updated reservation.
    """
    result = await db.execute(
        select(Reservation)
        .options(selectinload(Reservation.customer))
        .where(
            and_(
                Reservation.id == reservation_id,
                Reservation.tenant_id == tenant_id,
            )
        )
    )
    reservation = result.scalar_one_or_none()
    if not reservation:
        raise ValueError(f"Reservation {reservation_id} not found")

    reservation.status = "completed"
    reservation.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(reservation)

    # Trigger review task (import here to avoid circular imports)
    if not reservation.review_sent:
        customer = reservation.customer
        can_send = not customer or not customer.opt_out_whatsapp
        if can_send and reservation.customer_phone:
            from app.workers.message_tasks import send_review_request
            send_review_request.delay(str(reservation_id))

    return reservation


async def update_reservation(
    db: AsyncSession,
    reservation_id: UUID,
    tenant_id: UUID,
    data: ReservationUpdate,
) -> Reservation:
    result = await db.execute(
        select(Reservation).where(
            and_(
                Reservation.id == reservation_id,
                Reservation.tenant_id == tenant_id,
            )
        )
    )
    reservation = result.scalar_one_or_none()
    if not reservation:
        raise ValueError("Reservation not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(reservation, field, value)
    reservation.updated_at = datetime.utcnow()

    await db.commit()
    await db.refresh(reservation)
    return reservation


async def get_today_reservations(
    db: AsyncSession, tenant_id: UUID
) -> list[Reservation]:
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start.replace(hour=23, minute=59, second=59)

    result = await db.execute(
        select(Reservation)
        .options(selectinload(Reservation.customer))
        .where(
            and_(
                Reservation.tenant_id == tenant_id,
                Reservation.reserved_at >= today_start,
                Reservation.reserved_at <= today_end,
                Reservation.status != "cancelled",
            )
        )
        .order_by(Reservation.reserved_at)
    )
    return list(result.scalars().all())
