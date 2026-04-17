import json
import logging

import httpx
import pytest

from app.auth.mailer import ConsoleMailer, MailError, ResendMailer, build_mailer, render_otp_email
from app.config import Settings


def test_render_verify_email_puts_code_in_subject():
    subject, html, text = render_otp_email("123456", "Lan", "verify_email", ttl_minutes=10)
    assert subject == "Mã xác nhận VietCuE Voicebot: 123456"
    assert "123456" in html and "123456" in text
    assert "10 phút" in text and "Lan" in text


def test_render_reset_password_subject():
    subject, _, _ = render_otp_email("654321", "Lan", "reset_password")
    assert subject == "Mã đặt lại mật khẩu VietCuE Voicebot: 654321"


def test_render_escapes_display_name_in_html():
    _, html, _ = render_otp_email("123456", "<script>x</script>", "verify_email")
    assert "<script>" not in html and "&lt;script&gt;" in html


async def test_console_mailer_logs_code(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    await ConsoleMailer().send_otp("lan@example.com", "Lan", "123456", "verify_email")
    record = json.loads(caplog.records[-1].getMessage())
    assert record["event"] == "otp_console" and record["code"] == "123456" and record["to"] == "lan@example.com"


def make_resend(handler) -> ResendMailer:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ResendMailer("re_key", "VietCuE <noreply@sonktx.io.vn>", client=client)


async def test_resend_mailer_posts_expected_request():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "abc"})

    await make_resend(handler).send_otp("lan@example.com", "Lan", "123456", "verify_email")

    assert seen["url"] == "https://api.resend.com/emails"
    assert seen["auth"] == "Bearer re_key"
    assert seen["body"]["from"] == "VietCuE <noreply@sonktx.io.vn>"
    assert seen["body"]["to"] == ["lan@example.com"]
    assert "123456" in seen["body"]["subject"] and "123456" in seen["body"]["text"]


async def test_resend_mailer_raises_on_http_error():
    mailer = make_resend(lambda request: httpx.Response(422, json={"message": "bad"}))
    with pytest.raises(MailError, match="422"):
        await mailer.send_otp("lan@example.com", "Lan", "123456", "verify_email")


async def test_resend_mailer_raises_on_transport_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(MailError):
        await make_resend(handler).send_otp("lan@example.com", "Lan", "123456", "verify_email")


def test_build_mailer_picks_implementation(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert isinstance(build_mailer(Settings()), ConsoleMailer)
    monkeypatch.setenv("MAILER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_key")
    assert isinstance(build_mailer(Settings()), ResendMailer)
