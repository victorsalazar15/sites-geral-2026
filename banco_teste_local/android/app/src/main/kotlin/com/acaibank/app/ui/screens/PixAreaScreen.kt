package com.acaibank.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Autorenew
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Chat
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.FilterNone
import androidx.compose.material.icons.filled.HelpOutline
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.MoveToInbox
import androidx.compose.material.icons.filled.OpenInNew
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material.icons.filled.RequestQuote
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material.icons.filled.WarningAmber
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.acaibank.app.ui.theme.AcaiIconCircle
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiPurpleLight
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary

@Composable
fun PixAreaScreen(
    onClose: () -> Unit,
    onNavigateToTransfer: () -> Unit,
    onOpenScanner: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp)
            .navigationBarsPadding(),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 12.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            IconButton(onClick = onClose) {
                Icon(Icons.Filled.Close, contentDescription = "Fechar", tint = AcaiTextPrimary)
            }
            IconButton(onClick = {}) {
                Icon(Icons.Filled.HelpOutline, contentDescription = "Ajuda", tint = AcaiTextPrimary)
            }
        }

        Text(
            text = "Área Pix",
            color = AcaiTextPrimary,
            fontWeight = FontWeight.Bold,
            fontSize = 30.sp,
            modifier = Modifier.padding(top = 8.dp),
        )

        // Purely decorative — mirrors the reference search field but isn't a real input.
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 20.dp)
                .background(Color.White, RoundedCornerShape(28.dp))
                .border(
                    BorderStroke(1.5.dp, Brush.horizontalGradient(listOf(AcaiPurple, Color(0xFF4C6FFF)))),
                    RoundedCornerShape(28.dp),
                )
                .padding(horizontal = 20.dp, vertical = 16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(text = "Digite tudo: chave e valor", color = AcaiPurple, fontSize = 15.sp)
            Icon(Icons.AutoMirrored.Filled.Send, contentDescription = null, tint = AcaiTextMuted)
        }

        Column(modifier = Modifier.padding(top = 28.dp)) {
            PixIconRow {
                PixGridIcon(Icons.Filled.OpenInNew, "Transferir", onClick = onNavigateToTransfer)
                PixGridIcon(Icons.Filled.CalendarMonth, "Pix Agendado")
                PixGridIcon(Icons.Filled.QrCodeScanner, "Ler QR code", onClick = onOpenScanner)
            }
            Spacer(modifier = Modifier.padding(top = 24.dp))
            PixIconRow {
                PixGridIcon(Icons.Filled.FilterNone, "Pix Copia e Cola")
                PixGridIcon(Icons.Filled.RequestQuote, "Cobrar")
                PixGridIcon(Icons.Filled.MoveToInbox, "Depositar")
            }
            Spacer(modifier = Modifier.padding(top = 24.dp))
            PixIconRow {
                PixGridIcon(Icons.Filled.Chat, "Pix no WhatsApp", badge = "Novo")
                PixGridIcon(Icons.Filled.Mic, "Pix por voz", badge = "Novo")
                Spacer(modifier = Modifier.width(96.dp))
            }
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 32.dp)
                .background(AcaiPurpleLight, RoundedCornerShape(16.dp))
                .padding(20.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(text = "Proteção para seu Pix", color = AcaiTextPrimary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                Text(
                    text = "Proteja seu Pix, conta e cartão em caso de fraudes e golpes",
                    color = AcaiTextMuted,
                    fontSize = 13.sp,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            Box(
                modifier = Modifier
                    .padding(start = 12.dp)
                    .size(48.dp)
                    .background(Color.White, CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Filled.Shield, contentDescription = null, tint = AcaiPurple)
            }
        }

        Text(
            text = "Preferências",
            color = AcaiTextMuted,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 28.dp, bottom = 4.dp),
        )
        PixStaticRow(Icons.Filled.Autorenew, "Pix automático")
        PixStaticRow(Icons.Outlined.Shield, "Registrar ou trazer chaves")
        PixStaticRow(Icons.Filled.Tune, "Meus limites")

        Text(
            text = "Suporte",
            color = AcaiTextMuted,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 20.dp, bottom = 4.dp),
        )
        PixStaticRow(Icons.Filled.WarningAmber, "Contestação de transações Pix")

        Spacer(modifier = Modifier.height(32.dp))
    }
}

@Composable
private fun PixIconRow(content: @Composable () -> Unit) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        content()
    }
}

@Composable
private fun PixGridIcon(
    icon: ImageVector,
    label: String,
    badge: String? = null,
    onClick: (() -> Unit)? = null,
) {
    val base = Modifier.width(96.dp)
    Column(
        modifier = if (onClick != null) base.clickable(onClick = onClick) else base,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            modifier = Modifier
                .size(56.dp)
                .background(AcaiIconCircle, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Icon(imageVector = icon, contentDescription = label, tint = AcaiTextPrimary)
        }
        if (badge != null) {
            Box(
                modifier = Modifier
                    .padding(top = 6.dp)
                    .background(AcaiPurple, RoundedCornerShape(6.dp))
                    .padding(horizontal = 8.dp, vertical = 2.dp),
            ) {
                Text(text = badge, color = Color.White, fontSize = 11.sp, fontWeight = FontWeight.Bold)
            }
        }
        Text(
            text = label,
            color = AcaiTextPrimary,
            fontSize = 13.sp,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 6.dp),
        )
    }
}

@Composable
private fun PixStaticRow(icon: ImageVector, title: String) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 12.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(imageVector = icon, contentDescription = null, tint = AcaiTextPrimary)
            Text(text = title, color = AcaiTextPrimary, fontSize = 15.sp, modifier = Modifier.padding(start = 16.dp))
        }
        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = AcaiTextMuted)
    }
}
