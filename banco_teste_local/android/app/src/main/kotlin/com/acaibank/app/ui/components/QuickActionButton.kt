package com.acaibank.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.acaibank.app.ui.theme.AcaiIconCircle
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiTextPrimary

data class QuickActionSpec(
    val icon: ImageVector?,
    val label: String,
    val badge: String? = null,
    val onClick: () -> Unit,
    val customIcon: (@Composable () -> Unit)? = null,
)

@Composable
fun QuickActionButton(
    icon: ImageVector?,
    label: String,
    onClick: () -> Unit,
    badge: String? = null,
    modifier: Modifier = Modifier,
    customIcon: (@Composable () -> Unit)? = null,
) {
    Column(
        modifier = modifier
            .width(80.dp)
            .clickable(onClick = onClick),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(contentAlignment = Alignment.Center) {
            Box(
                modifier = Modifier
                    .size(56.dp)
                    .background(AcaiIconCircle, CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                if (customIcon != null) {
                    customIcon()
                } else if (icon != null) {
                    Icon(imageVector = icon, contentDescription = label, tint = AcaiTextPrimary)
                }
            }
            badge?.let {
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .offset(y = 10.dp)
                        .background(AcaiPurple, RoundedCornerShape(6.dp))
                        .padding(horizontal = 6.dp, vertical = 2.dp),
                ) {
                    Text(text = it, color = Color.White, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                }
            }
        }
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = if (badge != null) 6.dp else 0.dp),
        )
    }
}
