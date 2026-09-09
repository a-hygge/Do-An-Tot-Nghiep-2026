package com.example.vnculturevoicebot.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavHostController
import androidx.navigation.compose.currentBackStackEntryAsState
import com.example.vnculturevoicebot.ui.components.AppIcons
import com.example.vnculturevoicebot.ui.theme.Background
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.Outline
import com.example.vnculturevoicebot.ui.theme.Primary
import com.example.vnculturevoicebot.ui.theme.Surface
import com.example.vnculturevoicebot.ui.theme.SurfaceTint

internal const val ROUTE_VOICE = "voice"
internal const val ROUTE_HISTORY = "history"
internal const val ROUTE_HISTORY_DETAIL = "history/{id}"
internal const val ROUTE_ACCOUNT = "account"

private data class BottomTab(
    val route: String,
    val label: String,
    val icon: ImageVector,
)

private val bottomTabs = listOf(
    BottomTab(ROUTE_VOICE, "Trò chuyện", AppIcons.MessageCircle),
    BottomTab(ROUTE_HISTORY, "Lịch sử", AppIcons.History),
    BottomTab(ROUTE_ACCOUNT, "Tài khoản", AppIcons.UserRound),
)

/** Quy đổi route điều hướng hiện tại sang route của tab tương ứng trên thanh dưới. */
internal fun selectedTab(route: String?): String = when {
    route == ROUTE_HISTORY || route == ROUTE_HISTORY_DETAIL || route?.startsWith("$ROUTE_HISTORY/") == true -> ROUTE_HISTORY
    route == ROUTE_ACCOUNT -> ROUTE_ACCOUNT
    else -> ROUTE_VOICE
}

/** Chọn tab đang sáng từ chuỗi route trong `destination.hierarchy`, bỏ qua đồ thị gốc có route null. */
internal fun selectedTabFromHierarchy(routes: Sequence<String?>): String {
    for (route in routes) {
        if (route != null) return selectedTab(route)
    }
    return ROUTE_VOICE
}

/** Khung màn hình chính có thanh điều hướng 3 tab tự dựng ở đáy. */
@Composable
fun MainScaffold(
    nav: NavHostController,
    showBottomBar: Boolean,
    content: @Composable (PaddingValues) -> Unit,
) {
    val backStackEntry by nav.currentBackStackEntryAsState()
    val activeTab = selectedTabFromHierarchy(
        backStackEntry?.destination?.hierarchy?.map { it.route } ?: emptySequence(),
    )

    Scaffold(
        containerColor = Background,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        bottomBar = {
            if (showBottomBar) {
                BottomTabBar(
                    activeTab = activeTab,
                    onSelect = { route ->
                        nav.navigate(route) {
                            popUpTo(ROUTE_VOICE) { saveState = true }
                            launchSingleTop = true
                            restoreState = true
                        }
                    },
                )
            }
        },
        content = content,
    )
}

@Composable
private fun BottomTabBar(
    activeTab: String,
    onSelect: (String) -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(Surface),
    ) {
        HorizontalDivider(thickness = 1.dp, color = Outline)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .height(64.dp)
                .padding(horizontal = 12.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            bottomTabs.forEach { tab ->
                val isSelected = activeTab == tab.route
                val tint = if (isSelected) Primary else Muted
                val shape = RoundedCornerShape(16.dp)
                Column(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxHeight()
                        .clip(shape)
                        .background(if (isSelected) SurfaceTint else Color.Transparent)
                        .semantics(mergeDescendants = true) {
                            selected = isSelected
                            contentDescription = tab.label
                        }
                        .clickable(role = Role.Tab) { onSelect(tab.route) }
                        .padding(horizontal = 8.dp, vertical = 4.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center,
                ) {
                    Icon(
                        imageVector = tab.icon,
                        contentDescription = null,
                        tint = tint,
                        modifier = Modifier.size(22.dp),
                    )
                    Spacer(Modifier.height(2.dp))
                    Text(
                        text = tab.label,
                        style = MaterialTheme.typography.labelMedium.copy(
                            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                        ),
                        color = tint,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}
