"""
routers/auth.py — /api/v1/auth
  POST /register  → create Tenant + User(owner) + TenantSettings
  POST /login     → return JWT pair
  POST /refresh   → exchange refresh token for new access token
  POST /logout    → blacklist refresh token in Redis
  GET  /me        → current user profile
"""
import re
from datetime import datetime
from uuid import uuid4

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.tenant import Tenant, TenantSettings
from app.models.user import User
from app.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TenantOut,
    TokenResponse,
    UserOut,
)
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_role_permissions,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


def _slugify(name: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", name.lower())
    slug = re.sub(r"[\s_-]+", "-", slug).strip("-")
    return slug[:50]


async def _get_redis():
    return aioredis.from_url(settings.redis_url, decode_responses=True)


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Creates a new tenant (restaurant) + owner user + empty TenantSettings atomically.
    """
    # Check email uniqueness
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Generate unique slug
    base_slug = _slugify(body.restaurant_name)
    slug = base_slug
    counter = 1
    while True:
        clash = await db.execute(select(Tenant).where(Tenant.slug == slug))
        if not clash.scalar_one_or_none():
            break
        slug = f"{base_slug}-{counter}"
        counter += 1

    # Create Tenant
    tenant = Tenant(
        name=body.restaurant_name,
        slug=slug,
        plan="trial",
        status="active",
    )
    db.add(tenant)
    await db.flush()  # Get tenant.id without committing

    # Create owner User
    user = User(
        tenant_id=tenant.id,
        email=body.email,
        password_hash=hash_password(body.password),
        role="owner",
        name=body.name,
    )
    db.add(user)

    # Create empty TenantSettings
    t_settings = TenantSettings(tenant_id=tenant.id)
    db.add(t_settings)

    await db.commit()
    await db.refresh(tenant)
    await db.refresh(user)

    return RegisterResponse(
        tenant=TenantOut.model_validate(tenant),
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    # Check tenant is active
    tenant_result = await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))
    tenant = tenant_result.scalar_one_or_none()
    if not tenant or tenant.status == "suspended":
        raise HTTPException(status_code=403, detail="Restaurant account is suspended")

    # Update last_login
    user.last_login = datetime.utcnow()
    await db.commit()

    access = create_access_token(str(user.id), str(user.tenant_id), user.role)
    refresh = create_refresh_token(str(user.id), str(user.tenant_id))

    # Store refresh token in Redis with TTL
    redis = await _get_redis()
    await redis.setex(
        f"refresh:{user.id}",
        settings.refresh_token_expire_days * 86400,
        refresh,
    )
    await redis.aclose()

    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh_token(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )
    try:
        payload = decode_token(body.refresh_token)
        if payload.get("type") != "refresh":
            raise credentials_exception
        user_id = payload.get("sub")
    except JWTError:
        raise credentials_exception

    # Verify token matches what's in Redis (single active session per user)
    redis = await _get_redis()
    stored = await redis.get(f"refresh:{user_id}")
    await redis.aclose()

    if stored != body.refresh_token:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise credentials_exception

    access = create_access_token(str(user.id), str(user.tenant_id), user.role)
    return AccessTokenResponse(access_token=access)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(current_user: User = Depends(get_current_user)):
    """Invalidate the refresh token by deleting from Redis."""
    redis = await _get_redis()
    await redis.delete(f"refresh:{current_user.id}")
    await redis.aclose()


@router.get("/me", response_model=MeResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Tenant).where(Tenant.id == current_user.tenant_id))
    tenant = result.scalar_one_or_none()

    return MeResponse(
        user=UserOut.model_validate(current_user),
        tenant=TenantOut.model_validate(tenant),
        permissions=get_role_permissions(current_user.role),
    )
