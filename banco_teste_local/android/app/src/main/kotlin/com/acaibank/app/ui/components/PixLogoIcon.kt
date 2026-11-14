package com.acaibank.app.ui.components

import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import com.acaibank.app.R

/** Banco Central do Brasil's official Pix mark (symbol only, no wordmark), traced to a vector drawable. */
@Composable
fun PixLogoIcon(modifier: Modifier = Modifier, tint: Color = Color.Black) {
    Icon(
        painter = painterResource(R.drawable.ic_pix_symbol),
        contentDescription = "Pix",
        tint = tint,
        modifier = modifier,
    )
}
