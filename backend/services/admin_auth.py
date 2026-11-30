import hashlib
import hmac
import os
import secrets
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from dotenv import set_key
from fastapi import HTTPException, Request, Response, status

from config import settings

ADMIN_COOKIE_NAME = "sevaai_admin_session"
ADMIN_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
_ADMIN_SIGNUP_LOCK = threading.Lock()


def _session_signature(username: str, expires_at: int) -> str:
    secret = settings.ADMIN_SESSION_SECRET.encode("utf-8")
    payload = f"{username}:{expires_at}".encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def _configuration_ready() -> bool:
    return bool(
        settings.ADMIN_USERNAME
        and settings.ADMIN_PASSWORD
        and len(settings.ADMIN_SESSION_SECRET) >= 32
        and settings.ADMIN_SESSION_TTL_SECONDS > 0
    )


def admin_signup_enabled() -> bool:
    return settings.ADMIN_SIGNUP_ENABLED


def register_admin(username: str, password: str) -> None:
    with _ADMIN_SIGNUP_LOCK:
        if not settings.ADMIN_SIGNUP_ENABLED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Admin sign-up is unavailable.",
            )

        session_secret = secrets.token_urlsafe(48)

        temp_fd, temp_name = tempfile.mkstemp(
            prefix=".admin-env-",
            suffix=".tmp",
            dir=ADMIN_ENV_PATH.parent,
        )
        os.close(temp_fd)
        temp_path = Path(temp_name)
        try:
            if ADMIN_ENV_PATH.exists():
                with ADMIN_ENV_PATH.open("rb") as source, temp_path.open("wb") as target:
                    target.write(source.read())

            for key, value in (
                ("ADMIN_USERNAME", username),
                ("ADMIN_PASSWORD", password),
                ("ADMIN_SESSION_SECRET", session_secret),
                ("ADMIN_SIGNUP_ENABLED", "false"),
            ):
                set_key(temp_path, key, value, quote_mode="always", encoding="utf-8")

            os.replace(temp_path, ADMIN_ENV_PATH)
        finally:
            if temp_path.exists():
                temp_path.unlink()

        os.environ["ADMIN_USERNAME"] = username
        os.environ["ADMIN_PASSWORD"] = password
        os.environ["ADMIN_SESSION_SECRET"] = session_secret
        os.environ["ADMIN_SIGNUP_ENABLED"] = "false"
        settings.ADMIN_USERNAME = username
        settings.ADMIN_PASSWORD = password
        settings.ADMIN_SESSION_SECRET = session_secret
        settings.ADMIN_SIGNUP_ENABLED = False


def create_admin_session(response: Response, username: str) -> None:
    expires_at = int(time.time()) + settings.ADMIN_SESSION_TTL_SECONDS
    signature = _session_signature(username, expires_at)
    response.set_cookie(
        key=ADMIN_COOKIE_NAME,
        value=f"{username}:{expires_at}:{signature}",
        max_age=settings.ADMIN_SESSION_TTL_SECONDS,
        httponly=True,
        secure=settings.ADMIN_COOKIE_SECURE,
        samesite="strict",
        path="/api/admin",
    )


def clear_admin_session(response: Response) -> None:
    response.delete_cookie(
        key=ADMIN_COOKIE_NAME,
        httponly=True,
        secure=settings.ADMIN_COOKIE_SECURE,
        samesite="strict",
        path="/api/admin",
    )


def authenticate_admin(username: str, password: str) -> None:
    if not _configuration_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin sign-in is not configured.",
        )

    username_matches = hmac.compare_digest(username, settings.ADMIN_USERNAME)
    password_matches = hmac.compare_digest(password, settings.ADMIN_PASSWORD)
    if not username_matches or not password_matches:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin credentials.",
        )


def require_admin(request: Request) -> str:
    if not _configuration_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin sign-in is not configured.",
        )

    cookie: Optional[str] = request.cookies.get(ADMIN_COOKIE_NAME)
    if not cookie:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin sign-in required.",
        )

    try:
        username, expires_at_text, signature = cookie.rsplit(":", 2)
        expires_at = int(expires_at_text)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin sign-in required.",
        ) from None

    expected_signature = _session_signature(username, expires_at)
    is_valid = (
        hmac.compare_digest(username, settings.ADMIN_USERNAME)
        and expires_at > int(time.time())
        and hmac.compare_digest(signature, expected_signature)
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin sign-in required.",
        )
    return username
