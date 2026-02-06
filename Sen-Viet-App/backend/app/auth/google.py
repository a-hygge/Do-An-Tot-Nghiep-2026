import asyncio
from dataclasses import dataclass
from typing import Protocol

from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import Settings


class GoogleTokenError(Exception):
    pass


class GoogleNotConfigured(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str | None
    email_verified: bool


class GoogleVerifier(Protocol):
    async def verify(self, token: str) -> GoogleIdentity: ...


def identity_from_claims(claims: dict) -> GoogleIdentity:
    sub, email = claims.get("sub"), claims.get("email")
    if not sub or not email:
        raise GoogleTokenError("missing sub or email claim")
    return GoogleIdentity(
        sub=str(sub),
        email=str(email),
        name=claims.get("name"),
        email_verified=bool(claims.get("email_verified")),
    )


class GoogleIdTokenVerifier:
    """Kiểm tra chữ ký, iss, exp và aud của ID token bằng chứng chỉ công khai của Google."""

    def __init__(self, client_id: str) -> None:
        self._client_id = client_id

    async def verify(self, token: str) -> GoogleIdentity:
        try:
            claims = await asyncio.to_thread(
                id_token.verify_oauth2_token, token, google_requests.Request(), self._client_id
            )
        except (ValueError, GoogleAuthError) as exc:
            raise GoogleTokenError(str(exc)) from exc
        return identity_from_claims(claims)


class UnconfiguredGoogleVerifier:
    async def verify(self, token: str) -> GoogleIdentity:
        raise GoogleNotConfigured("GOOGLE_WEB_CLIENT_ID is not set")


def build_google_verifier(settings: Settings) -> GoogleVerifier:
    if settings.google_web_client_id:
        return GoogleIdTokenVerifier(settings.google_web_client_id)
    return UnconfiguredGoogleVerifier()
