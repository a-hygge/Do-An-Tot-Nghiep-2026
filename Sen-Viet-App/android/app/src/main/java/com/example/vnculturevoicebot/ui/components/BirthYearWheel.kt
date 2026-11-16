package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Primary
import com.example.vnculturevoicebot.ui.theme.Surface
import kotlin.math.abs

private val ItemHeight = 44.dp
private const val VisibleItems = 5

/** Bánh xe chọn năm sinh kiểu iOS: cuộn dọc, dòng giữa là giá trị đang chọn, tự bắt vào dòng gần nhất. */
@Composable
fun BirthYearWheel(
    year: Int,
    onYearChange: (Int) -> Unit,
    modifier: Modifier = Modifier,
    currentYear: Int = BirthYearRange.currentYear(),
    fadeColor: Color = Surface,
) {
    val years = remember(currentYear) { BirthYearRange.years(currentYear) }
    val listState = rememberLazyListState(initialFirstVisibleItemIndex = BirthYearRange.indexOf(year, currentYear))
    val fling = rememberSnapFlingBehavior(lazyListState = listState)
    val haptic = LocalHapticFeedback.current
    val itemHeightPx = with(LocalDensity.current) { ItemHeight.toPx() }
    val centered by remember(years, itemHeightPx) {
        derivedStateOf {
            val extra = if (listState.firstVisibleItemScrollOffset > itemHeightPx / 2f) 1 else 0
            (listState.firstVisibleItemIndex + extra).coerceIn(0, years.lastIndex)
        }
    }
    val latestYear by rememberUpdatedState(year)
    val latestOnYearChange by rememberUpdatedState(onYearChange)

    LaunchedEffect(centered, currentYear) {
        val picked = BirthYearRange.yearAt(centered, currentYear)
        if (picked != latestYear) {
            haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
            latestOnYearChange(picked)
        }
    }

    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(ItemHeight * VisibleItems),
        contentAlignment = Alignment.Center,
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(ItemHeight)
                .padding(horizontal = 8.dp)
                .background(Primary.copy(alpha = 0.10f), RoundedCornerShape(12.dp)),
        )
        LazyColumn(
            state = listState,
            flingBehavior = fling,
            modifier = Modifier
                .fillMaxWidth()
                .height(ItemHeight * VisibleItems),
            contentPadding = PaddingValues(vertical = ItemHeight * (VisibleItems / 2)),
        ) {
            itemsIndexed(years, key = { _, value -> value }) { index, value ->
                val distance = abs(index - centered)
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(ItemHeight),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = value.toString(),
                        style = MaterialTheme.typography.titleLarge.copy(
                            fontSize = if (distance == 0) 24.sp else 20.sp,
                            fontWeight = if (distance == 0) FontWeight.Bold else FontWeight.Normal,
                        ),
                        color = if (distance == 0) OnSurface else Muted,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.alpha(
                            when (distance) {
                                0 -> 1f
                                1 -> 0.7f
                                else -> 0.35f
                            },
                        ),
                    )
                }
            }
        }
        // Mờ dần ở hai đầu cho cảm giác bánh xe.
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(ItemHeight * 2)
                .align(Alignment.TopCenter)
                .background(Brush.verticalGradient(listOf(fadeColor, fadeColor.copy(alpha = 0f)))),
        )
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(ItemHeight * 2)
                .align(Alignment.BottomCenter)
                .background(Brush.verticalGradient(listOf(fadeColor.copy(alpha = 0f), fadeColor))),
        )
    }
}
