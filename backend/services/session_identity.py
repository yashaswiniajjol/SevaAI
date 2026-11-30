import hashlib
import secrets

from fastapi import Request, Response

from config import settings

SESSION_OWNER_COOKIE = "sevaai_session_owner"
SESSION_OWNER_COOKIE_MAX_AGE = 30 * 24 * 60 * 60


def session_client_id(request: Request, response: Response) -> str:
    token = request.cookies.get(SESSION_OWNER_COOKIE, "")
    valid_token = (
        len(token) == 43
        and token.isascii()
        and all(char.isalnum() or char in "-_" for char in token)
    )
    if not valid_token:
        token = secrets.token_urlsafe(32)
        secure = settings.SESSION_OWNER_COOKIE_SECURE or request.url.scheme == "https"
        response.set_cookie(
            key=SESSION_OWNER_COOKIE,
            value=token,
            max_age=SESSION_OWNER_COOKIE_MAX_AGE,
            httponly=True,
            secure=secure,
            samesite="none" if secure else "lax",
            path="/api/chat",
        )
    return hashlib.sha256(token.encode("ascii")).hexdigest()
