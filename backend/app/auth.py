from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from fastapi import HTTPException, Request, status

from app.config import Settings

SESSION_COOKIE_NAME = "hryawatch_session"


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(token: str) -> bytes:
    padding = "=" * (-len(token) % 4)
    return base64.urlsafe_b64decode(token + padding)


def verify_credentials(username: str, password: str, settings: Settings) -> bool:
    user_ok = secrets.compare_digest(username.encode("utf-8"), settings.admin_user.encode("utf-8"))
    pass_ok = secrets.compare_digest(password.encode("utf-8"), settings.admin_pass.encode("utf-8"))
    return user_ok and pass_ok


def create_session_token(username: str, settings: Settings, now: int | None = None) -> str:
    issued_at = int(time.time()) if now is None else now
    payload = {
        "sub": username,
        "iat": issued_at,
        "exp": issued_at + settings.session_ttl_seconds,
    }
    encoded_payload = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(
        settings.session_secret.encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded_payload}.{_b64url_encode(signature)}"


def verify_session_token(token: str, settings: Settings, now: int | None = None) -> str | None:
    if not token or "." not in token:
        return None
    parts = token.split(".", 1)
    if len(parts) != 2:
        return None
    encoded_payload, encoded_sig = parts

    expected_sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        provided_sig = _b64url_decode(encoded_sig)
    except (binascii.Error, ValueError):
        return None

    if not hmac.compare_digest(provided_sig, expected_sig):
        return None

    try:
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None

    current_time = int(time.time()) if now is None else now
    if not isinstance(payload, dict) or int(payload.get("exp", 0)) <= current_time:
        return None

    subject = payload.get("sub")
    if not isinstance(subject, str) or not secrets.compare_digest(subject, settings.admin_user):
        return None
    return subject


def _verify_basic_auth_header(auth_header: str, settings: Settings) -> str | None:
    if not auth_header.startswith("Basic "):
        return None
    encoded = auth_header[6:].strip()
    try:
        decoded = base64.b64decode(encoded).decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None

    if ":" not in decoded:
        return None
    username, password = decoded.split(":", 1)
    if verify_credentials(username, password, settings):
        return username
    return None


def authenticate_request(request: Request, settings: Settings) -> str | None:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        user = verify_session_token(cookie_token, settings)
        if user:
            return user

    auth_header = request.headers.get("Authorization")
    if auth_header:
        return _verify_basic_auth_header(auth_header, settings)

    return None


def require_auth(request: Request) -> str:
    settings: Settings = request.app.state.settings
    username = authenticate_request(request, settings)
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return username
