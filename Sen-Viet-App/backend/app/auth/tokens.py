import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import jwt


class TokenError(Exception):
    pass


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    name: str


def create_access_token(user_id: uuid.UUID, name: str, secret: str, ttl_s: int, now: datetime) -> str:
    issued = int(now.timestamp())
    payload = {"sub": str(user_id), "name": name, "typ": "access", "iat": issued, "exp": issued + ttl_s}
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, secret: str, now: datetime | None = None) -> AccessClaims:
    try:
        data = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_exp": False, "verify_iat": False, "require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise TokenError("invalid token") from exc
    if data.get("typ") != "access":
        raise TokenError("wrong token type")
    current = (now or datetime.now(timezone.utc)).timestamp()
    if data["exp"] <= current:
        raise TokenError("token expired")
    try:
        user_id = uuid.UUID(data["sub"])
    except ValueError as exc:
        raise TokenError("bad subject") from exc
    return AccessClaims(user_id=user_id, name=str(data.get("name", "")))


def authenticate_header(header: str | None, secret: str, now: datetime | None = None) -> AccessClaims:
    if not header or not header.startswith("Bearer "):
        raise TokenError("missing bearer token")
    return decode_access_token(header[len("Bearer ") :].strip(), secret, now)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str]:
    """Trả về (token thô gửi cho app, bản băm lưu DB)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_refresh_token(raw)
