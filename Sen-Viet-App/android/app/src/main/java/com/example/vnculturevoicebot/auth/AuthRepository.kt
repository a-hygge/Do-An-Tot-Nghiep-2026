package com.example.vnculturevoicebot.auth

enum class OtpPurpose(val wire: String) {
    VERIFY_EMAIL("verify_email"),
    RESET_PASSWORD("reset_password"),
}

/** Mọi thao tác tài khoản mà màn hình cần. Lỗi được ném dưới dạng ApiException. */
interface AuthRepository {
    suspend fun login(email: String, password: String)
    suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: Gender)
    suspend fun verifyEmail(email: String, code: String)
    suspend fun resendOtp(email: String, purpose: OtpPurpose)
    suspend fun forgotPassword(email: String)
    suspend fun resetPassword(email: String, code: String, newPassword: String)
    suspend fun googleLogin(idToken: String)
    suspend fun updateProfile(birthYear: Int, gender: Gender)
    suspend fun logout()
}

class DefaultAuthRepository(
    private val api: AuthApi,
    private val session: SessionManager,
) : AuthRepository {

    override suspend fun login(email: String, password: String) {
        session.onLoggedIn(api.login(email, password))
    }

    override suspend fun register(email: String, password: String, displayName: String, birthYear: Int, gender: Gender) {
        api.register(email, password, displayName, birthYear, gender.wire)
    }

    override suspend fun verifyEmail(email: String, code: String) {
        session.onLoggedIn(api.verifyEmail(email, code))
    }

    override suspend fun resendOtp(email: String, purpose: OtpPurpose) {
        api.resendOtp(email, purpose.wire)
    }

    override suspend fun forgotPassword(email: String) {
        api.forgotPassword(email)
    }

    override suspend fun resetPassword(email: String, code: String, newPassword: String) {
        api.resetPassword(email, code, newPassword)
    }

    override suspend fun googleLogin(idToken: String) {
        session.onLoggedIn(api.google(idToken))
    }

    override suspend fun updateProfile(birthYear: Int, gender: Gender) {
        val user = authed { api.updateProfile(it, birthYear, gender.wire) }
        session.updateUser(user)
    }

    override suspend fun logout() {
        session.logout()
    }

    /** 401 thì làm mới access token và thử lại đúng một lần (cùng cách `DefaultHistoryRepository`). */
    private suspend fun <T> authed(call: suspend (String) -> T): T {
        try {
            return call(session.accessToken(false))
        } catch (e: ApiException) {
            if (e.status != 401) throw e
        }
        return call(session.accessToken(true))
    }
}
