package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.auth.Gender
import com.example.vnculturevoicebot.ui.theme.Muted
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Outline
import com.example.vnculturevoicebot.ui.theme.Primary

/** Ba lựa chọn giới tính trên một hàng; `selected` null nghĩa là chưa chọn. */
@Composable
fun GenderSelector(
    selected: Gender?,
    onSelect: (Gender) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Gender.entries.forEach { gender ->
            GenderOption(gender, gender == selected, enabled) { onSelect(gender) }
        }
    }
}

@Composable
private fun RowScope.GenderOption(gender: Gender, isSelected: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(12.dp)
    Box(
        modifier = Modifier
            .weight(1f)
            .height(48.dp)
            .clip(shape)
            .background(if (isSelected) Primary else Color.Transparent)
            .border(BorderStroke(1.dp, if (isSelected) Primary else Outline), shape)
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = gender.label,
            style = MaterialTheme.typography.bodyMedium,
            color = if (isSelected) Color.White else if (enabled) OnSurface else Muted,
            textAlign = TextAlign.Center,
        )
    }
}
