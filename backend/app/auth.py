"""Supabase authentication.

The frontend signs in with Supabase (email/password) and sends the access token
as a Bearer header. We validate it by calling Supabase's ``/auth/v1/user``
endpoint (works regardless of the project's JWT signing scheme), with a short
in-process cache to avoid a round-trip on every request.

Owner-only scoping: ``tournaments.owner_id`` holds the Supabase user id; routes
check it against the authenticated user. Set ``AUTH_ENABLED=false`` to bypass
auth with a dev user for local work.
"""

import time
from dataclasses import dataclass

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

_DEV_USER_ID = "dev-user"
_CACHE_TTL = 60.0  # seconds

# token -> (expires_at, AuthUser)
_cache: dict[str, tuple[float, "AuthUser"]] = {}

# auto_error=False so we can return a clean 401 ourselves.
_bearer = HTTPBearer(auto_error=False)


@dataclass
class AuthUser:
    id: str
    email: str | None


def verify_token(token: str) -> AuthUser:
    cached = _cache.get(token)
    now = time.time()
    if cached and cached[0] > now:
        return cached[1]

    resp = httpx.get(
        f"{settings.supabase_url}/auth/v1/user",
        headers={
            "Authorization": f"Bearer {token}",
            "apikey": settings.supabase_anon_key or settings.supabase_key,
        },
        timeout=15.0,
    )
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    data = resp.json()
    user = AuthUser(id=data["id"], email=data.get("email"))
    _cache[token] = (now + _CACHE_TTL, user)
    return user


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> AuthUser:
    if not settings.auth_enabled:
        return AuthUser(id=_DEV_USER_ID, email="dev@example.com")
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return verify_token(creds.credentials)
