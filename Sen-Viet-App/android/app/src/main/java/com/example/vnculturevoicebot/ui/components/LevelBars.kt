package com.example.vnculturevoicebot.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.example.vnculturevoicebot.ui.theme.Primary
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collectLatest

const val BAR_COUNT = 4
const val BAR_MIN = 0.25f

/** Độ lớn giọng (RMS) ứng với cột cao nhất; số đo giọng Live: phân vị 75 là 0,221, phân vị 99 là 0,338. */
const val BAR_FULL_LEVEL = 0.30f

/** Hình dạng tương đối của các cột để sóng không đều nhau. */
val BAR_SHAPE = listOf(0.7f, 1.0f, 0.85f, 0.55f)

/** Chiều cao tương đối (BAR_MIN..1) của từng cột theo độ lớn giọng. */
fun barFractions(level: Float): List<Float> {
    val strength = (level / BAR_FULL_LEVEL).coerceIn(0f, 1f)
    return List(BAR_COUNT) { i -> BAR_MIN + (1f - BAR_MIN) * strength * BAR_SHAPE[i % BAR_SHAPE.size] }
}

/** Bốn cột sóng âm nhảy theo giọng bot; đặt trong pill khi cô đang nói. */
@Composable
fun LevelBars(levels: Flow<Float>, modifier: Modifier = Modifier) {
    var fractions by remember { mutableStateOf(barFractions(0f)) }

    LaunchedEffect(levels) {
        val smoother = MouthSmoother(decay = 0.7f)
        levels.collectLatest { level ->
            fractions = barFractions(smoother.next(level))
            delay(LEVEL_SILENCE_MS)
            smoother.reset()
            fractions = barFractions(0f)
        }
    }

    Row(
        modifier = modifier.height(14.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        fractions.forEach { fraction ->
            Box(
                modifier = Modifier
                    .width(3.dp)
                    .fillMaxHeight(fraction)
                    .clip(RoundedCornerShape(2.dp))
                    .background(Primary),
            )
        }
    }
}
