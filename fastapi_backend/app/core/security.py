import hashlib
from datetime import timedelta

import bcrypt
import jwt
from fastapi import Request

from ..config import get_settings
from .clock import utcnow

_BCRYPT_LIMIT = 72  # bytes; matches what passlib did with the existing hashes


def hash_secret(plain: str) -> str:
    return bcrypt.hashpw(plain.encode()[:_BCRYPT_LIMIT], bcrypt.gensalt()).decode()


def verify_secret(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode()[:_BCRYPT_LIMIT], hashed.encode())
    except (ValueError, AttributeError):
        return False


# Compared against when there is no account, so a missing email takes as long as a wrong password.
DUMMY_HASH = bcrypt.hashpw(b"no such account", bcrypt.gensalt()).decode()


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def create_access_token(user_id: str, version: int = 0) -> str:
    settings = get_settings()
    claims = {"sub": user_id, "type": "access", "tv": version, "exp": utcnow() + timedelta(minutes=settings.access_token_expire_minutes)}
    return jwt.encode(claims, settings.secret_key, algorithm="HS256")


def read_access_token(token: str) -> tuple[str, int] | None:
    try:
        claims = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        return None
    if claims.get("type") != "access":
        return None
    return str(claims["sub"]), int(claims.get("tv", 0))


def client_ip(request: Request) -> str:
    """X-Forwarded-For is written by clients, so only the entries added by our own proxies count."""
    hops = get_settings().trusted_proxy_count
    if hops > 0:
        chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(chain) >= hops:
            return chain[-hops]
    return request.client.host if request.client else "unknown"
