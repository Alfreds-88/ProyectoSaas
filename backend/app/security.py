"""
Security utilities:
  - JWT access + refresh token creation/verification
  - Fernet (AES-128-CBC + HMAC-SHA256) encryption for tenant secrets
  - Password hashing with bcrypt
"""
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from cryptography.fernet import Fernet
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import get_settings

settings = get_settings()

# ─── Password hashing ─────────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# ─── JWT ──────────────────────────────────────────────────────────────────────
def create_access_token(subject: str, tenant_id: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": subject,  # user_id
        "tenant_id": tenant_id,
        "role": role,
        "type": "access",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_refresh_token(subject: str, tenant_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.refresh_token_expire_days
    )
    payload = {
        "sub": subject,
        "tenant_id": tenant_id,
        "type": "refresh",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """Raises JWTError if invalid or expired."""
    return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])


# ─── AES-256 Encryption (Fernet) ─────────────────────────────────────────────
def _get_fernet() -> Fernet:
    key = settings.encryption_key.encode()
    # Fernet expects a URL-safe base64-encoded 32-byte key
    # If not already Fernet format, derive it
    try:
        return Fernet(key)
    except Exception:
        import base64
        # Pad/truncate to 32 bytes then base64-encode
        padded = key[:32].ljust(32, b"=")
        return Fernet(base64.urlsafe_b64encode(padded))


def encrypt_secret(value: str) -> str:
    """Encrypt a sensitive string (WhatsApp token, email password)."""
    return _get_fernet().encrypt(value.encode()).decode()


def decrypt_secret(encrypted_value: str) -> str:
    """Decrypt a Fernet-encrypted string."""
    return _get_fernet().decrypt(encrypted_value.encode()).decode()


# ─── HMAC-SHA256 for WhatsApp webhook verification ────────────────────────────
import hashlib
import hmac


def verify_whatsapp_signature(payload: bytes, signature_header: str, app_secret: str) -> bool:
    """
    WhatsApp Cloud API signs every webhook payload with HMAC-SHA256
    using the app secret. Header format: 'sha256=<hex_digest>'
    """
    if not signature_header.startswith("sha256="):
        return False
    expected_sig = signature_header[7:]  # Strip 'sha256='
    computed = hmac.new(
        app_secret.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(computed, expected_sig)


def get_role_permissions(role: str) -> list[str]:
    """Map role to list of permission strings."""
    base = ["read:reservations", "write:reservations", "read:customers", "read:messages"]
    manager = base + ["write:customers", "read:analytics", "write:settings"]
    owner = manager + ["write:analytics", "manage:users", "manage:billing"]

    return {
        "staff": base,
        "manager": manager,
        "owner": owner,
    }.get(role, base)
