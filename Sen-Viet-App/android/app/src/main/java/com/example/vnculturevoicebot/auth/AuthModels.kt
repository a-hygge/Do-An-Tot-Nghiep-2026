package com.example.vnculturevoicebot.auth

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class UserDto(
    val id: String,
    val email: String,
    @SerialName("display_name") val displayName: String,
    @SerialName("birth_year") val birthYear: Int? = null,
    val gender: String? = null,
    @SerialName("profile_complete") val profileComplete: Boolean = false,
)

@Serializable
data class TokenResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("expires_in") val expiresIn: Long,
    val user: UserDto,
)

@Serializable
internal data class ErrorEnvelope(val error: ErrorBody)

@Serializable
internal data class ErrorBody(
    val code: String = "",
    val message: String = "",
    @SerialName("retry_after") val retryAfter: Int? = null,
)

/** Lỗi từ API (code theo spec mục 8) hoặc lỗi mạng cục bộ (code = CODE_NETWORK). */
class ApiException(
    val code: String,
    message: String,
    val status: Int = 0,
    val retryAfter: Int? = null,
) : Exception(message)

const val CODE_NETWORK = "network"
const val CODE_BAD_RESPONSE = "bad_response"
const val CODE_INVALID_TOKEN = "invalid_token"
const val CODE_EMAIL_NOT_VERIFIED = "email_not_verified"
const val CODE_RATE_LIMITED = "rate_limited"
const val CODE_MAIL_SEND_FAILED = "mail_send_failed"
const val CODE_NOT_FOUND = "not_found"

object AuthMessages {
    const val NETWORK = "Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại."
    const val GENERIC = "Có lỗi xảy ra. Vui lòng thử lại."
    const val SESSION_EXPIRED = "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."
    const val EMAIL_INVALID = "Email không hợp lệ."
    const val PASSWORD_REQUIRED = "Hãy nhập mật khẩu."
    const val PASSWORD_SHORT = "Mật khẩu phải có ít nhất 8 ký tự."
    const val NAME_INVALID = "Tên hiển thị không được để trống và tối đa 60 ký tự."
    const val CODE_INCOMPLETE = "Hãy nhập đủ 6 số."
    const val RESENT = "Đã gửi lại mã xác nhận."
    const val GENDER_REQUIRED = "Vui lòng chọn giới tính."
}
