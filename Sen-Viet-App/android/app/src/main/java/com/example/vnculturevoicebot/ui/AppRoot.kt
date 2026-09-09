package com.example.vnculturevoicebot.ui

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vnculturevoicebot.AppContainer
import com.example.vnculturevoicebot.auth.AuthState
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.auth.UserDto
import com.example.vnculturevoicebot.ui.auth.AuthNavHost
import com.example.vnculturevoicebot.ui.auth.CompleteProfileScreen
import com.example.vnculturevoicebot.ui.auth.CompleteProfileViewModel
import com.example.vnculturevoicebot.ui.auth.SplashScreen
import kotlinx.coroutines.launch

private enum class RootScreen { Splash, Auth, CompleteProfile, Home }

/** Chọn nhóm màn hình theo trạng thái đăng nhập. */
@Composable
fun AppRoot(container: AppContainer) {
    val auth by container.session.state.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    var lastUser by remember { mutableStateOf<UserDto?>(null) }
    LaunchedEffect(auth) {
        if (auth is AuthState.LoggedIn) lastUser = (auth as AuthState.LoggedIn).user
    }

    LaunchedEffect(Unit) { container.session.restore() }

    val screen = when (val current = auth) {
        AuthState.Restoring, is AuthState.RestoreFailed -> RootScreen.Splash
        AuthState.LoggedOut -> RootScreen.Auth
        is AuthState.LoggedIn ->
            if (current.user.profileComplete) RootScreen.Home else RootScreen.CompleteProfile
    }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        Crossfade(
            targetState = screen,
            animationSpec = tween(250),
            label = "AppRootCrossfade",
        ) { target ->
            when (target) {
                RootScreen.Splash -> {
                    val failed = auth as? AuthState.RestoreFailed
                    SplashScreen(
                        message = failed?.message ?: "Đang tải…",
                        onRetry = failed?.let { { scope.launch { container.session.restore() } } },
                    )
                }
                RootScreen.Auth -> AuthNavHost(container)
                RootScreen.CompleteProfile -> {
                    val user = (auth as? AuthState.LoggedIn)?.user ?: lastUser
                    if (user != null) {
                        val vm: CompleteProfileViewModel = viewModel(
                            key = "complete-profile-${user.id}",
                            factory = viewModelFactory {
                                initializer {
                                    CompleteProfileViewModel(
                                        container.authRepository,
                                        user.birthYear,
                                        Gender.fromWire(user.gender),
                                    )
                                }
                            },
                        )
                        CompleteProfileScreen(vm)
                    }
                }
                RootScreen.Home -> {
                    val user = (auth as? AuthState.LoggedIn)?.user ?: lastUser
                    if (user != null) HomeScreen(container, user)
                }
            }
        }
    }
}
