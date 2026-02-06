import html as html_lib
from typing import Protocol

import httpx

from app.config import Settings
from app.logs import log_event

_SUBJECT_LABEL = {"verify_email": "xác nhận", "reset_password": "đặt lại mật khẩu"}
_BODY_LABEL = {"verify_email": "xác nhận email", "reset_password": "đặt lại mật khẩu"}


class MailError(Exception):
    pass


class Mailer(Protocol):
    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None: ...


def render_otp_email(
    code: str, display_name: str, purpose: str, ttl_minutes: int = 10
) -> tuple[str, str, str]:
    """Trả về (tiêu đề, html, văn bản thuần)."""
    subject = f"Mã {_SUBJECT_LABEL[purpose]} VietCuE Voicebot: {code}"
    action = _BODY_LABEL[purpose]
    text = (
        f"Xin chào {display_name},\n\n"
        f"Mã {action} của bạn là: {code}\n"
        f"Mã có hiệu lực trong {ttl_minutes} phút. Nếu bạn không yêu cầu, hãy bỏ qua email này.\n\n"
        "VietCuE Voicebot"
    )
    name = html_lib.escape(display_name)
    html = (
        '<div style="font-family:Arial,sans-serif;max-width:480px;margin:auto">'
        f"<p>Xin chào {name},</p>"
        f"<p>Mã {action} của bạn là:</p>"
        f'<p style="font-size:32px;letter-spacing:6px;font-weight:bold">{code}</p>'
        f"<p>Mã có hiệu lực trong {ttl_minutes} phút. Nếu bạn không yêu cầu, hãy bỏ qua email này.</p>"
        "<p>VietCuE Voicebot</p></div>"
    )
    return subject, html, text


class ConsoleMailer:
    """Chỉ dùng khi phát triển và test: in mã OTP ra log, không gửi email thật."""

    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None:
        log_event("otp_console", to=to_email, purpose=purpose, code=code)


class ResendMailer:
    URL = "https://api.resend.com/emails"

    def __init__(
        self, api_key: str, mail_from: str, client: httpx.AsyncClient | None = None, ttl_minutes: int = 10
    ) -> None:
        self._api_key = api_key
        self._from = mail_from
        self._client = client or httpx.AsyncClient()
        self._ttl_minutes = ttl_minutes

    async def send_otp(self, to_email: str, display_name: str, code: str, purpose: str) -> None:
        subject, html, text = render_otp_email(code, display_name, purpose, self._ttl_minutes)
        try:
            response = await self._client.post(
                self.URL,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"from": self._from, "to": [to_email], "subject": subject, "html": html, "text": text},
                timeout=10.0,
            )
        except httpx.HTTPError as exc:
            raise MailError(f"transport error: {exc}") from exc
        if response.status_code >= 300:
            raise MailError(f"resend returned {response.status_code}: {response.text[:200]}")


def build_mailer(settings: Settings) -> Mailer:
    if settings.mailer == "resend":
        return ResendMailer(settings.resend_api_key, settings.mail_from, ttl_minutes=settings.otp_ttl_s // 60)
    return ConsoleMailer()
