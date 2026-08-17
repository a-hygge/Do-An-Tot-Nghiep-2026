package com.example.vnculturevoicebot.auth

import android.app.Activity
import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException

sealed interface GoogleResult {
    data class Token(val idToken: String) : GoogleResult
    data object Cancelled : GoogleResult
    data class Failure(val message: String) : GoogleResult
}

interface GoogleSignIn {
    /** Hiện hộp thoại chọn tài khoản Google và trả về ID token để gửi lên server. */
    suspend fun getIdToken(activity: Activity): GoogleResult
}

object GoogleMessages {
    const val NOT_CONFIGURED = "Chưa cấu hình đăng nhập Google cho ứng dụng này."
    const val NO_ACCOUNT = "Không tìm thấy tài khoản Google trên thiết bị."
    const val FAILED = "Đăng nhập Google không thành công. Hãy thử lại."
}

class AndroidGoogleSignIn(context: Context, private val serverClientId: String) : GoogleSignIn {

    private val credentialManager = CredentialManager.create(context)

    override suspend fun getIdToken(activity: Activity): GoogleResult {
        if (serverClientId.isBlank()) return GoogleResult.Failure(GoogleMessages.NOT_CONFIGURED)
        val option = GetSignInWithGoogleOption.Builder(serverClientId).build()
        val request = GetCredentialRequest.Builder().addCredentialOption(option).build()
        return try {
            val credential = credentialManager.getCredential(activity, request).credential
            if (credential is CustomCredential &&
                credential.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL
            ) {
                GoogleResult.Token(GoogleIdTokenCredential.createFrom(credential.data).idToken)
            } else {
                GoogleResult.Failure(GoogleMessages.FAILED)
            }
        } catch (e: GetCredentialCancellationException) {
            GoogleResult.Cancelled
        } catch (e: NoCredentialException) {
            GoogleResult.Failure(GoogleMessages.NO_ACCOUNT)
        } catch (e: GetCredentialException) {
            GoogleResult.Failure(GoogleMessages.FAILED)
        } catch (e: GoogleIdTokenParsingException) {
            GoogleResult.Failure(GoogleMessages.FAILED)
        }
    }
}
