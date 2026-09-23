package com.example.vnculturevoicebot.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.vnculturevoicebot.protocol.Role
import com.example.vnculturevoicebot.ui.auth.MessageText
import com.example.vnculturevoicebot.ui.components.AppIcons
import com.example.vnculturevoicebot.ui.components.AvatarStage
import com.example.vnculturevoicebot.ui.components.GlassSurface
import com.example.vnculturevoicebot.ui.components.LevelBars
import com.example.vnculturevoicebot.ui.components.SuggestionChips
import com.example.vnculturevoicebot.ui.components.TranscriptCard
import com.example.vnculturevoicebot.ui.components.latestExchange
import com.example.vnculturevoicebot.ui.theme.Danger
import com.example.vnculturevoicebot.ui.theme.Lotus
import com.example.vnculturevoicebot.ui.theme.OnSurface
import com.example.vnculturevoicebot.ui.theme.Outline
import com.example.vnculturevoicebot.ui.theme.Primary
import com.example.vnculturevoicebot.ui.theme.PrimaryStrong
import com.example.vnculturevoicebot.ui.theme.Surface as SurfaceColor
import com.example.vnculturevoicebot.ui.theme.SurfaceTint
import kotlinx.coroutines.flow.Flow

/** Hằng số bố cục màn Nói chuyện; chỉnh ở đây khi thử trên máy. */
private object VoiceLayout {
    /** Chừa chỗ cho pill trạng thái phía trên nhân vật. */
    val AvatarTopInset = 56.dp

    /** Chân nhân vật cách đáy vùng nội dung bấy nhiêu; thân dưới nằm sau chip và thẻ kính mờ. */
    val AvatarBottomInset = 170.dp
}

@Composable
fun VoiceScreen(viewModel: VoiceViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var pendingAsk by remember { mutableStateOf<String?>(null) }
    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val question = pendingAsk
        pendingAsk = null
        if (granted) {
            if (question != null) viewModel.ask(question) else viewModel.start()
        }
    }

    fun hasMicPermission() = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
        PackageManager.PERMISSION_GRANTED

    VoiceContent(
        state = state,
        onToggle = {
            if (state.sessionActive || hasMicPermission()) viewModel.toggle()
            else permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        },
        onAsk = { question ->
            if (state.sessionActive || hasMicPermission()) {
                viewModel.ask(question)
            } else {
                pendingAsk = question
                permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
            }
        },
        outputLevel = viewModel.outputLevel,
    )
}

@Composable
fun VoiceContent(
    state: UiState,
    onToggle: () -> Unit,
    onAsk: (String) -> Unit,
    outputLevel: Flow<Float>,
) {
    val isError = state.phase == Phase.ERROR
    val buttonColor = if (state.sessionActive) Lotus else PrimaryStrong
    val showChips = state.phase == Phase.IDLE || state.phase == Phase.LISTENING || state.phase == Phase.ERROR

    Box(modifier = Modifier.fillMaxSize()) {
        AvatarStage(
            pose = state.mascot.toPose(),
            topInset = VoiceLayout.AvatarTopInset,
            bottomInset = VoiceLayout.AvatarBottomInset,
            mouthLevel = outputLevel,
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(14.dp))
            StatusPill(
                text = statusText(state.phase),
                isError = isError,
                speaking = state.phase == Phase.SPEAKING,
                outputLevel = outputLevel,
            )

            Spacer(Modifier.weight(1f))

            state.error?.let {
                GlassSurface(
                    modifier = Modifier.padding(horizontal = 20.dp),
                    shape = RoundedCornerShape(14.dp),
                ) {
                    Box(modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp)) { MessageText(error = it) }
                }
                Spacer(Modifier.height(10.dp))
            }

            if (showChips) {
                SuggestionChips(onPick = onAsk, modifier = Modifier.fillMaxWidth())
                Spacer(Modifier.height(10.dp))
            }

            TranscriptCard(
                exchange = latestExchange(state.messages),
                modifier = Modifier
                    .padding(horizontal = 20.dp)
                    .fillMaxWidth(),
            )

            MicButton(
                active = state.sessionActive,
                color = buttonColor,
                label = when {
                    state.sessionActive -> "Dừng"
                    state.phase == Phase.ERROR -> "Thử lại"
                    else -> "Nói"
                },
                onClick = onToggle,
                modifier = Modifier.padding(top = 10.dp, bottom = 16.dp),
            )
        }
    }
}

@Composable
private fun StatusPill(
    text: String,
    isError: Boolean,
    speaking: Boolean,
    outputLevel: Flow<Float>,
) {
    GlassSurface(shape = RoundedCornerShape(999.dp)) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (speaking) {
                LevelBars(levels = outputLevel)
            } else {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(if (isError) Danger else Primary),
                )
            }
            Text(
                text = text,
                style = MaterialTheme.typography.labelMedium,
                color = if (isError) Danger else OnSurface,
            )
        }
    }
}

@Composable
private fun MicButton(
    active: Boolean,
    color: Color,
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .size(86.dp)
            .clip(CircleShape)
            .background(color.copy(alpha = 0.18f)),
        contentAlignment = Alignment.Center,
    ) {
        Surface(
            onClick = onClick,
            shape = CircleShape,
            color = color,
            shadowElevation = 4.dp,
            modifier = Modifier.size(72.dp),
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(
                    imageVector = if (active) AppIcons.Square else AppIcons.Mic,
                    contentDescription = label,
                    tint = Color.White,
                    modifier = Modifier.size(if (active) 26.dp else 30.dp),
                )
            }
        }
    }
}

fun statusText(phase: Phase): String = when (phase) {
    Phase.IDLE -> "Bấm Nói để bắt đầu trò chuyện"
    Phase.CONNECTING -> "Đang kết nối…"
    Phase.LISTENING -> "Đang nghe…"
    Phase.SEARCHING -> "Đang tra cứu kiến thức…"
    Phase.SPEAKING -> "Đang trả lời…"
    Phase.ERROR -> "Đã xảy ra lỗi"
}

@Composable
internal fun MessageBubble(message: ChatMessage) {
    val isUser = message.role == Role.USER
    val shape = if (isUser) {
        RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomStart = 18.dp, bottomEnd = 6.dp)
    } else {
        RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomStart = 6.dp, bottomEnd = 18.dp)
    }
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start,
    ) {
        Surface(
            color = if (isUser) SurfaceTint else SurfaceColor,
            border = if (isUser) null else BorderStroke(1.dp, Outline),
            shape = shape,
            modifier = Modifier.widthIn(max = 300.dp),
        ) {
            Text(
                text = message.text.trim(),
                style = MaterialTheme.typography.bodyMedium,
                color = OnSurface,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
            )
        }
    }
}
