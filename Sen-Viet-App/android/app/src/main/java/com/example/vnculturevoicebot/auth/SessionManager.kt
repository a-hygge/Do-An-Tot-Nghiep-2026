package com.example.vnculturevoicebot.auth

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

sealed interface AuthState {
    /** Đang khôi phục phiên đăng nhập khi mở app. */
    data object Restoring : AuthState

    /** Khôi phục thất bại vì lỗi mạng (refresh token vẫn còn, có thể thử lại). */
    data class RestoreFailed(val message: String) : AuthState

    data object LoggedOut : AuthState
    data class LoggedIn(val user: UserDto) : AuthState
}

interface AccessTokenProvider {
    /** Trả về access token còn hạn; ném ApiException nếu không lấy được. */
    suspend fun accessToken(forceRefresh: Boolean): String
}

class SessionManager(
    private val api: AuthApi,
    private val store: TokenStore,
    private val clock: () -> Long = System::currentTimeMillis,
) : AccessTokenProvider {

    private val _state = MutableStateFlow<AuthState>(AuthState.Restoring)
    val state: StateFlow<AuthState> = _state.asStateFlow()

    private val mutex = Mutex()
    private var accessToken: String? = null
    private var expiresAtMs = 0L

    /** Gọi khi mở app: dùng refresh token đã lưu để vào thẳng app. */
    suspend fun restore() {
        mutex.withLock {
            if (_state.value is AuthState.LoggedIn) return@withLock
            val refresh = store.load()
            if (refresh == null) {
                _state.value = AuthState.LoggedOut
                return@withLock
            }
            _state.value = AuthState.Restoring
            try {
                refreshLocked(refresh)
            } catch (e: ApiException) {
                if (_state.value !is AuthState.LoggedOut) {
                    _state.value = AuthState.RestoreFailed(e.message ?: AuthMessages.NETWORK)
                }
            }
        }
    }

    /** Gọi sau khi đăng nhập, xác nhận email hoặc đăng nhập Google thành công. */
    suspend fun onLoggedIn(response: TokenResponse) {
        mutex.withLock { applyLocked(response) }
    }

    /** Cập nhật thông tin người dùng đang đăng nhập (ví dụ sau khi sửa hồ sơ). */
    suspend fun updateUser(user: UserDto) {
        mutex.withLock {
            if (_state.value is AuthState.LoggedIn) _state.value = AuthState.LoggedIn(user)
        }
    }

    override suspend fun accessToken(forceRefresh: Boolean): String = mutex.withLock {
        val current = accessToken
        if (!forceRefresh && current != null && clock() < expiresAtMs - REFRESH_MARGIN_MS) {
            return@withLock current
        }
        val refresh = store.load()
        if (refresh == null) {
            clearLocked()
            throw ApiException(CODE_INVALID_TOKEN, AuthMessages.SESSION_EXPIRED, 401)
        }
        refreshLocked(refresh).accessToken
    }

    suspend fun logout() {
        val refresh = store.load()
        mutex.withLock { clearLocked() }
        if (refresh != null) {
            try {
                api.logout(refresh)
            } catch (_: ApiException) {
                // Thu hồi phía server chỉ là cố gắng tối đa; phiên cục bộ đã bị xoá.
            }
        }
    }

    private suspend fun refreshLocked(refresh: String): TokenResponse {
        try {
            val response = api.refresh(refresh)
            applyLocked(response)
            return response
        } catch (e: ApiException) {
            if (e.status == 401 || e.code == CODE_INVALID_TOKEN) clearLocked()
            throw e
        }
    }

    private fun applyLocked(response: TokenResponse) {
        accessToken = response.accessToken
        expiresAtMs = clock() + response.expiresIn * 1000
        store.save(response.refreshToken)
        _state.value = AuthState.LoggedIn(response.user)
    }

    private fun clearLocked() {
        accessToken = null
        expiresAtMs = 0
        store.clear()
        _state.value = AuthState.LoggedOut
    }

    private companion object {
        const val REFRESH_MARGIN_MS = 60_000L
    }
}
