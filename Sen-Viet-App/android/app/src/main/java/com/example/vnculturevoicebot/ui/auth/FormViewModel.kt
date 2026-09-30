package com.example.vnculturevoicebot.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vnculturevoicebot.auth.ApiException
import kotlinx.coroutines.launch

/** Khung chung cho các màn hình dạng biểu mẫu: bật/tắt loading và hiển thị ApiException. */
abstract class FormViewModel : ViewModel() {
    protected abstract fun setLoading(loading: Boolean)
    protected abstract fun setError(message: String?)

    protected fun launchAction(block: suspend () -> Unit) {
        setLoading(true)
        setError(null)
        viewModelScope.launch {
            try {
                block()
            } catch (e: ApiException) {
                setError(e.message)
            } finally {
                setLoading(false)
            }
        }
    }
}
