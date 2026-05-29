"""
workers/message_tasks.py

Celery tasks for WhatsApp message processing:
  - process_inbound_message: keyword matching + auto-reply
  - send_whatsapp_message: outbound message via Cloud API
  - send_review_request: post-completion review solicitation (Flujo C)
"""
import asyncio
import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async coroutine from a sync Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _get_sync_db():
    """
    Celery workers use a synchronous SQLAlchemy session
    (asyncpg doesn't work in Celery's threading model).
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.config import get_settings
    settings = get_settings()
    engine = create_engine(settings.database_url_sync, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    return Session()


# ─── Flujo A: Process inbound WhatsApp message ───────────────────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def process_inbound_message(self, payload: dict, tenant_id: str = None):
    """
    Called immediately after webhook receives a message.
    1. Extract message data from WhatsApp payload
    2. Upsert customer record
    3. Save inbound message to DB
    4. Check keywords → enqueue auto-reply if match
    """
    try:
        from app.models.customer import Customer
        from app.models.message import WhatsAppMessage
        from app.models.tenant import Tenant, TenantSettings

        db = _get_sync_db()
        try:
            # Parse WhatsApp Cloud API payload structure
            entry = payload.get("entry", [{}])[0]
            changes = entry.get("changes", [{}])[0]
            value = changes.get("value", {})

            messages = value.get("messages", [])
            if not messages:
                return  # Status update, not a message

            msg = messages[0]
            from_phone = msg.get("from", "")
            wamid = msg.get("id", "")
            msg_type = msg.get("type", "text")
            phone_number_id = value.get("metadata", {}).get("phone_number_id", "")

            # Extract message body
            body = ""
            if msg_type == "text":
                body = msg.get("text", {}).get("body", "")
            elif msg_type == "interactive":
                body = msg.get("interactive", {}).get("button_reply", {}).get("title", "")

            # Find tenant by WhatsApp phone_number_id
            if not tenant_id:
                settings_row = db.execute(
                    select(TenantSettings).where(
                        TenantSettings.whatsapp_phone_id == phone_number_id
                    )
                ).scalar_one_or_none()
                if not settings_row:
                    logger.warning("No tenant found for phone_number_id=%s", phone_number_id)
                    return
                tenant_id = str(settings_row.tenant_id)

            tenant_uuid = UUID(tenant_id)

            # Upsert customer
            existing_customer = db.execute(
                select(Customer).where(
                    and_(
                        Customer.tenant_id == tenant_uuid,
                        Customer.phone == from_phone,
                    )
                )
            ).scalar_one_or_none()

            if not existing_customer:
                existing_customer = Customer(
                    tenant_id=tenant_uuid,
                    phone=from_phone,
                )
                db.add(existing_customer)
                db.flush()

            existing_customer.last_contact_at = datetime.utcnow()

            # Idempotency: skip duplicate wamids
            if wamid:
                dup = db.execute(
                    select(WhatsAppMessage).where(WhatsAppMessage.wamid == wamid)
                ).scalar_one_or_none()
                if dup:
                    logger.info("Duplicate wamid=%s, skipping", wamid)
                    return

            # Save inbound message
            inbound_msg = WhatsAppMessage(
                tenant_id=tenant_uuid,
                customer_id=existing_customer.id,
                wamid=wamid,
                direction="inbound",
                from_phone=from_phone,
                to_phone=phone_number_id,
                message_type=msg_type,
                body=body,
                status="received",
            )
            db.add(inbound_msg)

            # Load tenant settings for keyword matching
            t_settings = db.execute(
                select(TenantSettings).where(TenantSettings.tenant_id == tenant_uuid)
            ).scalar_one_or_none()

            db.commit()

            # ── Keyword matching ──────────────────────────────────────────────
            if (
                t_settings
                and t_settings.auto_reply_enabled
                and body
                and not existing_customer.opt_out_whatsapp
            ):
                keywords: dict = t_settings.keywords or {}
                body_lower = body.lower().strip()

                matched_response = None
                for keyword, response_template in keywords.items():
                    if keyword.lower() in body_lower:
                        from app.services.whatsapp_service import render_template
                        matched_response = render_template(
                            response_template,
                            booking_link=t_settings.booking_link or "",
                            menu_link=t_settings.menu_link or "",
                            customer_name=existing_customer.name or "",
                        )
                        break

                if matched_response:
                    send_whatsapp_message.delay(
                        tenant_id=tenant_id,
                        to_phone=from_phone,
                        message_body=matched_response,
                    )

        finally:
            db.close()

    except Exception as exc:
        logger.error("process_inbound_message failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc)


# ─── Send outbound WhatsApp message ──────────────────────────────────────────

@celery_app.task(bind=True, max_retries=5, default_retry_delay=60)
def send_whatsapp_message(
    self,
    tenant_id: str,
    to_phone: str,
    message_body: str,
    reservation_id: str = None,
    template_name: str = None,
):
    """
    Sends a WhatsApp message via Cloud API and records it in DB.
    Retries up to 5 times with exponential backoff on API errors.
    """
    try:
        from app.models.message import WhatsAppMessage
        from app.models.tenant import TenantSettings

        db = _get_sync_db()
        try:
            tenant_uuid = UUID(tenant_id)
            t_settings = db.execute(
                select(TenantSettings).where(TenantSettings.tenant_id == tenant_uuid)
            ).scalar_one_or_none()

            if not t_settings or not t_settings.whatsapp_phone_id or not t_settings.whatsapp_token:
                logger.error("WhatsApp not configured for tenant %s", tenant_id)
                return

            # Send via WhatsApp Cloud API
            import httpx
            from app.security import decrypt_secret

            token = decrypt_secret(t_settings.whatsapp_token)
            url = f"https://graph.facebook.com/v18.0/{t_settings.whatsapp_phone_id}/messages"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            msg_payload = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to_phone,
                "type": "text",
                "text": {"preview_url": True, "body": message_body},
            }

            response = httpx.post(url, json=msg_payload, headers=headers, timeout=10.0)
            response.raise_for_status()
            data = response.json()

            wamid = data.get("messages", [{}])[0].get("id")

            # Record outbound message
            outbound = WhatsAppMessage(
                tenant_id=tenant_uuid,
                wamid=wamid,
                direction="outbound",
                from_phone=t_settings.whatsapp_phone_id,
                to_phone=to_phone,
                message_type="text",
                body=message_body,
                template_name=template_name,
                status="sent",
                reservation_id=UUID(reservation_id) if reservation_id else None,
            )
            db.add(outbound)
            db.commit()
            logger.info("Sent WhatsApp to %s wamid=%s", to_phone, wamid)
            return wamid

        finally:
            db.close()

    except Exception as exc:
        logger.error("send_whatsapp_message failed: %s", exc, exc_info=True)
        countdown = 60 * (2 ** self.request.retries)  # Exponential: 60s, 120s, 240s...
        raise self.retry(exc=exc, countdown=countdown)


# ─── Flujo C: Send review request after completed reservation ────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=120)
def send_review_request(self, reservation_id: str):
    """
    Sends a WhatsApp review solicitation to the customer.
    Guards: review_sent=False, customer opt_out=False.
    Creates a ReviewRequest record and marks reservation.review_sent=True.
    """
    try:
        from app.models.reservation import Reservation
        from app.models.customer import Customer
        from app.models.tenant import TenantSettings
        from app.models.analytics import ReviewRequest
        from app.services.whatsapp_service import render_template

        db = _get_sync_db()
        try:
            res_uuid = UUID(reservation_id)

            reservation = db.execute(
                select(Reservation)
                .options(selectinload(Reservation.customer))
                .where(Reservation.id == res_uuid)
            ).scalar_one_or_none()

            if not reservation:
                logger.warning("Reservation %s not found for review", reservation_id)
                return

            # Guards
            if reservation.review_sent:
                logger.info("Review already sent for reservation %s", reservation_id)
                return

            customer = reservation.customer
            if customer and customer.opt_out_whatsapp:
                logger.info("Customer opted out, skipping review for %s", reservation_id)
                return

            to_phone = reservation.customer_phone or (customer.phone if customer else None)
            if not to_phone:
                logger.warning("No phone for review, reservation %s", reservation_id)
                return

            # Load tenant settings
            t_settings = db.execute(
                select(TenantSettings).where(
                    TenantSettings.tenant_id == reservation.tenant_id
                )
            ).scalar_one_or_none()

            if not t_settings or not t_settings.google_maps_url:
                logger.warning("No Google Maps URL configured for tenant %s", reservation.tenant_id)
                return

            # Render message template
            template = (
                t_settings.review_message_template
                or "¡Gracias por visitarnos, {customer_name}! 🍽️ Tu opinión nos ayuda a mejorar. Déjanos tu reseña aquí: {review_link}"
            )
            message = render_template(
                template,
                customer_name=reservation.customer_name or (customer.name if customer else "estimado cliente"),
                review_link=t_settings.google_maps_url,
            )

            # Send via WhatsApp
            import httpx
            from app.security import decrypt_secret

            token = decrypt_secret(t_settings.whatsapp_token)
            url = f"https://graph.facebook.com/v18.0/{t_settings.whatsapp_phone_id}/messages"
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            payload = {
                "messaging_product": "whatsapp",
                "to": to_phone,
                "type": "text",
                "text": {"preview_url": True, "body": message},
            }
            response = httpx.post(url, json=payload, headers=headers, timeout=10.0)
            response.raise_for_status()
            wamid = response.json().get("messages", [{}])[0].get("id")

            # Create ReviewRequest record
            review_req = ReviewRequest(
                tenant_id=reservation.tenant_id,
                reservation_id=reservation.id,
                customer_id=customer.id if customer else None,
                message_wamid=wamid,
                status="sent",
            )
            db.add(review_req)

            # Mark reservation as review sent
            reservation.review_sent = True
            reservation.updated_at = datetime.utcnow()

            db.commit()
            logger.info("Review request sent to %s for reservation %s", to_phone, reservation_id)

        finally:
            db.close()

    except Exception as exc:
        logger.error("send_review_request failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc)
