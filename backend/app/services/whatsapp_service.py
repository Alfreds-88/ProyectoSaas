"""
services/whatsapp_service.py

Handles all communication with WhatsApp Cloud API.
Tokens are decrypted on-the-fly; never stored in memory longer than needed.
"""
import logging
from typing import Any

import httpx

from app.security import decrypt_secret

logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v18.0"


class WhatsAppService:
    def __init__(self, phone_number_id: str, encrypted_token: str):
        self.phone_number_id = phone_number_id
        self._token = decrypt_secret(encrypted_token)

    @property
    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    @property
    def _url(self) -> str:
        return f"{GRAPH_API_BASE}/{self.phone_number_id}/messages"

    async def send_text(self, to: str, body: str) -> dict[str, Any]:
        """Send a plain text message."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        return await self._post(payload)

    async def send_template(
        self,
        to: str,
        template_name: str,
        language_code: str = "es",
        components: list | None = None,
    ) -> dict[str, Any]:
        """Send a pre-approved template message."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": components or [],
            },
        }
        return await self._post(payload)

    async def mark_as_read(self, wamid: str) -> None:
        """Mark an inbound message as read (shows blue ticks)."""
        payload = {
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": wamid,
        }
        await self._post(payload)

    async def _post(self, payload: dict) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(self._url, json=payload, headers=self._headers)
            resp.raise_for_status()
            data = resp.json()
            logger.info("WhatsApp API response: %s", data)
            return data


def render_template(template: str, **variables: str) -> str:
    """
    Simple template renderer using Python str.format_map.
    Variables: {customer_name}, {review_link}, {booking_link}, etc.
    Missing keys are left as-is to avoid crashes on partial configs.
    """
    class SafeDict(dict):
        def __missing__(self, key):
            return f"{{{key}}}"

    return template.format_map(SafeDict(**variables))
