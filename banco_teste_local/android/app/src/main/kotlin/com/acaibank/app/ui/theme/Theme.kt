package com.acaibank.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

private val AcaiLightColorScheme = lightColorScheme(
    primary = AcaiPurple,
    onPrimary = AcaiSurface,
    primaryContainer = AcaiPurpleLight,
    onPrimaryContainer = AcaiPurpleDark,
    secondary = AcaiPurpleDark,
    background = AcaiBackground,
    onBackground = AcaiTextPrimary,
    surface = AcaiSurface,
    onSurface = AcaiTextPrimary,
    error = AcaiDanger,
)

private val AcaiTypography = Typography(
    headlineMedium = TextStyle(fontWeight = FontWeight.Bold, fontSize = 28.sp),
    titleLarge = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 20.sp),
    bodyLarge = TextStyle(fontSize = 16.sp),
    bodyMedium = TextStyle(fontSize = 14.sp),
    labelLarge = TextStyle(fontWeight = FontWeight.Medium, fontSize = 14.sp),
)

@Composable
fun AcaiBankTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = AcaiLightColorScheme,
        typography = AcaiTypography,
        content = content,
    )
}
