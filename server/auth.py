from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from server.db import get_session
from server.models import User


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64url_decode(data: str) -> bytes:
    pad_len = (4 - len(data) % 4) % 4
    return base64.urlsafe_b64decode(data + ("=" * pad_len))


_DEV_AUTH_SECRET = "change-me-before-production"


def _auth_secret() -> str:
    secret = os.getenv("AUTH_SECRET", _DEV_AUTH_SECRET)
    env = os.getenv("ENV", "dev").lower()
    if env in ("prod", "production") and secret == _DEV_AUTH_SECRET:
        raise RuntimeError("Set AUTH_SECRET before running in production")
    return secret


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algo, salt, digest_hex = password_hash.split("$", 2)
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    expected = bytes.fromhex(digest_hex)
    return hmac.compare_digest(digest, expected)


def create_access_token(*, user_id: int, email: str, ttl_seconds: int | None = None) -> str:
    exp_seconds = ttl_seconds or int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "604800"))
    now = int(dt.datetime.now(dt.UTC).timestamp())
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + exp_seconds,
    }
    encoded_payload = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(_auth_secret().encode(), encoded_payload.encode(), hashlib.sha256).digest()
    return f"{encoded_payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    try:
        payload_b64, sig_b64 = token.split(".", 1)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from e
    expected_sig = hmac.new(_auth_secret().encode(), payload_b64.encode(), hashlib.sha256).digest()
    got_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(expected_sig, got_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature")
    try:
        payload = json.loads(_b64url_decode(payload_b64))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload") from e
    exp = int(payload.get("exp", 0))
    now = int(dt.datetime.now(dt.UTC).timestamp())
    if exp <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    return payload


def _extract_bearer(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Authorization header")
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authorization scheme")
    return parts[1]


async def get_current_user(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> User:
    token = _extract_bearer(authorization)
    payload = decode_access_token(token)
    try:
        user_id = int(payload.get("sub", "0"))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject") from e
    user = (await session.execute(select(User).where(User.id == user_id))).scalars().first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user
