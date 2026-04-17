import pytest

from app.auth import google
from app.auth.google import (
    GoogleIdentity,
    GoogleIdTokenVerifier,
    GoogleNotConfigured,
    GoogleTokenError,
    UnconfiguredGoogleVerifier,
    build_google_verifier,
    identity_from_claims,
)
from app.config import Settings


def test_identity_from_claims():
    ident = identity_from_claims(
        {"sub": "g-1", "email": "Lan@Example.com", "name": "Lan", "email_verified": True}
    )
    assert ident == GoogleIdentity("g-1", "Lan@Example.com", "Lan", True)


def test_identity_requires_sub_and_email():
    with pytest.raises(GoogleTokenError):
        identity_from_claims({"email": "a@example.com"})
    with pytest.raises(GoogleTokenError):
        identity_from_claims({"sub": "g-1"})


def test_identity_defaults_unverified_and_no_name():
    ident = identity_from_claims({"sub": "g-1", "email": "a@example.com"})
    assert ident.email_verified is False and ident.name is None


async def test_verifier_passes_audience_and_returns_identity(monkeypatch):
    seen = {}

    def fake_verify(token, request, audience):
        seen.update(token=token, audience=audience)
        return {"sub": "g-9", "email": "a@example.com", "email_verified": True}

    monkeypatch.setattr(google.id_token, "verify_oauth2_token", fake_verify)

    ident = await GoogleIdTokenVerifier("client-id.apps.googleusercontent.com").verify("tok")

    assert seen == {"token": "tok", "audience": "client-id.apps.googleusercontent.com"}
    assert ident.sub == "g-9"


async def test_verifier_wraps_invalid_token_errors(monkeypatch):
    def fake_verify(token, request, audience):
        raise ValueError("Token expired")

    monkeypatch.setattr(google.id_token, "verify_oauth2_token", fake_verify)
    with pytest.raises(GoogleTokenError, match="expired"):
        await GoogleIdTokenVerifier("cid").verify("tok")


async def test_unconfigured_verifier_raises():
    with pytest.raises(GoogleNotConfigured):
        await UnconfiguredGoogleVerifier().verify("tok")


def test_build_google_verifier(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert isinstance(build_google_verifier(Settings()), UnconfiguredGoogleVerifier)
    monkeypatch.setenv("GOOGLE_WEB_CLIENT_ID", "cid")
    assert isinstance(build_google_verifier(Settings()), GoogleIdTokenVerifier)
