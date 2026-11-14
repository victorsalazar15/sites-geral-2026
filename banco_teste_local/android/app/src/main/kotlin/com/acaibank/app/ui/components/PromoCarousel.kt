package com.acaibank.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.acaibank.app.ui.theme.AcaiIconCircle
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.ui.theme.AcaiSurface
import com.acaibank.app.ui.theme.AcaiTextMuted
import kotlinx.coroutines.delay

private data class PromoCard(val icon: ImageVector, val title: String, val subtitle: String)

private val promoCards = listOf(
    PromoCard(
        Icons.Filled.Lock,
        "Seguro Vida",
        "proteja seu futuro por cerca de R$0,80 por dia.",
    ),
    PromoCard(Icons.Filled.Favorite, "Indique o AçaíBank", "Convide seus amigos para abrir uma conta."),
)

private const val AUTO_ADVANCE_DELAY_MS = 4000L

@Composable
fun PromoCarousel(modifier: Modifier = Modifier) {
    val pagerState = rememberPagerState(pageCount = { promoCards.size })

    LaunchedEffect(pagerState) {
        while (true) {
            delay(AUTO_ADVANCE_DELAY_MS)
            val nextPage = (pagerState.currentPage + 1) % promoCards.size
            pagerState.animateScrollToPage(nextPage)
        }
    }

    Column(modifier = modifier) {
        HorizontalPager(state = pagerState) { page ->
            val card = promoCards[page]
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(end = 12.dp)
                    .background(AcaiSurface, RoundedCornerShape(16.dp))
                    .padding(16.dp),
            ) {
                Row(
                    modifier = Modifier
                        .size(36.dp)
                        .background(AcaiPurpleLight, CircleShape),
                    horizontalArrangement = Arrangement.Center,
                ) {
                    Icon(
                        imageVector = card.icon,
                        contentDescription = null,
                        tint = AcaiPurple,
                        modifier = Modifier
                            .align(Alignment.CenterVertically)
                            .padding(6.dp),
                    )
                }
                Text(
                    text = card.title,
                    style = MaterialTheme.typography.titleLarge,
                    modifier = Modifier.padding(top = 12.dp),
                )
                Text(
                    text = card.subtitle,
                    color = AcaiTextMuted,
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 8.dp),
            horizontalArrangement = Arrangement.Center,
        ) {
            repeat(promoCards.size) { index ->
                Row(
                    modifier = Modifier
                        .padding(horizontal = 3.dp)
                        .size(if (index == pagerState.currentPage) 8.dp else 6.dp)
                        .background(
                            if (index == pagerState.currentPage) AcaiPurple else AcaiIconCircle,
                            CircleShape,
                        ),
                ) {}
            }
        }
    }
}
