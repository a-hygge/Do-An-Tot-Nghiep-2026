package com.example.vnculturevoicebot.history

import com.example.vnculturevoicebot.auth.AccessTokenProvider
import com.example.vnculturevoicebot.auth.ApiException

/** Lịch sử hội thoại của người dùng đang đăng nhập. Lỗi được ném dưới dạng ApiException. */
interface HistoryRepository {
    /** Một trang (tối đa PAGE_SIZE cuộc), mới nhất trước; `before` là startedAt của dòng cuối trang trước. */
    suspend fun list(before: String? = null): List<ConversationSummary>
    suspend fun detail(id: String): ConversationDetail
    suspend fun delete(id: String)

    companion object {
        const val PAGE_SIZE = 20
    }
}

class DefaultHistoryRepository(
    private val api: HistoryApi,
    private val tokens: AccessTokenProvider,
) : HistoryRepository {

    override suspend fun list(before: String?): List<ConversationSummary> =
        authed { api.list(it, HistoryRepository.PAGE_SIZE, before) }

    override suspend fun detail(id: String): ConversationDetail = authed { api.detail(it, id) }

    override suspend fun delete(id: String) = authed { api.delete(it, id) }

    /** Gặp 401 thì làm mới access token và thử lại đúng một lần (spec 6.2). Làm mới thất bại do refresh token
     *  hết hạn thì SessionManager tự chuyển trạng thái về LoggedOut và app quay về màn Đăng nhập. */
    private suspend fun <T> authed(call: suspend (String) -> T): T {
        try {
            return call(tokens.accessToken(false))
        } catch (e: ApiException) {
            if (e.status != 401) throw e
        }
        return call(tokens.accessToken(true))
    }
}
