"""
services/review_service.py

High-level service for sending review requests.
Extracted from message_tasks.py to allow reuse from the API layer.

Used by:
  - workers/message_tasks.send_review_request (Celery task)
  - routers/reservations (manual trigger from dashboard)
"""
import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.analytics import ReviewRequest
from app.models.customer import Customer
from app.models.reservation import Reservation
from app.models.tenant import TenantSettings
from app.services.whatsapp_service import render_template

logger = logging.getLogger(__name__)


class ReviewService:
    def __init__(self, db: Session):
        self.db = db

    def can_send_review(self, reservation: Reservation) -> tuple[bool, str]:
        """
        Returns (can_send: bool, reason: str).
        Checks all guards before sending.
        """
        if reservation.review_sent:
            return False, "review_already_sent"

        if not reservation.customer_phone:
            # Try to get phone from customer record
            if reservation.customer_id:
                customer = self.db.query(Customer).filter(
                    Customer.id == reservation.customer_id
                ).first()
                if not customer or not customer.phone:
                    return False, "no_phone_number"
                if customer.opt_out_whatsapp:
                    return False, "customer_opted_out"
            else:
                return False, "no_phone_number"

        t_settings = self.db.query(TenantSettings).filter(
            TenantSettings.tenant_id == reservation.tenant_id
        ).first()

        if not t_settings:
            return False, "no_tenant_settings"
        if not t_settings.google_maps_url:
            return False, "no_google_maps_url"
        if not t_settings.whatsapp_token:
            return False, "whatsapp_not_configured"

        return True, "ok"

    def build_review_message(
        self,
        reservation: Reservation,
        t_settings: TenantSettings,
    ) -> str:
        template = (
            t_settings.review_message_template
            or "¡Gracias por visitarnos, {customer_name}! 🍽️ "
               "Tu opinión nos ayuda a mejorar. "
               "Déjanos tu reseña aquí: {review_link}"
        )

        # Resolve customer name
        customer_name = reservation.customer_name
        if not customer_name and reservation.customer_id:
            customer = self.db.query(Customer).filter(
                Customer.id == reservation.customer_id
            ).first()
            customer_name = customer.name if customer else "estimado cliente"

        return render_template(
            template,
            customer_name=customer_name or "estimado cliente",
            review_link=t_settings.google_maps_url or "",
        )

    def mark_sent(self, reservation: Reservation, wamid: str | None = None) -> ReviewRequest:
        """Record the review request and mark reservation as sent."""
        review_req = ReviewRequest(
            tenant_id=reservation.tenant_id,
            reservation_id=reservation.id,
            customer_id=reservation.customer_id,
            message_wamid=wamid,
            status="sent",
            sent_at=datetime.utcnow(),
        )
        self.db.add(review_req)

        reservation.review_sent = True
        reservation.updated_at = datetime.utcnow()

        self.db.commit()
        logger.info(
            "Review request sent: reservation=%s customer=%s wamid=%s",
            reservation.id,
            reservation.customer_id,
            wamid,
        )
        return review_req
