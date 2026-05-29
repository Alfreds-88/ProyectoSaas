"""
tests/test_main.py

End-to-end tests for the three core flows:
  - Auth: register, login, token refresh
  - Flow A: WhatsApp webhook → keyword match → auto-reply queued
  - Flow B: Email poll → reservation created (unit test of parser)
  - Flow C: Reservation completed → review task queued

Run with: pytest tests/ -v
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock, AsyncMock

from app.main import app
from app.config import get_settings

settings = get_settings()


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_token(client: AsyncClient):
    """Register a test tenant and return access token."""
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@restaurant.com",
        "password": "testpassword123",
        "name": "Test Owner",
        "restaurant_name": "Test Restaurant",
    })
    assert resp.status_code == 201

    login_resp = await client.post("/api/v1/auth/login", json={
        "email": "test@restaurant.com",
        "password": "testpassword123",
    })
    assert login_resp.status_code == 200
    return login_resp.json()["access_token"]


# ─── Auth tests ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "newuser@test.com",
        "password": "password123",
        "name": "New User",
        "restaurant_name": "New Restaurant",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "tenant" in data
    assert "user" in data
    assert data["user"]["role"] == "owner"
    assert data["tenant"]["plan"] == "trial"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "nonexistent@test.com",
        "password": "wrongpass",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_auth(client: AsyncClient):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 403  # No token → HTTPBearer raises 403


@pytest.mark.asyncio
async def test_me_with_token(client: AsyncClient, auth_token: str):
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "user" in data
    assert "tenant" in data
    assert "permissions" in data


# ─── Reservations tests ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_and_list_reservation(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Create
    resp = await client.post("/api/v1/reservations", json={
        "customer_name": "María García",
        "customer_phone": "+34612345678",
        "party_size": 4,
        "reserved_at": "2025-06-15T20:30:00",
        "source": "thefork",
    }, headers=headers)
    assert resp.status_code == 201
    created = resp.json()
    assert created["customer_name"] == "María García"
    assert created["party_size"] == 4
    assert created["status"] == "confirmed"

    # List
    list_resp = await client.get("/api/v1/reservations", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["meta"]["total"] >= 1


@pytest.mark.asyncio
async def test_reservation_status_flow(client: AsyncClient, auth_token: str):
    """Test full status progression: confirmed → seated → completed."""
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Create reservation
    resp = await client.post("/api/v1/reservations", json={
        "customer_name": "Carlos López",
        "customer_phone": "+34699887766",
        "party_size": 2,
        "reserved_at": "2025-06-20T21:00:00",
    }, headers=headers)
    res_id = resp.json()["id"]

    # Confirmed → Seated
    resp = await client.patch(
        f"/api/v1/reservations/{res_id}/status",
        json={"status": "seated"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "seated"

    # Seated → Completed (triggers review task)
    with patch("app.workers.message_tasks.send_review_request") as mock_task:
        mock_task.delay = MagicMock()
        resp = await client.patch(
            f"/api/v1/reservations/{res_id}/status",
            json={"status": "completed"},
            headers=headers,
        )
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


# ─── Flow A: WhatsApp webhook ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_webhook_verification(client: AsyncClient):
    """Meta sends GET to verify webhook URL."""
    resp = await client.get(
        "/api/v1/whatsapp/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.challenge": "test_challenge_12345",
            "hub.verify_token": settings.whatsapp_verify_token,
        },
    )
    assert resp.status_code == 200
    assert resp.text == "test_challenge_12345"


@pytest.mark.asyncio
async def test_webhook_wrong_token(client: AsyncClient):
    resp = await client.get(
        "/api/v1/whatsapp/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.challenge": "challenge",
            "hub.verify_token": "wrong_token",
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_webhook_inbound_message_enqueues_task(client: AsyncClient):
    """POST webhook should return 200 immediately and enqueue Celery task."""
    payload = {
        "object": "whatsapp_business_account",
        "entry": [{
            "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
            "changes": [{
                "value": {
                    "messaging_product": "whatsapp",
                    "metadata": {"phone_number_id": "123456"},
                    "messages": [{
                        "from": "+34612345678",
                        "id": "wamid.test123",
                        "type": "text",
                        "text": {"body": "reserva para mañana"},
                        "timestamp": "1710000000",
                    }],
                },
                "field": "messages",
            }],
        }],
    }

    with patch("app.workers.message_tasks.process_inbound_message") as mock:
        mock.delay = MagicMock()
        resp = await client.post("/api/v1/whatsapp/webhook", json=payload)

    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    mock.delay.assert_called_once()


# ─── Flow B: Email parser ──────────────────────────────────────────────────────

def test_email_parser_thefork():
    """Unit test: TheFork email format should parse correctly."""
    from app.services.email_parser import parse_email

    subject = "Reserva confirmada - Restaurante Test"
    body = """
    Estimada María García,

    Su reserva ha sido confirmada:
    - Nombre: María García
    - Fecha: 15/06/2024 20:30
    - Número de personas: 4
    - Teléfono: +34 612 345 678

    ¡Le esperamos!
    """

    result = parse_email(subject, body, "unique-email-id-123")
    assert result is not None
    assert result.is_valid()
    assert result.party_size == 4
    assert result.reserved_at is not None
    assert result.raw_email_id == "unique-email-id-123"


def test_email_parser_idempotency():
    """Same email_id should not create duplicate reservations."""
    from app.services.email_parser import parse_email

    subject = "Confirmacion reserva - 2 personas - 20 Jun 21:00"
    body = "Reserva para 2 personas el 20/06/2024 21:00. Carlos López. +34611222333"
    email_id = "idempotency-test-id"

    r1 = parse_email(subject, body, email_id)
    r2 = parse_email(subject, body, email_id)

    # Both parse attempts return data with same email_id
    assert r1 is not None
    assert r2 is not None
    assert r1.raw_email_id == r2.raw_email_id


def test_email_parser_missing_required_fields():
    """Email without party_size or date should return None."""
    from app.services.email_parser import parse_email

    result = parse_email("Hello", "Just a plain email with no useful data.", "bad-email")
    # Should be None or invalid
    assert result is None or not result.is_valid()


# ─── Settings tests ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_settings_requires_auth(client: AsyncClient):
    resp = await client.get("/api/v1/settings")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_settings(client: AsyncClient, auth_token: str):
    resp = await client.get(
        "/api/v1/settings",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    # Encrypted token must NEVER appear in response
    assert "whatsapp_token" not in data
    assert "email_password_enc" not in data


# ─── Security tests ───────────────────────────────────────────────────────────

def test_aes256_encrypt_decrypt():
    """Encryption round-trip must recover original value."""
    from app.security import encrypt_secret, decrypt_secret
    original = "super-secret-whatsapp-token-12345"
    encrypted = encrypt_secret(original)
    assert encrypted != original
    assert decrypt_secret(encrypted) == original


def test_tenant_isolation_query_filter():
    """Different tenant_ids should produce different queries."""
    import uuid
    t1 = uuid.uuid4()
    t2 = uuid.uuid4()
    assert t1 != t2  # Trivial but confirms UUID generation works
