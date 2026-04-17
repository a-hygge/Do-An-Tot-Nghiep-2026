import uuid

import pytest
from sqlalchemy import select

from app.auth.errors import AuthError
from app.auth.google import GoogleIdentity, GoogleNotConfigured, GoogleTokenError
from app.auth.service import AuthService
from app.auth.tokens import decode_access_token
from app.models import User
from tests.fakes import FakeGoogle, FakeMailer
from tests.helpers import Clock, make_settings

EMAIL = "lan@example.com"
PASSWORD = "mat-khau-1"
IP = "1.1.1.1"


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture
def google():
    return FakeGoogle(GoogleIdentity("g-1", EMAIL, "Lan Google", True))


def build(session_factory, mailer, google, clock, **overrides) -> AuthService:
    return AuthService(make_settings(**overrides), session_factory, mailer, google, clock=clock)


@pytest.fixture
def service(session_factory, mailer, google, clock):
    return build(session_factory, mailer, google, clock)


async def error_of(coro) -> AuthError:
    with pytest.raises(AuthError) as exc:
        await coro
    return exc.value


async def register_and_verify(service, mailer, email=EMAIL) -> dict:
    await service.register(email, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)
    return await service.verify_email(email, mailer.last_code)


async def get_user(session_factory, email=EMAIL) -> User:
    async with session_factory() as s:
        return (await s.execute(select(User).where(User.email == email))).scalar_one()


# ---------- đăng ký và xác nhận email ----------


async def test_register_then_verify_logs_user_in(service, mailer, session_factory, clock):
    await service.register(" Lan@Example.com ", PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)
    assert mailer.sent[0]["to"] == EMAIL and mailer.sent[0]["purpose"] == "verify_email"
    assert len(mailer.last_code) == 6

    payload = await service.verify_email(EMAIL, mailer.last_code)

    assert payload["user"]["email"] == EMAIL and payload["user"]["display_name"] == "Lan"
    assert payload["user"]["birth_year"] == 2000
    assert payload["user"]["gender"] == "female"
    assert payload["user"]["profile_complete"] is True
    assert payload["expires_in"] == 900 and payload["refresh_token"]
    claims = decode_access_token(payload["access_token"], make_settings().jwt_secret, now=clock.now)
    assert str(claims.user_id) == payload["user"]["id"]
    user = await get_user(session_factory)
    assert user.email_verified_at is not None and user.password_hash != PASSWORD
    assert user.birth_year == 2000 and user.gender == "female"


async def test_verify_with_wrong_code(service, mailer):
    await service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)
    wrong = "000000" if mailer.last_code != "000000" else "111111"
    err = await error_of(service.verify_email(EMAIL, wrong))
    assert (err.code, err.status) == ("otp_invalid", 400)


async def test_verify_unknown_email_is_invalid_otp(service):
    assert (await error_of(service.verify_email("nobody@example.com", "123456"))).code == "otp_invalid"


async def test_register_validates_input(service):
    assert (await error_of(service.register(EMAIL, "ngan", "Lan", birth_year=2000, gender="female", ip=IP))).code == "weak_password"
    assert (await error_of(service.register(EMAIL, PASSWORD, "   ", birth_year=2000, gender="female", ip=IP))).code == "invalid_request"
    assert (await error_of(service.register(EMAIL, PASSWORD, "x" * 61, birth_year=2000, gender="female", ip=IP))).code == "invalid_request"
    assert (await error_of(service.register(EMAIL, PASSWORD, "Lan", birth_year=1929, gender="female", ip=IP))).code == "invalid_request"
    assert (await error_of(service.register(EMAIL, PASSWORD, "Lan", birth_year=2022, gender="female", ip=IP))).code == "invalid_request"
    assert (await error_of(service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="khac", ip=IP))).code == "invalid_request"


async def test_register_existing_verified_email_conflicts(service, mailer):
    await register_and_verify(service, mailer)
    err = await error_of(service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip="2.2.2.2"))
    assert (err.code, err.status) == ("email_taken", 409)


async def test_register_unverified_again_replaces_password_and_old_code(service, mailer, clock):
    await service.register(EMAIL, "mat-khau-cu-1", "Lan", birth_year=2000, gender="female", ip=IP)
    old = mailer.last_code
    clock.advance(61)
    await service.register(EMAIL, "mat-khau-moi-1", "Lan Moi", birth_year=1985, gender="male", ip=IP)
    new = mailer.last_code
    assert len(mailer.sent) == 2
    if old != new:
        assert (await error_of(service.verify_email(EMAIL, old))).code == "otp_invalid"
    payload = await service.verify_email(EMAIL, new)
    assert payload["user"]["display_name"] == "Lan Moi"
    assert payload["user"]["birth_year"] == 1985
    assert payload["user"]["gender"] == "male"
    assert payload["user"]["profile_complete"] is True
    assert (await error_of(service.login(EMAIL, "mat-khau-cu-1", ip=IP))).code == "invalid_credentials"
    await service.login(EMAIL, "mat-khau-moi-1", ip=IP)


async def test_register_twice_quickly_hits_cooldown(service):
    await service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)
    err = await error_of(service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP))
    assert err.code == "rate_limited" and 0 < err.retry_after <= 60


async def test_mail_failure_keeps_account_and_allows_resend(service, mailer, clock, session_factory):
    mailer.fail = True
    err = await error_of(service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP))
    assert (err.code, err.status) == ("mail_send_failed", 502)
    assert (await get_user(session_factory)).email == EMAIL
    mailer.fail = False
    clock.advance(61)
    await service.resend_otp(EMAIL, "verify_email", ip=IP)
    await service.verify_email(EMAIL, mailer.last_code)


async def test_mail_quota_per_ip(session_factory, mailer, google, clock):
    service = build(session_factory, mailer, google, clock, mail_send_limit=2)
    await service.register("a@example.com", PASSWORD, "A", birth_year=2000, gender="female", ip="7.7.7.7")
    await service.register("b@example.com", PASSWORD, "B", birth_year=2000, gender="female", ip="7.7.7.7")
    err = await error_of(service.register("c@example.com", PASSWORD, "C", birth_year=2000, gender="female", ip="7.7.7.7"))
    assert err.code == "rate_limited"
    await service.register("c@example.com", PASSWORD, "C", birth_year=2000, gender="female", ip="8.8.8.8")


async def test_resend_otp_cooldown_and_silent_for_unknown(service, mailer, clock):
    await service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)
    err = await error_of(service.resend_otp(EMAIL, "verify_email", ip=IP))
    assert err.code == "rate_limited" and 0 < err.retry_after <= 60
    clock.advance(61)
    await service.resend_otp(EMAIL, "verify_email", ip=IP)
    assert len(mailer.sent) == 2
    await service.resend_otp("nobody@example.com", "verify_email", ip=IP)  # không lỗi, không gửi
    assert len(mailer.sent) == 2


# ---------- đăng nhập ----------


async def test_login_success_and_failures(service, mailer):
    await register_and_verify(service, mailer)
    payload = await service.login(EMAIL, PASSWORD, ip=IP)
    assert payload["refresh_token"] and payload["user"]["email"] == EMAIL
    for email, password in ((EMAIL, "sai-mat-khau"), ("nobody@example.com", PASSWORD)):
        err = await error_of(service.login(email, password, ip=IP))
        assert (err.code, err.status) == ("invalid_credentials", 401)


async def test_login_blocks_after_repeated_failures(session_factory, mailer, google, clock):
    service = build(session_factory, mailer, google, clock, login_fail_limit=3)
    await register_and_verify(service, mailer)
    for _ in range(3):
        assert (await error_of(service.login(EMAIL, "sai-mat-khau", ip="4.4.4.4"))).code == "invalid_credentials"
    err = await error_of(service.login(EMAIL, PASSWORD, ip="4.4.4.4"))  # đúng mật khẩu nhưng đang bị chặn
    assert err.code == "rate_limited" and err.retry_after > 0
    await service.login(EMAIL, PASSWORD, ip="5.5.5.5")  # IP khác không bị chặn


async def test_login_unverified_sends_new_otp_and_returns_403(service, mailer, clock):
    await service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)
    clock.advance(61)
    err = await error_of(service.login(EMAIL, PASSWORD, ip=IP))
    assert (err.code, err.status) == ("email_not_verified", 403)
    assert len(mailer.sent) == 2
    await service.verify_email(EMAIL, mailer.last_code)


async def test_login_for_google_only_account_fails_with_password(service, session_factory):
    await service.google_login("tok")
    err = await error_of(service.login(EMAIL, PASSWORD, ip=IP))
    assert err.code == "invalid_credentials"


# ---------- refresh và đăng xuất ----------


async def test_refresh_rotates_token(service, mailer):
    first = await register_and_verify(service, mailer)
    second = await service.refresh(first["refresh_token"])
    assert second["refresh_token"] != first["refresh_token"] and second["access_token"]
    await service.refresh(second["refresh_token"])


async def test_reusing_rotated_refresh_token_revokes_everything(service, mailer):
    first = await register_and_verify(service, mailer)
    second = await service.refresh(first["refresh_token"])
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"
    assert (await error_of(service.refresh(second["refresh_token"]))).code == "invalid_token"


async def test_refresh_rejects_unknown_and_expired(service, mailer, clock):
    assert (await error_of(service.refresh("khong-ton-tai"))).code == "invalid_token"
    first = await register_and_verify(service, mailer)
    clock.advance(31 * 24 * 3600)
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"


async def test_logout_revokes_refresh_token(service, mailer):
    first = await register_and_verify(service, mailer)
    await service.logout(first["refresh_token"])
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"
    await service.logout(first["refresh_token"])  # lặp lại không lỗi
    await service.logout("khong-ton-tai")


# ---------- quên và đặt lại mật khẩu ----------


async def test_forgot_password_is_silent_for_unknown_and_unverified(service, mailer):
    await service.forgot_password("nobody@example.com", ip=IP)
    assert mailer.sent == []
    await service.register(EMAIL, PASSWORD, "Lan", birth_year=2000, gender="female", ip=IP)  # chưa xác minh
    mailer.sent.clear()
    await service.forgot_password(EMAIL, ip=IP)
    assert mailer.sent == []


async def test_reset_password_flow(service, mailer, clock):
    first = await register_and_verify(service, mailer)
    clock.advance(61)
    await service.forgot_password(EMAIL, ip=IP)
    assert mailer.sent[-1]["purpose"] == "reset_password"

    await service.reset_password(EMAIL, mailer.last_code, "mat-khau-moi-1")

    assert (await error_of(service.login(EMAIL, PASSWORD, ip=IP))).code == "invalid_credentials"
    await service.login(EMAIL, "mat-khau-moi-1", ip=IP)
    assert (await error_of(service.refresh(first["refresh_token"]))).code == "invalid_token"


async def test_reset_password_rejects_wrong_code_and_weak_password(service, mailer, clock):
    await register_and_verify(service, mailer)
    clock.advance(61)
    await service.forgot_password(EMAIL, ip=IP)
    code = mailer.last_code
    wrong = "000000" if code != "000000" else "111111"
    assert (await error_of(service.reset_password(EMAIL, wrong, "mat-khau-moi-1"))).code == "otp_invalid"
    assert (await error_of(service.reset_password(EMAIL, code, "ngan"))).code == "weak_password"
    await service.reset_password(EMAIL, code, "mat-khau-moi-1")


# ---------- Google ----------


async def test_google_creates_verified_user(service, session_factory):
    payload = await service.google_login("tok")
    assert payload["user"]["email"] == EMAIL and payload["user"]["display_name"] == "Lan Google"
    user = await get_user(session_factory)
    assert user.google_sub == "g-1" and user.password_hash is None and user.email_verified_at is not None
    again = await service.google_login("tok")
    assert again["user"]["id"] == payload["user"]["id"]


async def test_google_links_existing_verified_account(service, mailer, session_factory):
    registered = await register_and_verify(service, mailer)
    payload = await service.google_login("tok")
    assert payload["user"]["id"] == registered["user"]["id"]
    user = await get_user(session_factory)
    assert user.google_sub == "g-1" and user.password_hash is not None


async def test_google_link_clears_password_of_unverified_account(service, session_factory):
    await service.register(EMAIL, "mat-khau-ke-tan-cong", "Attacker", birth_year=2000, gender="female", ip=IP)  # đăng ký trước bằng email của nạn nhân
    await service.google_login("tok")
    user = await get_user(session_factory)
    assert user.password_hash is None and user.email_verified_at is not None and user.google_sub == "g-1"
    err = await error_of(service.login(EMAIL, "mat-khau-ke-tan-cong", ip=IP))
    assert err.code == "invalid_credentials"


async def test_google_rejects_bad_tokens(service, google):
    google.identity = GoogleIdentity("g-2", "x@example.com", None, False)
    assert (await error_of(service.google_login("tok"))).code == "google_token_invalid"
    google.error = GoogleTokenError("bad")
    assert (await error_of(service.google_login("tok"))).code == "google_token_invalid"
    google.error = GoogleNotConfigured()
    err = await error_of(service.google_login("tok"))
    assert (err.code, err.status) == ("service_unavailable", 503)


# ---------- hồ sơ ----------


async def test_get_user(service, mailer):
    payload = await register_and_verify(service, mailer)
    user = await service.get_user(uuid.UUID(payload["user"]["id"]))
    assert user == {
        "id": payload["user"]["id"],
        "email": EMAIL,
        "display_name": "Lan",
        "birth_year": 2000,
        "gender": "female",
        "profile_complete": True,
    }
    assert (await error_of(service.get_user(uuid.uuid4()))).code == "invalid_token"


async def test_update_profile(service, mailer):
    payload = await register_and_verify(service, mailer)
    user_id = uuid.UUID(payload["user"]["id"])
    updated = await service.update_profile(user_id, 1975, "male")
    assert updated["birth_year"] == 1975 and updated["gender"] == "male" and updated["profile_complete"] is True
    assert (await service.get_user(user_id))["birth_year"] == 1975
    assert (await error_of(service.update_profile(user_id, 1920, "male"))).code == "invalid_request"
    assert (await error_of(service.update_profile(user_id, 2000, "x"))).code == "invalid_request"
    assert (await error_of(service.update_profile(uuid.uuid4(), 2000, "male"))).code == "invalid_token"
