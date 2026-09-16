package com.example.vnculturevoicebot.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.NavController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.vnculturevoicebot.AppContainer
import com.example.vnculturevoicebot.auth.UserDto
import com.example.vnculturevoicebot.ui.account.AccountScreen
import com.example.vnculturevoicebot.ui.history.HistoryDetailScreen
import com.example.vnculturevoicebot.ui.history.HistoryDetailViewModel
import com.example.vnculturevoicebot.ui.history.HistoryListScreen
import com.example.vnculturevoicebot.ui.history.HistoryListViewModel
import kotlinx.coroutines.launch

@Composable
fun HomeScreen(container: AppContainer, user: UserDto) {
    val scope = rememberCoroutineScope()
    val activity = LocalContext.current.findActivity()
    val nav = rememberNavController()
    val viewModel: VoiceViewModel = viewModel(
        key = "voice-${user.id}",
        factory = viewModelFactory {
            initializer { VoiceViewModel(container.voiceConnector, container.newAudio(), container.session) }
        },
    )
    // Rời màn hình (đăng xuất, phiên hết hạn) thì dừng phiên và xoá transcript; xoay màn hình thì giữ nguyên.
    DisposableEffect(user.id) {
        onDispose { if (activity?.isChangingConfigurations != true) viewModel.clear() }
    }
    // Rời tab Trò chuyện sang route khác khi đang có phiên thì tự dừng phiên; xoay màn hình không dừng.
    DisposableEffect(nav, viewModel) {
        val listener = NavController.OnDestinationChangedListener { _, destination, _ ->
            val route = destination.route
            if (route != null && route != ROUTE_VOICE && viewModel.state.value.sessionActive) {
                viewModel.stop()
            }
        }
        nav.addOnDestinationChangedListener(listener)
        onDispose { nav.removeOnDestinationChangedListener(listener) }
    }

    val backStackEntry by nav.currentBackStackEntryAsState()
    val showBottomBar = backStackEntry?.destination?.route != ROUTE_HISTORY_DETAIL

    MainScaffold(nav = nav, showBottomBar = showBottomBar) { innerPadding ->
        NavHost(
            navController = nav,
            startDestination = ROUTE_VOICE,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
            enterTransition = navEnterTransition,
            exitTransition = navExitTransition,
            popEnterTransition = navPopEnterTransition,
            popExitTransition = navPopExitTransition,
        ) {
            composable(ROUTE_VOICE) {
                VoiceScreen(viewModel = viewModel)
            }
            composable(ROUTE_HISTORY) {
                val listViewModel: HistoryListViewModel = viewModel(
                    factory = viewModelFactory { initializer { HistoryListViewModel(container.historyRepository) } },
                )
                HistoryListScreen(
                    viewModel = listViewModel,
                    onOpen = { id -> nav.navigate("$ROUTE_HISTORY/$id") },
                )
            }
            composable(
                ROUTE_HISTORY_DETAIL,
                arguments = listOf(navArgument("id") { type = NavType.StringType }),
            ) { entry ->
                val id = entry.arguments?.getString("id").orEmpty()
                val detailViewModel: HistoryDetailViewModel = viewModel(
                    factory = viewModelFactory {
                        initializer { HistoryDetailViewModel(id, container.historyRepository) }
                    },
                )
                HistoryDetailScreen(viewModel = detailViewModel, onBack = { nav.popBackStack() })
            }
            composable(ROUTE_ACCOUNT) {
                AccountScreen(
                    user = user,
                    onUpdateProfile = { year, gender -> container.authRepository.updateProfile(year, gender) },
                    onLogout = {
                        viewModel.clear()
                        scope.launch { container.authRepository.logout() }
                    },
                )
            }
        }
    }
}
