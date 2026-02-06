_ERRORS: dict[str, tuple[int, str]] = {
    "invalid_request": (400, "Dữ liệu không hợp lệ."),
    "weak_password": (400, "Mật khẩu phải có ít nhất 8 ký tự."),
    "otp_invalid": (400, "Mã xác nhận không đúng."),
    "otp_expired": (400, "Mã xác nhận đã hết hạn. Hãy gửi lại mã mới."),
    "invalid_credentials": (401, "Email hoặc mật khẩu không đúng."),
    "invalid_token": (401, "Phiên đăng nhập không hợp lệ. Hãy đăng nhập lại."),
    "google_token_invalid": (401, "Không xác thực được tài khoản Google."),
    "email_not_verified": (403, "Email chưa được xác nhận. Mã xác nhận mới đã được gửi tới email của bạn."),
    "email_taken": (409, "Email này đã được đăng ký."),
    "not_found": (404, "Không tìm thấy cuộc trò chuyện."),
    "rate_limited": (429, "Thao tác quá nhanh, vui lòng thử lại sau ít phút."),
    "otp_too_many_attempts": (429, "Nhập sai quá nhiều lần. Hãy gửi lại mã mới."),
    "mail_send_failed": (502, "Không gửi được email. Hãy thử gửi lại."),
    "service_unavailable": (503, "Dịch vụ tạm thời không khả dụng. Vui lòng thử lại sau."),
}


class AuthError(Exception):
    """Lỗi nghiệp vụ của API xác thực; route chuyển thành {"error": {...}}."""

    def __init__(self, code: str, retry_after: int | None = None) -> None:
        status, message = _ERRORS[code]
        if code == "rate_limited" and retry_after is not None:
            message = f"Thao tác quá nhanh, vui lòng thử lại sau {retry_after} giây."
        super().__init__(code)
        self.code = code
        self.status = status
        self.message = message
        self.retry_after = retry_after
