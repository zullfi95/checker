import hashlib
import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse, HTMLResponse
from app.config import settings

COOKIE_NAME = "checker_session"
_valid_tokens: set[str] = set()

PUBLIC_PATHS = {"/login", "/static"}


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password: str) -> bool:
    return password == settings.auth_password


def create_session_token() -> str:
    token = secrets.token_hex(32)
    _valid_tokens.add(token)
    return token


def is_valid_token(token: str) -> bool:
    return token in _valid_tokens


def revoke_token(token: str):
    _valid_tokens.discard(token)


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if any(path.startswith(p) for p in PUBLIC_PATHS):
            return await call_next(request)

        token = request.cookies.get(COOKIE_NAME)
        if token and is_valid_token(token):
            return await call_next(request)

        if path.startswith("/api/"):
            return HTMLResponse(
                content='{"detail":"Unauthorized"}',
                status_code=401,
                media_type="application/json",
            )

        return RedirectResponse(url="/login", status_code=302)
