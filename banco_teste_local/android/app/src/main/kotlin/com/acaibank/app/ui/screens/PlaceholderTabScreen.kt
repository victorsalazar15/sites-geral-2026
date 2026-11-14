package com.acaibank.app.ui.screens

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.acaibank.app.ui.components.BottomNavBar

@Composable
fun PlaceholderTabScreen(selectedRoute: String, onNavigateToTab: (String) -> Unit) {
    Box(
        modifier = Modifier
            .fillMaxSize(),
    ) {
        BottomNavBar(
            selectedRoute = selectedRoute,
            onSelect = onNavigateToTab,
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = 24.dp),
        )
    }
}
