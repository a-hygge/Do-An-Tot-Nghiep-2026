import asyncio
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.addressing import GENDERS, valid_birth_year
from app.auth.errors import AuthError
from app.auth.google import GoogleNotConfigured, GoogleTokenError, GoogleVerifier
from app.auth.mailer import MailError, Mailer
from app.auth.otp import OtpError, issue_otp, verify_otp
from app.auth.passwords import burn_hash, hash_password, verify_password
from app.auth.ratelimit import SlidingWindowLimiter
from app.auth.tokens import create_access_token, hash_refresh_token, new_refresh_token
from app.config import Settings
from app.logs import log_event
from app.models import RefreshToken, User

MIN_PASSWORD_LENGTH = 8
MAX_NAME_LENGTH = 60
PURPOSES = ("verify_email", "reset_password")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _user_payload(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "birth_year": user.birth_year,
        "gender": user.gender,
        "profile_complete": user.birth_year is not None and user.gender is not None,
    }


class AuthService:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        mailer: Mailer,
        google: GoogleVerifier,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._s = settings
        self._sf = session_factory
        self._mailer = mailer
        self._google = google
        self._clock = clock
        self._login_limiter = SlidingWindowLimiter(settings.login_fail_limit, settings.login_fail_window_s)
        self._mail_limiter = SlidingWindowLimiter(settings.mail_send_limit, settings.mail_send_window_s)

    # ---------- đăng ký, xác nhận email ----------

    async def register(
        self, email: str, password: str, display_name: str, birth_year: int, gender: str, ip: str
    ) -> None:
        email = email.strip().lower()
        name = display_name.strip()
        if not 1 <= len(name) <= MAX_NAME_LENGTH:
            raise AuthError("invalid_request")
        self._check_profile(birth_year, gender)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise AuthError("weak_password")
        self._consume_mail_quota(ip)
        password_hash = await asyncio.to_thread(hash_password, password)
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is not None and user.email_verified_at is not None:
                raise AuthError("email_taken")
            if user is None:
                user = User(
                    email=email,
                    display_name=name,
                    password_hash=password_hash,
                    birth_year=birth_year,
                    gender=gender,
                )
                session.add(user)
                await session.flush()
            else:
                user.password_hash = password_hash
                user.display_name = name
                user.birth_year = birth_year
                user.gender = gender
            code = await self._issue_otp(session, user.id, "verify_email", now)
            await session.commit()
        await self._send(email, name, code, "verify_email")

    async def verify_email(self, email: str, code: str) -> dict:
        email = email.strip().lower()
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None:
                raise AuthError("otp_invalid")
            await self._verify_otp(session, user.id, "verify_email", code, now)
            if user.email_verified_at is None:
                user.email_verified_at = now
            payload, _ = await self._issue_tokens(session, user, now)
            await session.commit()
        return payload

    async def resend_otp(self, email: str, purpose: str, ip: str) -> None:
        if purpose not in PURPOSES:
            raise AuthError("invalid_request")
        email = email.strip().lower()
        self._consume_mail_quota(ip)
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None:
                return
            verified = user.email_verified_at is not None
            if (purpose == "verify_email") == verified:  # không còn gì để xác nhận / chưa thể đặt lại
                return
            code = await self._issue_otp(session, user.id, purpose, now)
            await session.commit()
            name = user.display_name
        await self._send(email, name, code, purpose)

    # ---------- đăng nhập, token ----------

    async def login(self, email: str, password: str, ip: str) -> dict:
        email = email.strip().lower()
        key = f"{ip}|{email}"
        retry_after = self._login_limiter.retry_after(key)
        if retry_after:
            raise AuthError("rate_limited", retry_after)
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is not None and user.password_hash:
                ok = await asyncio.to_thread(verify_password, user.password_hash, password)
            else:
                await asyncio.to_thread(burn_hash, password)
                ok = False
            if not ok or user is None:
                self._login_limiter.add(key)
                raise AuthError("invalid_credentials")
            now = self._clock()
            if user.email_verified_at is None:
                try:
                    code = await self._issue_otp(session, user.id, "verify_email", now)
                except AuthError:  # đang trong thời gian chờ gửi lại: giữ mã cũ
                    code = None
                if code is not None:
                    await session.commit()
                    await self._send(email, user.display_name, code, "verify_email", swallow=True)
                raise AuthError("email_not_verified")
            self._login_limiter.clear(key)
            payload, _ = await self._issue_tokens(session, user, now)
            await session.commit()
        return payload

    async def refresh(self, refresh_token: str) -> dict:
        now = self._clock()
        async with self._sf() as session:
            token = (
                await session.execute(
                    select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token))
                )
            ).scalar_one_or_none()
            if token is None:
                raise AuthError("invalid_token")
            if token.revoked_at is not None:
                # Token đã xoay vòng bị dùng lại: coi như bị lộ, thu hồi mọi phiên của người này.
                await session.execute(
                    update(RefreshToken)
                    .where(RefreshToken.user_id == token.user_id, RefreshToken.revoked_at.is_(None))
                    .values(revoked_at=now)
                )
                await session.commit()
                log_event("refresh_reuse_detected", user_id=str(token.user_id))
                raise AuthError("invalid_token")
            if token.expires_at <= now:
                raise AuthError("invalid_token")
            user = await session.get(User, token.user_id)
            if user is None:
                raise AuthError("invalid_token")
            payload, new_token = await self._issue_tokens(session, user, now)
            token.revoked_at = now
            token.replaced_by = new_token.id
            await session.commit()
        return payload

    async def logout(self, refresh_token: str) -> None:
        now = self._clock()
        async with self._sf() as session:
            token = (
                await session.execute(
                    select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token))
                )
            ).scalar_one_or_none()
            if token is not None and token.revoked_at is None:
                token.revoked_at = now
                await session.commit()

    # ---------- quên mật khẩu ----------

    async def forgot_password(self, email: str, ip: str) -> None:
        email = email.strip().lower()
        self._consume_mail_quota(ip)
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None or user.email_verified_at is None:
                return
            try:
                code = await self._issue_otp(session, user.id, "reset_password", now)
            except AuthError:
                return
            await session.commit()
            name = user.display_name
        await self._send(email, name, code, "reset_password", swallow=True)

    async def reset_password(self, email: str, code: str, new_password: str) -> None:
        email = email.strip().lower()
        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise AuthError("weak_password")
        now = self._clock()
        async with self._sf() as session:
            user = await self._user_by_email(session, email)
            if user is None:
                raise AuthError("otp_invalid")
            await self._verify_otp(session, user.id, "reset_password", code, now)
            user.password_hash = await asyncio.to_thread(hash_password, new_password)
            await session.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            await session.commit()

    # ---------- Google ----------

    async def google_login(self, id_token: str) -> dict:
        try:
            identity = await self._google.verify(id_token)
        except GoogleNotConfigured as exc:
            raise AuthError("service_unavailable") from exc
        except GoogleTokenError as exc:
            raise AuthError("google_token_invalid") from exc
        if not identity.email_verified:
            raise AuthError("google_token_invalid")
        email = identity.email.strip().lower()
        now = self._clock()
        async with self._sf() as session:
            user = (await session.execute(select(User).where(User.google_sub == identity.sub))).scalar_one_or_none()
            if user is None:
                user = await self._user_by_email(session, email)
                if user is not None:
                    if user.google_sub and user.google_sub != identity.sub:
                        raise AuthError("google_token_invalid")
                    user.google_sub = identity.sub
                    if user.email_verified_at is None:
                        # Chống chiếm tài khoản: người đăng ký trước bằng email này chưa chứng minh sở hữu,
                        # nên bỏ mật khẩu họ đã đặt.
                        user.email_verified_at = now
                        user.password_hash = None
                else:
                    name = (identity.name or email.split("@")[0]).strip()[:MAX_NAME_LENGTH] or "Người dùng"
                    user = User(email=email, display_name=name, google_sub=identity.sub, email_verified_at=now)
                    session.add(user)
                    await session.flush()
            payload, _ = await self._issue_tokens(session, user, now)
            await session.commit()
        return payload

    # ---------- hồ sơ ----------

    def _check_profile(self, birth_year: int, gender: str) -> None:
        if gender not in GENDERS or not valid_birth_year(birth_year, self._clock().year):
            raise AuthError("invalid_request")

    async def get_user(self, user_id: uuid.UUID) -> dict:
        async with self._sf() as session:
            user = await session.get(User, user_id)
            if user is None:
                raise AuthError("invalid_token")
            return _user_payload(user)

    async def update_profile(self, user_id: uuid.UUID, birth_year: int, gender: str) -> dict:
        self._check_profile(birth_year, gender)
        async with self._sf() as session:
            user = await session.get(User, user_id)
            if user is None:
                raise AuthError("invalid_token")
            user.birth_year = birth_year
            user.gender = gender
            await session.commit()
            return _user_payload(user)

    # ---------- nội bộ ----------

    def _consume_mail_quota(self, ip: str) -> None:
        retry_after = self._mail_limiter.retry_after(ip)
        if retry_after:
            raise AuthError("rate_limited", retry_after)
        self._mail_limiter.add(ip)

    @staticmethod
    async def _user_by_email(session: AsyncSession, email: str) -> User | None:
        return (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()

    async def _issue_otp(self, session: AsyncSession, user_id: uuid.UUID, purpose: str, now: datetime) -> str:
        try:
            return await issue_otp(
                session,
                user_id,
                purpose,
                self._s.jwt_secret,
                now,
                self._s.otp_ttl_s,
                self._s.otp_resend_cooldown_s,
            )
        except OtpError as exc:
            raise AuthError(exc.code, exc.retry_after) from exc

    async def _verify_otp(
        self, session: AsyncSession, user_id: uuid.UUID, purpose: str, code: str, now: datetime
    ) -> None:
        try:
            await verify_otp(
                session, user_id, purpose, code.strip(), self._s.jwt_secret, now, self._s.otp_max_attempts
            )
        except OtpError as exc:
            raise AuthError(exc.code, exc.retry_after) from exc

    async def _issue_tokens(self, session: AsyncSession, user: User, now: datetime) -> tuple[dict, RefreshToken]:
        raw, hashed = new_refresh_token()
        token = RefreshToken(
            user_id=user.id,
            token_hash=hashed,
            expires_at=now + timedelta(days=self._s.refresh_token_ttl_days),
            created_at=now,
        )
        session.add(token)
        await session.flush()
        access = create_access_token(user.id, user.display_name, self._s.jwt_secret, self._s.access_token_ttl_s, now)
        payload = {
            "access_token": access,
            "refresh_token": raw,
            "expires_in": self._s.access_token_ttl_s,
            "user": _user_payload(user),
        }
        return payload, token

    async def _send(self, email: str, name: str, code: str, purpose: str, swallow: bool = False) -> None:
        try:
            await self._mailer.send_otp(email, name, code, purpose)
        except MailError as exc:
            log_event("mail_failed", purpose=purpose, error=str(exc))
            if not swallow:
                raise AuthError("mail_send_failed") from exc
