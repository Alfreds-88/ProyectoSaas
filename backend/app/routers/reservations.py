"""
routers/reservations.py — /api/v1/reservations

GET    /                     → paginated list with filters
GET    /today                → today's reservations (Redis cached 60s)
GET    /{id}                 → single reservation detail
POST   /                     → create manual reservation
PATCH  /{id}                 → update reservation fields
PATCH  /{id}/status          → change status (completed triggers review)
DELETE /{id}                 → soft cancel
"""
import json
from datetime import datetime, timedelta
from math import ceil
from typing import Optional
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.dependencies import TenantContext
from app.models.customer import Customer
from app.models.reservation import Reservation
from app.schemas.reservation import (
    ReservationCreate,
    ReservationListMeta,
    ReservationListResponse,
    ReservationOut,
    ReservationUpdate,
    StatusUpdate,
)
from app.services import reservation_service

router = APIRouter(prefix="/reservations", tags=["reservations"])
settings = get_settings()


async def _get_redis():
    return aioredis.from_url(settings.redis_url, decode_responses=True)


@router.get("", response_model=ReservationListResponse)
async def list_reservations(
    ctx: TenantContext,
    date: Optional[str] = Query(None, description="Filter by date YYYY-MM-DD"),
    reservation_status: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user, tenant, db = ctx
    filters = [Reservation.tenant_id == tenant.id]

    if date:
        try:
            day = datetime.strptime(date, "%Y-%m-%d")
            filters.append(Reservation.reserved_at >= day)
            filters.append(Reservation.reserved_at < day + timedelta(days=1))
        except ValueError:
            raise HTTPException(400, "Invalid date format. Use YYYY-MM-DD")

    if reservation_status:
        filters.append(Reservation.status == reservation_status)

    # Count
    count_result = await db.execute(
        select(func.count()).select_from(Reservation).where(and_(*filters))
    )
    total = count_result.scalar()

    # Fetch
    result = await db.execute(
        select(Reservation)
        .options(selectinload(Reservation.customer))
        .where(and_(*filters))
        .order_by(Reservation.reserved_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    reservations = result.scalars().all()

    return ReservationListResponse(
        items=[ReservationOut.model_validate(r) for r in reservations],
        meta=ReservationListMeta(
            total=total, page=page, limit=limit, pages=ceil(total / limit) if total else 1
        ),
    )


@router.get("/today", response_model=list[ReservationOut])
async def get_today(ctx: TenantContext):
    user, tenant, db = ctx

    # Try Redis cache first (60s TTL)
    redis = await _get_redis()
    cache_key = f"today:{tenant.id}"
    cached = await redis.get(cache_key)
    await redis.aclose()

    if cached:
        return json.loads(cached)

    reservations = await reservation_service.get_today_reservations(db, tenant.id)
    result = [ReservationOut.model_validate(r).model_dump(mode="json") for r in reservations]

    # Cache for 60 seconds
    redis = await _get_redis()
    await redis.setex(cache_key, 60, json.dumps(result, default=str))
    await redis.aclose()

    return result


@router.get("/{reservation_id}", response_model=ReservationOut)
async def get_reservation(reservation_id: UUID, ctx: TenantContext):
    user, tenant, db = ctx
    result = await db.execute(
        select(Reservation)
        .options(selectinload(Reservation.customer))
        .where(
            and_(
                Reservation.id == reservation_id,
                Reservation.tenant_id == tenant.id,
            )
        )
    )
    reservation = result.scalar_one_or_none()
    if not reservation:
        raise HTTPException(404, "Reservation not found")
    return ReservationOut.model_validate(reservation)


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
async def create_reservation(body: ReservationCreate, ctx: TenantContext):
    user, tenant, db = ctx
    reservation = await reservation_service.create_manual(db, tenant.id, body)

    # Schedule 48h reminder
    eta = reservation.reserved_at - timedelta(hours=48)
    if eta > datetime.utcnow():
        from app.workers.reminder_tasks import send_reservation_reminder
        send_reservation_reminder.apply_async(
            args=[str(reservation.id)], eta=eta
        )

    # Invalidate today's cache
    redis = await _get_redis()
    await redis.delete(f"today:{tenant.id}")
    await redis.aclose()

    return ReservationOut.model_validate(reservation)


@router.patch("/{reservation_id}", response_model=ReservationOut)
async def update_reservation(
    reservation_id: UUID, body: ReservationUpdate, ctx: TenantContext
):
    user, tenant, db = ctx
    try:
        reservation = await reservation_service.update_reservation(
            db, reservation_id, tenant.id, body
        )
    except ValueError as e:
        raise HTTPException(404, str(e))

    # Invalidate cache
    redis = await _get_redis()
    await redis.delete(f"today:{tenant.id}")
    await redis.aclose()

    return ReservationOut.model_validate(reservation)


@router.patch("/{reservation_id}/status", response_model=ReservationOut)
async def update_status(
    reservation_id: UUID, body: StatusUpdate, ctx: TenantContext
):
    user, tenant, db = ctx

    if body.status == "completed":
        try:
            reservation = await reservation_service.complete_reservation(
                db, reservation_id, tenant.id
            )
        except ValueError as e:
            raise HTTPException(404, str(e))
    else:
        update = ReservationUpdate(status=body.status)
        try:
            reservation = await reservation_service.update_reservation(
                db, reservation_id, tenant.id, update
            )
        except ValueError as e:
            raise HTTPException(404, str(e))

    # Invalidate cache
    redis = await _get_redis()
    await redis.delete(f"today:{tenant.id}")
    await redis.aclose()

    return ReservationOut.model_validate(reservation)


@router.delete("/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_reservation(reservation_id: UUID, ctx: TenantContext):
    user, tenant, db = ctx
    update = ReservationUpdate(status="cancelled")
    try:
        reservation = await reservation_service.update_reservation(
            db, reservation_id, tenant.id, update
        )
    except ValueError as e:
        raise HTTPException(404, str(e))

    # Optionally notify customer via WhatsApp
    if reservation.customer_phone:
        from app.workers.message_tasks import send_whatsapp_message
        send_whatsapp_message.delay(
            tenant_id=str(tenant.id),
            to_phone=reservation.customer_phone,
            message_body=f"Hola {reservation.customer_name}, tu reserva del {reservation.reserved_at.strftime('%d/%m/%Y a las %H:%M')} ha sido cancelada. ¡Esperamos verte pronto!",
        )

    redis = await _get_redis()
    await redis.delete(f"today:{tenant.id}")
    await redis.aclose()
