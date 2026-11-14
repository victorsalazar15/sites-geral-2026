package com.acaibank.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AttachMoney
import androidx.compose.material.icons.filled.CardGiftcard
import androidx.compose.material.icons.filled.Smartphone
import androidx.compose.material.icons.filled.SwapVert
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.ui.theme.AcaiSurface
import com.acaibank.app.ui.theme.AcaiTextPrimary

object BottomNavRoutes {
    const val DASHBOARD = "dashboard"
    const val MONEY = "placeholder_money"
    const val GIFT = "placeholder_gift"
    const val PHONE = "placeholder_phone"
}

private data class BottomNavTab(val route: String, val icon: ImageVector)

private val bottomNavTabs = listOf(
    BottomNavTab(BottomNavRoutes.DASHBOARD, Icons.Filled.SwapVert),
    BottomNavTab(BottomNavRoutes.MONEY, Icons.Filled.AttachMoney),
    BottomNavTab(BottomNavRoutes.GIFT, Icons.Filled.CardGiftcard),
    BottomNavTab(BottomNavRoutes.PHONE, Icons.Filled.Smartphone),
)

@Composable
fun BottomNavBar(selectedRoute: String, onSelect: (String) -> Unit, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier.navigationBarsPadding(),
        shape = RoundedCornerShape(32.dp),
        color = AcaiSurface,
        shadowElevation = 8.dp,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            bottomNavTabs.forEach { tab ->
                val selected = tab.route == selectedRoute
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .background(if (selected) AcaiPurpleLight else Color.Transparent, CircleShape)
                        .clickable { onSelect(tab.route) },
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = tab.icon,
                        contentDescription = null,
                        tint = if (selected) AcaiPurple else AcaiTextPrimary,
                    )
                }
            }
        }
    }
}
