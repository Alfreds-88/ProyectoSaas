"""
conftest.py

Test configuration:
  - Uses an in-memory SQLite database (no PostgreSQL needed to run tests)
  - Overrides DATABASE_URL and REDIS_URL with mock/in-memory equivalents
  - Patches Celery tasks to be synchronous (CELERY_TASK_ALWAYS_EAGER)
  - Resets DB tables between test sessions
"""
import os
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

# ─── Override env vars BEFORE any app imports ────────────────────────────────
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
os.environ.setdefault("DATABASE_URL_SYNC", "sqlite:///./test.db")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-32chars!")
os.environ.setdefault("ENCRYPTION_KEY", "dGVzdC1lbmNyeXB0aW9uLWtleS0zMmJ5dGVzISE=")
os.environ.setdefault("WHATSAPP_VERIFY_TOKEN", "test_verify_token")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:3000")


@pytest.fixture(scope="session", autouse=True)
def setup_test_env():
    """Install SQLite-compatible packages if needed."""
    try:
        import aiosqlite  # noqa
    except ImportError:
        import subprocess
        subprocess.run(["pip", "install", "aiosqlite"], check=True)


@pytest_asyncio.fixture(scope="function", autouse=True)
async def reset_db():
    """Create tables before each test, drop after."""
    from app.database import engine, Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture(autouse=True)
def mock_redis(monkeypatch):
    """
    Mock Redis so tests don't need a real Redis instance.
    Uses a simple in-memory dict for token storage.
    """
    store = {}

    class FakeRedis:
        async def get(self, key):
            return store.get(key)

        async def set(self, key, value):
            store[key] = value

        async def setex(self, key, ttl, value):
            store[key] = value

        async def delete(self, key):
            store.pop(key, None)

        async def aclose(self):
            pass

    fake = FakeRedis()

    async def fake_from_url(*args, **kwargs):
        return fake

    import redis.asyncio as aioredis
    monkeypatch.setattr(aioredis, "from_url", fake_from_url)


@pytest.fixture(autouse=True)
def mock_celery_tasks():
    """
    Make all Celery tasks synchronous no-ops in tests.
    Prevents workers from actually trying to connect to Redis.
    """
    with patch("app.workers.message_tasks.process_inbound_message") as mock_inbound, \
         patch("app.workers.message_tasks.send_whatsapp_message") as mock_send, \
         patch("app.workers.message_tasks.send_review_request") as mock_review, \
         patch("app.workers.reminder_tasks.send_reservation_reminder") as mock_reminder:

        mock_inbound.delay = MagicMock()
        mock_send.delay = MagicMock()
        mock_review.delay = MagicMock()
        mock_reminder.apply_async = MagicMock()

        yield {
            "process_inbound_message": mock_inbound,
            "send_whatsapp_message": mock_send,
            "send_review_request": mock_review,
            "send_reservation_reminder": mock_reminder,
        }
