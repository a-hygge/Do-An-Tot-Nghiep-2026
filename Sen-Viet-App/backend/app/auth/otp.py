import hashlib
import hmac
import math
import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EmailOtp


class OtpError(Exception):
    def __init__(self, code: str, retry_after: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(secret: str, user_id: uuid.UUID, purpose: str, code: str) -> str:
    """HMAC-SHA256 với khoá suy ra từ JWT_SECRET; gắn với người dùng và mục đích."""
    key = hmac.new(secret.encode(), b"otp-key", hashlib.sha256).digest()
    return hmac.new(key, f"{user_id}:{purpose}:{code}".encode(), hashlib.sha256).hexdigest()


async def issue_otp(
    session: AsyncSession,
    user_id: uuid.UUID,
    purpose: str,
    secret: str,
    now: datetime,
    ttl_s: int,
    cooldown_s: int,
) -> str:
    """Tạo mã mới (vô hiệu mã cũ cùng mục đích). Người gọi chịu trách nhiệm commit."""
    last = (
        await session.execute(
            select(EmailOtp.created_at)
            .where(EmailOtp.user_id == user_id, EmailOtp.purpose == purpose)
            .order_by(EmailOtp.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if last is not None:
        elapsed = (now - last).total_seconds()
        if elapsed < cooldown_s:
            raise OtpError("rate_limited", retry_after=math.ceil(cooldown_s - elapsed))
    await session.execute(
        update(EmailOtp)
        .where(EmailOtp.user_id == user_id, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
        .values(consumed_at=now)
    )
    code = generate_code()
    session.add(
        EmailOtp(
            user_id=user_id,
            purpose=purpose,
            code_hash=hash_code(secret, user_id, purpose, code),
            expires_at=now + timedelta(seconds=ttl_s),
            created_at=now,
        )
    )
    await session.flush()
    return code


async def verify_otp(
    session: AsyncSession,
    user_id: uuid.UUID,
    purpose: str,
    code: str,
    secret: str,
    now: datetime,
    max_attempts: int,
) -> None:
    """Đánh dấu mã đã dùng nếu đúng (người gọi commit). Lần nhập sai được commit ngay để đếm."""
    otp = (
        await session.execute(
            select(EmailOtp)
            .where(EmailOtp.user_id == user_id, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
            .order_by(EmailOtp.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if otp is None:
        raise OtpError("otp_invalid")
    if otp.attempts >= max_attempts:
        raise OtpError("otp_too_many_attempts")
    if otp.expires_at <= now:
        raise OtpError("otp_expired")
    if not hmac.compare_digest(otp.code_hash, hash_code(secret, user_id, purpose, code)):
        otp.attempts += 1
        await session.commit()
        raise OtpError("otp_invalid")
    otp.consumed_at = now
