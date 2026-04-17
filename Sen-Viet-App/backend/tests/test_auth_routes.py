from datetime import datetime, timezone

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.auth.google import GoogleIdentity
from app.auth.service import AuthService
from app.db import make_session_factory
from app.main import create_app
from tests.fakes import FakeGoogle, FakeMailer, FakeTools
from tests.helpers import Clock, make_settings

EMAIL = "lan@example.com"
PASSWORD = "mat-khau-1"


def no_live(instruction: str):
    raise AssertionError("live session must not be created in auth tests")


def make_api(service: AuthService, settings) -> httpx.AsyncClient:
    app = create_app(settings, FakeTools(), no_live, auth_service=service)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture
async def api(session_factory, mailer):
    settings = make_settings()
    google = FakeGoogle(GoogleIdentity("g-1", EMAIL, "Lan Google", True))
    # Đồng hồ lấy giờ thật: /me kiểm tra hạn access token theo giờ thật của máy.
    service = AuthService(settings, session_factory, mailer, google, clock=Clock(datetime.now(timezone.utc)))
    async with make_api(service, settings) as client:
        yield client


async def register_and_login(api, mailer) -> dict:
    body = {
        "email": EMAIL,
        "password": PASSWORD,
        "display_name": "Lan",
        "birth_year": 2000,
        "gender": "female",
    }
    assert (await api.post("/auth/register", json=body)).status_code == 201
    response = await api.post("/auth/verify-email", json={"email": EMAIL, "code": mailer.last_code})
    assert response.status_code == 200
    return response.json()


async def test_register_verify_and_me(api, mailer):
    response = await api.post(
        "/auth/register",
        json={
            "email": EMAIL,
            "password": PASSWORD,
            "display_name": "Lan",
            "birth_year": 2000,
            "gender": "female",
        },
    )
    assert response.status_code == 201 and response.json() == {"status": "verification_required"}

    tokens = await register_and_login_after_register(api, mailer)
    assert set(tokens) == {"access_token", "refresh_token", "expires_in", "user"}

    me = await api.get("/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == EMAIL


async def register_and_login_after_register(api, mailer) -> dict:
    response = await api.post("/auth/verify-email", json={"email": EMAIL, "code": mailer.last_code})
    assert response.status_code == 200
    return response.json()


async def test_me_requires_a_valid_token(api):
    for headers in ({}, {"Authorization": "Bearer rac"}):
        response = await api.get("/me", headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "invalid_token"


async def test_error_body_shape(api):
    response = await api.post("/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "invalid_credentials", "message": "Email hoặc mật khẩu không đúng."}
    }


async def test_validation_errors_become_400(api):
    response = await api.post("/auth/login", json={"email": "khong-phai-email", "password": PASSWORD})
    assert response.status_code == 400 and response.json()["error"]["code"] == "invalid_request"
    response = await api.post("/auth/register", json={"email": EMAIL})
    assert response.status_code == 400 and response.json()["error"]["code"] == "invalid_request"


async def test_rate_limited_has_retry_after(api):
    body = {
        "email": EMAIL,
        "password": PASSWORD,
        "display_name": "Lan",
        "birth_year": 2000,
        "gender": "female",
    }
    assert (await api.post("/auth/register", json=body)).status_code == 201
    response = await api.post("/auth/register", json=body)
    assert response.status_code == 429
    error = response.json()["error"]
    assert error["code"] == "rate_limited" and 0 < error["retry_after"] <= 60
    assert response.headers["retry-after"] == str(error["retry_after"])


async def test_no_content_endpoints(api):
    unknown = {"email": "nobody@example.com"}
    assert (await api.post("/auth/forgot-password", json=unknown)).status_code == 204
    assert (await api.post("/auth/resend-otp", json={**unknown, "purpose": "verify_email"})).status_code == 204
    assert (await api.post("/auth/logout", json={"refresh_token": "khong-ton-tai"})).status_code == 204


async def test_refresh_and_logout(api, mailer):
    tokens = await register_and_login(api, mailer)
    refreshed = await api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert (await api.post("/auth/logout", json={"refresh_token": new_refresh})).status_code == 204
    again = await api.post("/auth/refresh", json={"refresh_token": new_refresh})
    assert again.status_code == 401 and again.json()["error"]["code"] == "invalid_token"


async def test_login_and_password_reset_endpoints(api, mailer):
    await register_and_login(api, mailer)
    login = await api.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert login.status_code == 200
    # forgot-password luôn trả 204, dù email có tồn tại hay không
    assert (await api.post("/auth/forgot-password", json={"email": EMAIL})).status_code == 204


async def test_google_endpoint(api):
    response = await api.post("/auth/google", json={"id_token": "x"})
    assert response.status_code == 200 and response.json()["user"]["email"] == EMAIL


async def test_database_down_returns_503(mailer):
    engine = create_async_engine("postgresql+asyncpg://u:p@127.0.0.1:1/none")
    settings = make_settings()
    service = AuthService(settings, make_session_factory(engine), mailer, FakeGoogle(), clock=Clock())
    async with make_api(service, settings) as client:
        response = await client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    await engine.dispose()
    assert response.status_code == 503 and response.json()["error"]["code"] == "service_unavailable"


async def test_register_requires_valid_profile(api, mailer):
    base = {"email": EMAIL, "password": PASSWORD, "display_name": "Lan"}
    assert (await api.post("/auth/register", json=base)).status_code == 400  # thiếu hồ sơ
    bad_year = {**base, "birth_year": 1900, "gender": "female"}
    assert (await api.post("/auth/register", json=bad_year)).status_code == 400
    this_year = datetime.now(timezone.utc).year
    too_young = {**base, "birth_year": this_year, "gender": "female"}
    assert (await api.post("/auth/register", json=too_young)).status_code == 400
    bad_gender = {**base, "birth_year": 2000, "gender": "khac"}
    assert (await api.post("/auth/register", json=bad_gender)).status_code == 400


async def test_profile_is_saved_and_returned(api, mailer):
    tokens = await register_and_login(api, mailer)  # đã đăng ký với 2000 / female
    assert tokens["user"]["birth_year"] == 2000
    assert tokens["user"]["gender"] == "female"
    assert tokens["user"]["profile_complete"] is True
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    me = (await api.get("/me", headers=headers)).json()
    assert me["birth_year"] == 2000 and me["gender"] == "female" and me["profile_complete"] is True


async def test_patch_profile(api, mailer):
    tokens = await register_and_login(api, mailer)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await api.patch("/me/profile", json={"birth_year": 1975, "gender": "male"}, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["birth_year"] == 1975 and body["gender"] == "male" and body["profile_complete"] is True
    assert (await api.get("/me", headers=headers)).json()["birth_year"] == 1975


async def test_patch_profile_rejects_bad_values_and_bad_token(api, mailer):
    tokens = await register_and_login(api, mailer)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await api.patch("/me/profile", json={"birth_year": 1800, "gender": "male"}, headers=headers)).status_code == 400
    assert (await api.patch("/me/profile", json={"birth_year": 1990, "gender": "x"}, headers=headers)).status_code == 400
    assert (await api.patch("/me/profile", json={"birth_year": 1990, "gender": "male"})).status_code == 401


async def test_google_user_has_incomplete_profile(api):
    response = await api.post("/auth/google", json={"id_token": "x"})
    assert response.status_code == 200
    user = response.json()["user"]
    assert user["birth_year"] is None and user["gender"] is None and user["profile_complete"] is False
