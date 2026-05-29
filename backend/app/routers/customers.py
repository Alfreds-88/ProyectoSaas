"""
routers/customers.py — /api/v1/customers

GET    /                       → paginated list with search
GET    /{id}                   → customer profile + recent reservations + messages
POST   /                       → create customer manually
PATCH  /{id}                   → update customer data
GET    /{id}/reservations      → paginated reservation history
POST   /{id}/opt-out           → set opt_out_whatsapp = True
"""
from math import ceil
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload

from app.dependencies import TenantContext
from app.models.customer import Customer
from app.models.message import WhatsAppMessage
from app.models.reservation import Reservation
from app.schemas.customer import (
    CustomerCreate,
    CustomerListMeta,
    CustomerListResponse,
    CustomerOut,
    CustomerUpdate,
)
from app.schemas.reservation import ReservationOut

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=CustomerListResponse)
async def list_customers(
    ctx: TenantContext,
    search: Optional[str] = Query(None, description="Search by name, phone, or email"),
    sort_by: str = Query("last_visit", enum=["last_visit", "visit_count", "name", "created_at"]),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
):
    user, tenant, db = ctx
    filters = [Customer.tenant_id == tenant.id]

    if search:
        term = f"%{search}%"
        filters.append(
            or_(
                Customer.name.ilike(term),
                Customer.phone.ilike(term),
                Customer.email.ilike(term),
            )
        )

    count = await db.execute(
        select(func.count()).select_from(Customer).where(and_(*filters))
    )
    total = count.scalar()

    sort_col = {
        "last_visit": Customer.last_visit.desc().nullslast(),
        "visit_count": Customer.visit_count.desc(),
        "name": Customer.name.asc().nullslast(),
        "created_at": Customer.created_at.desc(),
    }.get(sort_by, Customer.created_at.desc())

    result = await db.execute(
        select(Customer)
        .where(and_(*filters))
        .order_by(sort_col)
        .offset((page - 1) * limit)
        .limit(limit)
    )
    customers = result.scalars().all()

    return CustomerListResponse(
        items=[CustomerOut.model_validate(c) for c in customers],
        meta=CustomerListMeta(total=total, page=page, limit=limit),
    )


@router.get("/{customer_id}", response_model=CustomerOut)
async def get_customer(customer_id: UUID, ctx: TenantContext):
    user, tenant, db = ctx
    result = await db.execute(
        select(Customer).where(
            and_(
                Customer.id == customer_id,
                Customer.tenant_id == tenant.id,
            )
        )
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(404, "Customer not found")
    return CustomerOut.model_validate(customer)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(body: CustomerCreate, ctx: TenantContext):
    user, tenant, db = ctx

    # Check for existing phone in this tenant
    existing = await db.execute(
        select(Customer).where(
            and_(
                Customer.tenant_id == tenant.id,
                Customer.phone == body.phone,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "A customer with this phone number already exists")

    customer = Customer(
        tenant_id=tenant.id,
        phone=body.phone,
        name=body.name,
        email=body.email,
        notes=body.notes,
    )
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: UUID, body: CustomerUpdate, ctx: TenantContext
):
    user, tenant, db = ctx
    result = await db.execute(
        select(Customer).where(
            and_(
                Customer.id == customer_id,
                Customer.tenant_id == tenant.id,
            )
        )
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(404, "Customer not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)

    await db.commit()
    await db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.get("/{customer_id}/reservations", response_model=list[ReservationOut])
async def get_customer_reservations(
    customer_id: UUID,
    ctx: TenantContext,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    user, tenant, db = ctx
    result = await db.execute(
        select(Reservation)
        .options(selectinload(Reservation.customer))
        .where(
            and_(
                Reservation.tenant_id == tenant.id,
                Reservation.customer_id == customer_id,
            )
        )
        .order_by(Reservation.reserved_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    reservations = result.scalars().all()
    return [ReservationOut.model_validate(r) for r in reservations]


@router.post("/{customer_id}/opt-out", status_code=status.HTTP_204_NO_CONTENT)
async def opt_out_whatsapp(customer_id: UUID, ctx: TenantContext):
    """Mark customer as opted out of WhatsApp communications."""
    user, tenant, db = ctx
    result = await db.execute(
        select(Customer).where(
            and_(
                Customer.id == customer_id,
                Customer.tenant_id == tenant.id,
            )
        )
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(404, "Customer not found")

    customer.opt_out_whatsapp = True
    await db.commit()
