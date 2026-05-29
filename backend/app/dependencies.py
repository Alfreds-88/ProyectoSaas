"""
dependencies.py — FastAPI dependency injectors

Provides:
  - get_db: async DB session with tenant RLS context set
  - get_current_user: validates JWT and returns User
  - get_current_tenant: returns the Tenant for the authenticated user
  - require_role: role-based access guard
"""
from uuid import UUID
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.user import User
from app.models.tenant import Tenant
from app.security import decode_token

bearer_scheme = HTTPBearer(auto_error=True)


# ─── Database session with RLS context ───────────────────────────────────────

async def get_db():
    """Bare DB session (no tenant context). Use only for auth endpoints."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_db_with_tenant(tenant_id: UUID, session: AsyncSession) -> AsyncSession:
    """
    Set PostgreSQL session variable for RLS.
    All queries on this session will be automatically scoped to this tenant.
    """
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :tid, TRUE)"),
        {"tid": str(tenant_id)},
    )
    return session


# ─── Auth dependencies ────────────────────────────────────────────────────────

async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise credentials_exception
        user_id: str = payload.get("sub")
        if not user_id:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise credentials_exception

    return user


async def get_current_tenant(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> tuple[User, Tenant, AsyncSession]:
    """
    Returns (user, tenant, db_session) with RLS context already set.
    Use this as the primary dependency for all business endpoints.
    """
    result = await db.execute(
        select(Tenant).where(Tenant.id == current_user.tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant or tenant.status == "suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant account is inactive or suspended",
        )

    # Set PostgreSQL session variable → activates RLS policies
    await get_db_with_tenant(tenant.id, db)

    return current_user, tenant, db


def require_role(*roles: str):
    """
    Role guard factory.
    Usage: Depends(require_role("owner", "manager"))
    """
    async def checker(
        ctx: Annotated[tuple, Depends(get_current_tenant)]
    ):
        user, tenant, db = ctx
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of these roles: {roles}",
            )
        return ctx

    return checker


# ─── Shorthand type aliases ───────────────────────────────────────────────────
TenantContext = Annotated[tuple[User, Tenant, AsyncSession], Depends(get_current_tenant)]
OwnerContext = Annotated[tuple, Depends(require_role("owner"))]
ManagerContext = Annotated[tuple, Depends(require_role("owner", "manager"))]
