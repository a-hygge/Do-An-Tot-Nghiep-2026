from app.auth.errors import AuthError


def test_error_table_maps_status_and_message():
    err = AuthError("email_taken")
    assert (err.code, err.status) == ("email_taken", 409)
    assert "đã được đăng ký" in err.message


def test_rate_limited_message_includes_retry_after():
    err = AuthError("rate_limited", retry_after=42)
    assert err.status == 429 and err.retry_after == 42 and "42" in err.message


def test_not_found_error():
    err = AuthError("not_found")
    assert (err.code, err.status) == ("not_found", 404)
    assert "Không tìm thấy" in err.message
