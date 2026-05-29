"""
workers/reminder_tasks.py

Celery Beat periodic tasks:
  - poll_reservation_emails: IMAP polling every 5 minutes (Flujo B)
  - send_reservation_reminder: 48h before reminder via WhatsApp
  - cleanup_completed_tasks: housekeeping
"""
import asyncio
import email
import imaplib
import logging
import ssl
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, and_

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _get_sync_db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.config import get_settings
    settings = get_settings()
    engine = create_engine(settings.database_url_sync, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    return Session()


# ─── Flujo B: Poll reservation emails ────────────────────────────────────────

@celery_app.task(name="app.workers.reminder_tasks.poll_reservation_emails")
def poll_reservation_emails():
    """
    Celery Beat runs this every 5 minutes.
    Iterates all tenants with IMAP configured and processes new emails.
    """
    from app.models.tenant import TenantSettings

    db = _get_sync_db()
    try:
        # Get all tenants with email configured
        settings_list = db.execute(
            select(TenantSettings).where(
                and_(
                    TenantSettings.email_address.isnot(None),
                    TenantSettings.email_password_enc.isnot(None),
                )
            )
        ).scalars().all()

        for t_settings in settings_list:
            try:
                _process_tenant_emails(t_settings)
            except Exception as e:
                logger.error(
                    "Email polling failed for tenant %s: %s",
                    t_settings.tenant_id, e, exc_info=True
                )
    finally:
        db.close()


def _process_tenant_emails(t_settings):
    """
    Connect to IMAP, fetch unread emails, parse reservations.
    """
    from app.security import decrypt_secret
    from app.services.email_parser import parse_email
    from app.services.reservation_service import create_from_email
    from app.schemas.reservation import ReservationCreate

    password = decrypt_secret(t_settings.email_password_enc)
    imap_server = t_settings.imap_server or "imap.gmail.com"
    imap_port = t_settings.imap_port or 993

    logger.info("Polling IMAP for tenant %s at %s", t_settings.tenant_id, imap_server)

    # Connect with SSL
    ctx = ssl.create_default_context()
    mail = imaplib.IMAP4_SSL(imap_server, imap_port, ssl_context=ctx)

    try:
        mail.login(t_settings.email_address, password)
        mail.select("INBOX")

        # Search for unread emails
        status, msg_ids = mail.search(None, "UNSEEN")
        if status != "OK" or not msg_ids[0]:
            return

        ids = msg_ids[0].split()
        logger.info("Found %d unread emails for tenant %s", len(ids), t_settings.tenant_id)

        for msg_id_bytes in ids:
            try:
                status, msg_data = mail.fetch(msg_id_bytes, "(RFC822)")
                if status != "OK":
                    continue

                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)

                subject = msg.get("Subject", "")
                message_id = msg.get("Message-ID", str(msg_id_bytes.decode()))
                body = _extract_body(msg)

                # Parse reservation data
                parsed = parse_email(subject, body, message_id)

                if parsed and parsed.is_valid():
                    db = _get_sync_db()
                    try:
                        # Run async reservation creation in sync context
                        loop = asyncio.new_event_loop()
                        reservation = loop.run_until_complete(
                            create_from_email(db, t_settings.tenant_id, parsed)
                        )
                        loop.close()

                        if reservation:
                            # Schedule 48h reminder
                            eta = reservation.reserved_at - timedelta(hours=48)
                            if eta > datetime.utcnow():
                                send_reservation_reminder.apply_async(
                                    args=[str(reservation.id)],
                                    eta=eta,
                                )
                            logger.info(
                                "Created reservation %s from email, reminder scheduled for %s",
                                reservation.id, eta
                            )
                    finally:
                        db.close()

                # Mark email as read regardless of parse success
                mail.store(msg_id_bytes, "+FLAGS", "\\Seen")

            except Exception as e:
                logger.warning("Failed to process email %s: %s", msg_id_bytes, e)
                continue

    finally:
        try:
            mail.logout()
        except Exception:
            pass


def _extract_body(msg) -> str:
    """Extract plain text body from email.Message."""
    body_parts = []

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain":
                charset = part.get_content_charset() or "utf-8"
                try:
                    body_parts.append(part.get_payload(decode=True).decode(charset, errors="replace"))
                except Exception:
                    body_parts.append(str(part.get_payload()))
            elif content_type == "text/html" and not body_parts:
                # Fallback to HTML if no plain text
                import re
                charset = part.get_content_charset() or "utf-8"
                try:
                    html = part.get_payload(decode=True).decode(charset, errors="replace")
                    # Strip HTML tags for basic text extraction
                    clean = re.sub(r"<[^>]+>", " ", html)
                    body_parts.append(clean)
                except Exception:
                    pass
    else:
        charset = msg.get_content_charset() or "utf-8"
        try:
            body_parts.append(msg.get_payload(decode=True).decode(charset, errors="replace"))
        except Exception:
            body_parts.append(str(msg.get_payload()))

    return "\n".join(body_parts)


# ─── Send 48h reminder ────────────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=2, default_retry_delay=300)
def send_reservation_reminder(self, reservation_id: str):
    """
    Sends a WhatsApp reminder 48 hours before a reservation.
    Only sends if: reminder_sent=False and status is confirmed/pending.
    """
    try:
        from app.models.reservation import Reservation
        from app.models.customer import Customer
        from app.models.tenant import TenantSettings
        from app.services.whatsapp_service import render_template

        db = _get_sync_db()
        try:
            res_uuid = UUID(reservation_id)
            reservation = db.execute(
                select(Reservation).where(Reservation.id == res_uuid)
            ).scalar_one_or_none()

            if not reservation:
                return

            # Guards
            if reservation.reminder_sent:
                return
            if reservation.status in ("cancelled", "completed"):
                return

            to_phone = reservation.customer_phone
            if not to_phone and reservation.customer_id:
                customer = db.execute(
                    select(Customer).where(Customer.id == reservation.customer_id)
                ).scalar_one_or_none()
                if customer:
                    to_phone = customer.phone
                    if customer.opt_out_whatsapp:
                        return

            if not to_phone:
                return

            t_settings = db.execute(
                select(TenantSettings).where(
                    TenantSettings.tenant_id == reservation.tenant_id
                )
            ).scalar_one_or_none()

            if not t_settings or not t_settings.whatsapp_token:
                return

            template = (
                t_settings.reminder_message_template
                or "¡Hola {customer_name}! Te recordamos tu reserva para {party_size} personas el {date} a las {time}. ¡Te esperamos! 🍽️"
            )

            from app.security import decrypt_secret
            import httpx

            message = render_template(
                template,
                customer_name=reservation.customer_name,
                party_size=str(reservation.party_size),
                date=reservation.reserved_at.strftime("%d/%m/%Y"),
                time=reservation.reserved_at.strftime("%H:%M"),
            )

            token = decrypt_secret(t_settings.whatsapp_token)
            url = f"https://graph.facebook.com/v18.0/{t_settings.whatsapp_phone_id}/messages"
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            payload = {
                "messaging_product": "whatsapp",
                "to": to_phone,
                "type": "text",
                "text": {"body": message},
            }
            response = httpx.post(url, json=payload, headers=headers, timeout=10.0)
            response.raise_for_status()

            reservation.reminder_sent = True
            reservation.updated_at = datetime.utcnow()
            db.commit()

            logger.info("Reminder sent to %s for reservation %s", to_phone, reservation_id)

        finally:
            db.close()

    except Exception as exc:
        logger.error("send_reservation_reminder failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc)


@celery_app.task(name="app.workers.reminder_tasks.cleanup_completed_tasks")
def cleanup_completed_tasks():
    """Housekeeping: runs hourly."""
    logger.info("Cleanup task ran at %s", datetime.utcnow())
