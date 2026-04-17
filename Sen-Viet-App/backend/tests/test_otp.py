from datetime import timedelta

import pytest

from app.auth.otp import OtpError, generate_code, hash_code, issue_otp, verify_otp
from tests.helpers import START, create_user

SECRET = "test-secret-test-secret-test-secret-123456"
TTL, COOLDOWN, MAX_ATTEMPTS = 600, 60, 5


async def issue(session_factory, user, now=START, purpose="verify_email") -> str:
    async with session_factory() as s:
        code = await issue_otp(s, user.id, purpose, SECRET, now, TTL, COOLDOWN)
        await s.commit()
        return code


async def verify(session_factory, user, code, now=START, purpose="verify_email") -> None:
    async with session_factory() as s:
        await verify_otp(s, user.id, purpose, code, SECRET, now, MAX_ATTEMPTS)
        await s.commit()


async def expect_error(session_factory, user, code, expected, now=START) -> OtpError:
    with pytest.raises(OtpError) as exc:
        await verify(session_factory, user, code, now)
    assert exc.value.code == expected
    return exc.value


def wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def test_generated_code_is_six_digits():
    for _ in range(50):
        code = generate_code()
        assert len(code) == 6 and code.isdigit()


def test_hash_depends_on_user_purpose_and_code():
    import uuid

    user = uuid.uuid4()
    base = hash_code(SECRET, user, "verify_email", "123456")
    assert base == hash_code(SECRET, user, "verify_email", "123456")
    assert base != hash_code(SECRET, user, "reset_password", "123456")
    assert base != hash_code(SECRET, user, "verify_email", "654321")
    assert base != hash_code(SECRET, uuid.uuid4(), "verify_email", "123456")


async def test_issue_then_verify_succeeds_once(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    await verify(session_factory, user, code)
    await expect_error(session_factory, user, code, "otp_invalid")  # đã dùng


async def test_wrong_code_is_invalid(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    await expect_error(session_factory, user, wrong(code), "otp_invalid")
    await verify(session_factory, user, code)  # mã đúng vẫn dùng được sau 1 lần sai


async def test_too_many_wrong_attempts_lock_the_code(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    for _ in range(MAX_ATTEMPTS):
        await expect_error(session_factory, user, wrong(code), "otp_invalid")
    await expect_error(session_factory, user, code, "otp_too_many_attempts")


async def test_expired_code(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user)
    await expect_error(session_factory, user, code, "otp_expired", now=START + timedelta(seconds=TTL))


async def test_no_active_code_is_invalid(session_factory):
    user = await create_user(session_factory, verified=False)
    await expect_error(session_factory, user, "123456", "otp_invalid")


async def test_cooldown_blocks_quick_resend(session_factory):
    user = await create_user(session_factory, verified=False)
    await issue(session_factory, user)
    with pytest.raises(OtpError) as exc:
        await issue(session_factory, user, now=START + timedelta(seconds=20))
    assert exc.value.code == "rate_limited" and exc.value.retry_after == 40


async def test_new_code_invalidates_old_one(session_factory):
    user = await create_user(session_factory, verified=False)
    old = await issue(session_factory, user)
    new = await issue(session_factory, user, now=START + timedelta(seconds=61))
    later = START + timedelta(seconds=62)
    if old != new:
        await expect_error(session_factory, user, old, "otp_invalid", now=later)
    await verify(session_factory, user, new, now=later)


async def test_purposes_are_separate(session_factory):
    user = await create_user(session_factory, verified=False)
    code = await issue(session_factory, user, purpose="verify_email")
    with pytest.raises(OtpError) as exc:
        await verify(session_factory, user, code, purpose="reset_password")
    assert exc.value.code == "otp_invalid"
