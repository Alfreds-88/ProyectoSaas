"""
routers/settings.py — /api/v1/settings

GET  /                   → get tenant settings (tokens never returned)
PUT  /whatsapp           → configure WhatsApp (phone_id + token encrypted)
PUT  /email              → configure IMAP email (password encrypted)
PUT  /templates          → update message templates + keywords
POST /whatsapp/test      → send a test WhatsApp message
"""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.dependencies import TenantContext
from app.models.tenant import TenantSettings
from app.schemas.auth import (
    TenantSettingsOut,
    WhatsAppSettingsUpdate,
    EmailSettingsUpdate,
    TemplateSettingsUpdate,
    WhatsAppTestRequest,
)
from app.security import encrypt_secret

router = APIRouter(prefix="/settings", tags=["settings"])


async def _get_or_create_settings(tenant_id, db) -> TenantSettings:
    result = await db.execute(
        select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
    )
    t_settings = result.scalar_one_or_none()
    if not t_settings:
        t_settings = TenantSettings(tenant_id=tenant_id)
        db.add(t_settings)
        await db.flush()
    return t_settings


@router.get("", response_model=TenantSettingsOut)
async def get_settings(ctx: TenantContext):
    user, tenant, db = ctx
    t_settings = await _get_or_create_settings(tenant.id, db)
    await db.commit()
    return TenantSettingsOut.model_validate(t_settings)


@router.put("/whatsapp", response_model=TenantSettingsOut)
async def update_whatsapp_settings(body: WhatsAppSettingsUpdate, ctx: TenantContext):
    """
    Stores the WhatsApp access_token encrypted with AES-256 (Fernet).
    The raw token is NEVER stored in the database.
    """
    user, tenant, db = ctx
    t_settings = await _get_or_create_settings(tenant.id, db)

    t_settings.whatsapp_phone_id = body.phone_number_id
    t_settings.whatsapp_token = encrypt_secret(body.access_token)

    await db.commit()
    await db.refresh(t_settings)
    return TenantSettingsOut.model_validate(t_settings)


@router.put("/email", response_model=TenantSettingsOut)
async def update_email_settings(body: EmailSettingsUpdate, ctx: TenantContext):
    """
    Stores the IMAP password encrypted with AES-256 (Fernet).
    """
    user, tenant, db = ctx
    t_settings = await _get_or_create_settings(tenant.id, db)

    t_settings.email_address = body.email
    t_settings.email_password_enc = encrypt_secret(body.password)
    t_settings.imap_server = body.imap_server
    t_settings.imap_port = body.imap_port

    await db.commit()
    await db.refresh(t_settings)
    return TenantSettingsOut.model_validate(t_settings)


@router.put("/templates", response_model=TenantSettingsOut)
async def update_templates(body: TemplateSettingsUpdate, ctx: TenantContext):
    user, tenant, db = ctx
    t_settings = await _get_or_create_settings(tenant.id, db)

    if body.review_message is not None:
        t_settings.review_message_template = body.review_message
    if body.reminder_message is not None:
        t_settings.reminder_message_template = body.reminder_message
    if body.keywords is not None:
        t_settings.keywords = body.keywords
    if body.booking_link is not None:
        t_settings.booking_link = body.booking_link
    if body.google_maps_url is not None:
        t_settings.google_maps_url = body.google_maps_url

    await db.commit()
    await db.refresh(t_settings)
    return TenantSettingsOut.model_validate(t_settings)


@router.post("/whatsapp/test", status_code=status.HTTP_200_OK)
async def test_whatsapp(body: WhatsAppTestRequest, ctx: TenantContext):
    """Send a test message to verify WhatsApp configuration works."""
    user, tenant, db = ctx
    t_settings = await _get_or_create_settings(tenant.id, db)

    if not t_settings.whatsapp_phone_id or not t_settings.whatsapp_token:
        raise HTTPException(
            status_code=422,
            detail="WhatsApp is not configured. Please add your phone_number_id and token first.",
        )

    from app.workers.message_tasks import send_whatsapp_message
    send_whatsapp_message.delay(
        tenant_id=str(tenant.id),
        to_phone=body.phone,
        message_body="✅ RestaurantOS: Tu configuración de WhatsApp funciona correctamente!",
    )

    return {"status": "queued", "message": f"Test message queued for {body.phone}"}
