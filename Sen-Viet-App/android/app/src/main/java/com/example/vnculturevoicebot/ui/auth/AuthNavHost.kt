package com.example.vnculturevoicebot.ui.auth

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.vnculturevoicebot.AppContainer
import com.example.vnculturevoicebot.ui.navEnterTransition
import com.example.vnculturevoicebot.ui.navExitTransition
import com.example.vnculturevoicebot.ui.navPopEnterTransition
import com.example.vnculturevoicebot.ui.navPopExitTransition

private const val ROUTE_LOGIN = "login"
private const val ROUTE_REGISTER = "register"
private const val ROUTE_FORGOT = "forgot"
private const val ROUTE_OTP = "otp/{mode}/{email}?notice={notice}"

fun otpRoute(mode: OtpMode, email: String, notice: String? = null): String =
    "otp/${mode.name}/${Uri.encode(email)}" + (notice?.let { "?notice=${Uri.encode(it)}" } ?: "")

@Composable
fun AuthNavHost(container: AppContainer) {
    val nav = rememberNavController()
    NavHost(
        navController = nav,
        startDestination = ROUTE_LOGIN,
        enterTransition = navEnterTransition,
        exitTransition = navExitTransition,
        popEnterTransition = navPopEnterTransition,
        popExitTransition = navPopExitTransition,
    ) {
        composable(ROUTE_LOGIN) {
            val vm: LoginViewModel = viewModel(
                factory = viewModelFactory { initializer { LoginViewModel(container.authRepository) } },
            )
            LoginScreen(
                viewModel = vm,
                googleSignIn = container.googleSignIn,
                onRegister = { nav.navigate(ROUTE_REGISTER) },
                onForgot = { nav.navigate(ROUTE_FORGOT) },
                onNeedsVerification = { email -> nav.navigate(otpRoute(OtpMode.VERIFY_EMAIL, email)) },
            )
        }
        composable(ROUTE_REGISTER) {
            val vm: RegisterViewModel = viewModel(
                factory = viewModelFactory { initializer { RegisterViewModel(container.authRepository) } },
            )
            RegisterScreen(
                viewModel = vm,
                onBack = { nav.popBackStack() },
                onOtp = { email, notice -> nav.navigate(otpRoute(OtpMode.VERIFY_EMAIL, email, notice)) },
            )
        }
        composable(ROUTE_FORGOT) {
            val vm: ForgotViewModel = viewModel(
                factory = viewModelFactory { initializer { ForgotViewModel(container.authRepository) } },
            )
            ForgotScreen(
                viewModel = vm,
                onBack = { nav.popBackStack() },
                onReset = { email -> nav.navigate(otpRoute(OtpMode.RESET_PASSWORD, email)) },
            )
        }
        composable(
            route = ROUTE_OTP,
            arguments = listOf(
                navArgument("notice") {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
            ),
        ) { entry ->
            val mode = OtpMode.valueOf(entry.arguments?.getString("mode") ?: OtpMode.VERIFY_EMAIL.name)
            val email = entry.arguments?.getString("email").orEmpty()
            val notice = entry.arguments?.getString("notice")
            val vm: OtpViewModel = viewModel(
                factory = viewModelFactory { initializer { OtpViewModel(email, mode, container.authRepository, notice) } },
            )
            OtpScreen(
                viewModel = vm,
                onBack = { nav.popBackStack() },
                onDone = { nav.popBackStack(ROUTE_LOGIN, inclusive = false) },
            )
        }
    }
}
