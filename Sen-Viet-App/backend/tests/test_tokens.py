import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.auth.tokens import (
    TokenError,
    authenticate_header,
    create_access_token,
    decode_access_token,
    hash_refresh_token,
    new_refresh_token,
)

SECRET = "test-secret-test-secret-test-secret-123456"
NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
USER_ID = uuid.uuid4()


def make(ttl_s=900, secret=SECRET) -> str:
    return create_access_token(USER_ID, "Lan", secret, ttl_s, NOW)


def test_access_token_roundtrip():
    claims = decode_access_token(make(), SECRET, now=NOW + timedelta(seconds=10))
    assert claims.user_id == USER_ID and claims.name == "Lan"


def test_access_token_expires():
    with pytest.raises(TokenError):
        decode_access_token(make(ttl_s=900), SECRET, now=NOW + timedelta(seconds=900))


def test_access_token_rejects_wrong_secret_and_tampering():
    with pytest.raises(TokenError):
        decode_access_token(make(secret="khac" * 12), SECRET, now=NOW)
    with pytest.raises(TokenError):
        decode_access_token(make()[:-3] + "abc", SECRET, now=NOW)
    with pytest.raises(TokenError):
        decode_access_token("khong-phai-jwt", SECRET, now=NOW)


def test_access_token_requires_access_type():
    other = jwt.encode(
        {"sub": str(USER_ID), "name": "Lan", "typ": "refresh", "exp": int(NOW.timestamp()) + 100},
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(TokenError):
        decode_access_token(other, SECRET, now=NOW)


def test_authenticate_header():
    token = make()
    assert authenticate_header(f"Bearer {token}", SECRET, now=NOW).user_id == USER_ID
    for bad in (None, "", token, f"Basic {token}"):
        with pytest.raises(TokenError):
            authenticate_header(bad, SECRET, now=NOW)


def test_refresh_token_generation():
    raw, hashed = new_refresh_token()
    assert len(raw) >= 40 and len(hashed) == 64
    assert hash_refresh_token(raw) == hashed
    assert new_refresh_token()[0] != raw
