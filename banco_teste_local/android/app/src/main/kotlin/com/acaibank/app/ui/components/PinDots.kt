package com.acaibank.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiTextMuted

@Composable
fun PinDots(length: Int, filled: Int) {
    Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        repeat(length) { index ->
            val isFilled = index < filled
            Row(
                modifier = Modifier
                    .size(18.dp)
                    .background(
                        color = if (isFilled) AcaiPurple else androidx.compose.ui.graphics.Color.Transparent,
                        shape = CircleShape,
                    )
                    .border(width = 1.5.dp, color = if (isFilled) AcaiPurple else AcaiTextMuted, shape = CircleShape),
            ) {}
        }
    }
}
