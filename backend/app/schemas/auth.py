from pydantic import BaseModel, EmailStr, field_validator
from uuid import UUID
from datetime import datetime
from typing import Optional


# ─── Auth Schemas ─────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    restaurant_name: str

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ─── Tenant Schemas ───────────────────────────────────────────────────────────

class TenantOut(BaseModel):
    id: UUID
    name: str
    slug: str
    plan: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: UUID
    tenant_id: UUID
    email: str
    role: str
    name: Optional[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class MeResponse(BaseModel):
    user: UserOut
    tenant: TenantOut
    permissions: list[str]


class RegisterResponse(BaseModel):
    tenant: TenantOut
    user: UserOut


# ─── Settings Schemas ─────────────────────────────────────────────────────────

class WhatsAppSettingsUpdate(BaseModel):
    phone_number_id: str
    access_token: str  # Will be encrypted before storage


class EmailSettingsUpdate(BaseModel):
    email: EmailStr
    password: str  # Will be encrypted before storage
    imap_server: str = "imap.gmail.com"
    imap_port: int = 993


class TemplateSettingsUpdate(BaseModel):
    review_message: Optional[str] = None
    reminder_message: Optional[str] = None
    keywords: Optional[dict] = None
    booking_link: Optional[str] = None
    google_maps_url: Optional[str] = None


class WhatsAppTestRequest(BaseModel):
    phone: str


class TenantSettingsOut(BaseModel):
    tenant_id: UUID
    whatsapp_phone_id: Optional[str]
    email_address: Optional[str]
    imap_server: Optional[str]
    google_maps_url: Optional[str]
    review_message_template: Optional[str]
    reminder_message_template: Optional[str]
    auto_reply_enabled: bool
    keywords: dict
    booking_link: Optional[str]
    timezone: str
    updated_at: datetime
    # NOTE: whatsapp_token and email_password_enc are NEVER returned

    model_config = {"from_attributes": True}
