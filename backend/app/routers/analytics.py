"""
routers/analytics.py — /api/v1/analytics

GET /overview         → KPIs for a date range (Redis cached 5min)
GET /reservations     → reservation counts grouped by period
GET /reviews          → review requests stats
GET /messages         → WhatsApp volume stats
GET /customers        → retention and frequency analysis
"""
import json
from datetime import date, datetime, timedelta
from typing import Optional

import redis.asyncio as aioredis
from fastapi import APIRouter, Query
from sqlalchemy import select, func, and_, case

from app.config import get_settings
from app.dependencies import TenantContext
from app.models.customer import Customer
from app.models.message import WhatsAppMessage
from app.models.analytics import ReviewRequest
from app.models.reservation import Reservation
from app.schemas.analytics import OverviewStats

router = APIRouter(prefix="/analytics", tags=["analytics"])
settings = get_settings()


async def _get_redis():
    return aioredis.from_url(settings.redis_url, decode_responses=True)


def _default_dates() -> tuple[date, date]:
    end = date.today()
    start = end - timedelta(days=30)
    return start, end


@router.get("/overview", response_model=OverviewStats)
async def get_overview(
    ctx: TenantContext,
    from_date: Optional[date] = Query(None),
    to_date: Optional[date] = Query(None),
):
    user, tenant, db = ctx

    if not from_date or not to_date:
        from_date, to_date = _default_dates()

    cache_key = f"analytics:overview:{tenant.id}:{from_date}:{to_date}"
    redis = await _get_redis()
    cached = await redis.get(cache_key)
    await redis.aclose()

    if cached:
        return json.loads(cached)

    start_dt = datetime.combine(from_date, datetime.min.time())
    end_dt = datetime.combine(to_date, datetime.max.time())

    # Reservation stats
    res_stats = await db.execute(
        select(
            func.count().label("total"),
            func.sum(case((Reservation.status == "completed", 1), else_=0)).label("completed"),
            func.sum(case((Reservation.status == "cancelled", 1), else_=0)).label("cancelled"),
        )
        .where(
            and_(
                Reservation.tenant_id == tenant.id,
                Reservation.created_at >= start_dt,
                Reservation.created_at <= end_dt,
            )
        )
    )
    r = res_stats.one()

    # Review requests
    review_count = await db.execute(
        select(func.count()).select_from(ReviewRequest).where(
            and_(
                ReviewRequest.tenant_id == tenant.id,
                ReviewRequest.sent_at >= start_dt,
                ReviewRequest.sent_at <= end_dt,
            )
        )
    )

    # New vs returning customers
    new_customers = await db.execute(
        select(func.count()).select_from(Customer).where(
            and_(
                Customer.tenant_id == tenant.id,
                Customer.created_at >= start_dt,
                Customer.created_at <= end_dt,
            )
        )
    )
    returning = await db.execute(
        select(func.count()).select_from(Customer).where(
            and_(
                Customer.tenant_id == tenant.id,
                Customer.visit_count > 1,
                Customer.last_visit >= start_dt,
                Customer.last_visit <= end_dt,
            )
        )
    )

    # Message stats
    outbound = await db.execute(
        select(func.count()).select_from(WhatsAppMessage).where(
            and_(
                WhatsAppMessage.tenant_id == tenant.id,
                WhatsAppMessage.direction == "outbound",
                WhatsAppMessage.sent_at >= start_dt,
                WhatsAppMessage.sent_at <= end_dt,
            )
        )
    )
    inbound = await db.execute(
        select(func.count()).select_from(WhatsAppMessage).where(
            and_(
                WhatsAppMessage.tenant_id == tenant.id,
                WhatsAppMessage.direction == "inbound",
                WhatsAppMessage.sent_at >= start_dt,
                WhatsAppMessage.sent_at <= end_dt,
            )
        )
    )

    result = OverviewStats(
        period_start=from_date,
        period_end=to_date,
        total_reservations=r.total or 0,
        completed_reservations=r.completed or 0,
        cancelled_reservations=r.cancelled or 0,
        review_requests_sent=review_count.scalar() or 0,
        new_customers=new_customers.scalar() or 0,
        returning_customers=returning.scalar() or 0,
        total_messages_sent=outbound.scalar() or 0,
        total_messages_received=inbound.scalar() or 0,
    )

    # Cache 5 minutes
    redis = await _get_redis()
    await redis.setex(cache_key, 300, result.model_dump_json())
    await redis.aclose()

    return result


@router.get("/reservations")
async def get_reservation_stats(
    ctx: TenantContext,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    group_by: str = Query("day", enum=["day", "week", "month"]),
):
    user, tenant, db = ctx
    if not from_date or not to_date:
        from_date, to_date = _default_dates()

    start_dt = datetime.combine(from_date, datetime.min.time())
    end_dt = datetime.combine(to_date, datetime.max.time())

    trunc_fn = {"day": "day", "week": "week", "month": "month"}[group_by]
    from sqlalchemy import text

    result = await db.execute(
        text(f"""
        SELECT
            date_trunc('{trunc_fn}', reserved_at) AS period,
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END) AS confirmed,
            SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed,
            SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled
        FROM reservations
        WHERE tenant_id = :tenant_id
          AND reserved_at BETWEEN :start AND :end
        GROUP BY period
        ORDER BY period ASC
        """),
        {"tenant_id": str(tenant.id), "start": start_dt, "end": end_dt},
    )

    return [
        {
            "period": str(row.period.date()) if row.period else None,
            "total": row.total,
            "confirmed": row.confirmed,
            "completed": row.completed,
            "cancelled": row.cancelled,
        }
        for row in result.all()
    ]


@router.get("/reviews")
async def get_review_stats(
    ctx: TenantContext,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
):
    user, tenant, db = ctx
    if not from_date or not to_date:
        from_date, to_date = _default_dates()

    start_dt = datetime.combine(from_date, datetime.min.time())
    end_dt = datetime.combine(to_date, datetime.max.time())

    total = await db.execute(
        select(func.count()).select_from(ReviewRequest).where(
            and_(
                ReviewRequest.tenant_id == tenant.id,
                ReviewRequest.sent_at >= start_dt,
                ReviewRequest.sent_at <= end_dt,
            )
        )
    )
    total_sent = total.scalar() or 0

    # By date
    from sqlalchemy import text
    by_date = await db.execute(
        text("""
        SELECT DATE(sent_at) AS day, COUNT(*) AS sent
        FROM review_requests
        WHERE tenant_id = :tid AND sent_at BETWEEN :start AND :end
        GROUP BY day ORDER BY day
        """),
        {"tid": str(tenant.id), "start": start_dt, "end": end_dt},
    )

    return {
        "total_sent": total_sent,
        "estimated_completed": round(total_sent * 0.18),  # ~18% conversion rate
        "by_date": [{"date": str(r.day), "sent": r.sent} for r in by_date.all()],
    }


@router.get("/messages")
async def get_message_stats(
    ctx: TenantContext,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
):
    user, tenant, db = ctx
    if not from_date or not to_date:
        from_date, to_date = _default_dates()

    start_dt = datetime.combine(from_date, datetime.min.time())
    end_dt = datetime.combine(to_date, datetime.max.time())

    from sqlalchemy import text
    result = await db.execute(
        text("""
        SELECT
            DATE(sent_at) AS day,
            SUM(CASE WHEN direction = 'inbound' THEN 1 ELSE 0 END) AS inbound,
            SUM(CASE WHEN direction = 'outbound' THEN 1 ELSE 0 END) AS outbound
        FROM whatsapp_messages
        WHERE tenant_id = :tid AND sent_at BETWEEN :start AND :end
        GROUP BY day ORDER BY day
        """),
        {"tid": str(tenant.id), "start": start_dt, "end": end_dt},
    )
    rows = result.all()

    total_in = sum(r.inbound for r in rows)
    total_out = sum(r.outbound for r in rows)

    return {
        "total_inbound": total_in,
        "total_outbound": total_out,
        "by_date": [{"date": str(r.day), "inbound": r.inbound, "outbound": r.outbound} for r in rows],
    }


@router.get("/customers")
async def get_customer_stats(
    ctx: TenantContext,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
):
    user, tenant, db = ctx
    if not from_date or not to_date:
        from_date, to_date = _default_dates()

    start_dt = datetime.combine(from_date, datetime.min.time())
    end_dt = datetime.combine(to_date, datetime.max.time())

    total = await db.execute(
        select(func.count()).select_from(Customer).where(Customer.tenant_id == tenant.id)
    )
    new = await db.execute(
        select(func.count()).select_from(Customer).where(
            and_(Customer.tenant_id == tenant.id, Customer.created_at >= start_dt)
        )
    )
    returning = await db.execute(
        select(func.count()).select_from(Customer).where(
            and_(Customer.tenant_id == tenant.id, Customer.visit_count > 1)
        )
    )

    # Top 10 customers by visit count
    top = await db.execute(
        select(Customer)
        .where(Customer.tenant_id == tenant.id)
        .order_by(Customer.visit_count.desc())
        .limit(10)
    )
    top_customers = [
        {"id": str(c.id), "name": c.name, "phone": c.phone, "visits": c.visit_count}
        for c in top.scalars().all()
    ]

    return {
        "total": total.scalar(),
        "new_this_period": new.scalar(),
        "returning": returning.scalar(),
        "top_customers": top_customers,
    }
