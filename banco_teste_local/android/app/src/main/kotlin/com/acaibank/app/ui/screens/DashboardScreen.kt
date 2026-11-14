package com.acaibank.app.ui.screens

import android.graphics.BitmapFactory
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.HelpOutline
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Savings
import androidx.compose.material.icons.filled.Smartphone
import androidx.compose.material.icons.filled.ViewWeek
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material.icons.outlined.CreditCard
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.acaibank.app.di.rememberBankViewModel
import com.acaibank.app.ui.components.BottomNavBar
import com.acaibank.app.ui.components.BottomNavRoutes
import com.acaibank.app.ui.components.ListRowItem
import com.acaibank.app.ui.components.PixLogoIcon
import com.acaibank.app.ui.components.ProfileMenuSheet
import com.acaibank.app.ui.components.PromoCarousel
import com.acaibank.app.ui.components.QuickActionButton
import com.acaibank.app.ui.components.QuickActionSpec
import com.acaibank.app.ui.formatCurrency
import com.acaibank.app.ui.theme.AcaiDanger
import com.acaibank.app.ui.theme.AcaiPurple
import com.acaibank.app.ui.theme.AcaiPurpleDark
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary
import com.acaibank.app.viewmodel.DashboardViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
fun DashboardScreen(
    onNavigateToPixArea: () -> Unit,
    onNavigateToAccountDetail: () -> Unit,
    onNavigateToTab: (String) -> Unit,
    onLoggedOut: () -> Unit,
) {
    val viewModel = rememberBankViewModel { DashboardViewModel(it) }
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var balanceVisible by remember { mutableStateOf(true) }
    var showProfileSheet by remember { mutableStateOf(false) }

    val photoPickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia(),
    ) { uri -> if (uri != null) viewModel.savePhoto(uri) }

    val photoBitmap by produceState<ImageBitmap?>(initialValue = null, uiState.photoVersion) {
        value = if (uiState.photoVersion > 0) {
            withContext(Dispatchers.IO) {
                val file = viewModel.profilePhotoFile
                if (file.exists()) BitmapFactory.decodeFile(file.path)?.asImageBitmap() else null
            }
        } else {
            null
        }
    }

    LaunchedEffect(uiState.loggedOut) {
        if (uiState.loggedOut) onLoggedOut()
    }

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        viewModel.load()
    }

    Box(modifier = Modifier.fillMaxSize()) {
        when {
            uiState.isLoading && uiState.account == null -> {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
            }
            uiState.error != null && uiState.account == null -> {
                Column(modifier = Modifier.padding(24.dp)) {
                    Text(text = uiState.error ?: "", color = AcaiDanger)
                    Button(onClick = viewModel::load, modifier = Modifier.padding(top = 12.dp)) {
                        Text("Tentar novamente")
                    }
                }
            }
            uiState.account != null -> {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .verticalScroll(rememberScrollState()),
                ) {
                    // Purple header + balance — full-bleed, no rounding, scrolls with the rest of the content.
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(Brush.linearGradient(listOf(AcaiPurple, AcaiPurpleDark)))
                            .statusBarsPadding()
                            .padding(horizontal = 20.dp, vertical = 20.dp),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(44.dp)
                                    .background(Color.White.copy(alpha = 0.2f), CircleShape)
                                    .clickable { showProfileSheet = true },
                                contentAlignment = Alignment.Center,
                            ) {
                                if (photoBitmap != null) {
                                    Image(
                                        bitmap = photoBitmap!!,
                                        contentDescription = "Foto de perfil",
                                        contentScale = ContentScale.Crop,
                                        modifier = Modifier
                                            .size(44.dp)
                                            .clip(CircleShape),
                                    )
                                } else {
                                    Text(
                                        text = uiState.account?.owner_name?.firstOrNull()?.uppercase() ?: "?",
                                        color = Color.White,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 18.sp,
                                    )
                                }
                            }
                            Row {
                                IconButton(onClick = { balanceVisible = !balanceVisible }) {
                                    Icon(
                                        imageVector = if (balanceVisible) Icons.Filled.Visibility else Icons.Filled.VisibilityOff,
                                        contentDescription = "Alternar visibilidade do saldo",
                                        tint = Color.White,
                                    )
                                }
                                IconButton(onClick = {}) {
                                    Icon(Icons.AutoMirrored.Filled.HelpOutline, contentDescription = "Ajuda", tint = Color.White)
                                }
                                IconButton(onClick = { showProfileSheet = true }) {
                                    Icon(Icons.Filled.Menu, contentDescription = "Menu", tint = Color.White)
                                }
                            }
                        }
                        Text(
                            text = "Olá, ${uiState.account?.owner_name?.substringBefore(" ") ?: ""}",
                            color = Color.White,
                            fontWeight = FontWeight.Bold,
                            fontSize = 22.sp,
                            modifier = Modifier.padding(top = 28.dp),
                        )

                        Row(
                            modifier = Modifier
                                .padding(top = 24.dp)
                                .clickable(onClick = onNavigateToAccountDetail),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(text = "Saldo em conta", color = Color.White.copy(alpha = 0.85f), fontSize = 14.sp)
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.KeyboardArrowRight,
                                contentDescription = null,
                                tint = Color.White.copy(alpha = 0.85f),
                                modifier = Modifier.size(18.dp),
                            )
                        }
                        Text(
                            text = if (balanceVisible) formatCurrency(uiState.account!!.balance) else "R$ ••••••",
                            color = Color.White,
                            fontWeight = FontWeight.Bold,
                            fontSize = 28.sp,
                            modifier = Modifier.padding(top = 4.dp),
                        )
                    }

                    // Only horizontally-scrollable rows (swiped sideways) bleed to the true
                    // screen edges. contentPadding (not Modifier.padding) keeps the viewport
                    // itself full-width so scrolled content clips at the real screen edge,
                    // while still giving the resting items a little breathing room.
                    // Everything else keeps the normal 20dp reading margin.
                    val quickActionsState = rememberLazyListState()
                    LazyRow(
                        state = quickActionsState,
                        flingBehavior = rememberSnapFlingBehavior(quickActionsState),
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 20.dp),
                        contentPadding = PaddingValues(horizontal = 16.dp),
                        horizontalArrangement = Arrangement.spacedBy(16.dp),
                    ) {
                        items(dashboardQuickActions(onNavigateToPixArea)) { action ->
                            QuickActionButton(
                                icon = action.icon,
                                label = action.label,
                                badge = action.badge,
                                onClick = action.onClick,
                                customIcon = action.customIcon,
                            )
                        }
                    }

                    ListRowItem(
                        icon = Icons.Outlined.CreditCard,
                        title = "Meus cartões",
                        modifier = Modifier.padding(top = 20.dp, start = 20.dp, end = 20.dp),
                    )

                    HorizontalDivider(modifier = Modifier.padding(top = 12.dp))

                    PromoCarousel(modifier = Modifier.padding(top = 16.dp))

                    HorizontalDivider(modifier = Modifier.padding(top = 16.dp))

                    DesenrolaSection(modifier = Modifier.padding(top = 16.dp, start = 20.dp, end = 20.dp))

                    HorizontalDivider(modifier = Modifier.padding(top = 16.dp))

                    EmprestimoSection(modifier = Modifier.padding(top = 16.dp, start = 20.dp, end = 20.dp))

                    // Space so the last content isn't hidden behind the floating bottom bar.
                    Box(modifier = Modifier.height(96.dp))
                }
            }
        }

        BottomNavBar(
            selectedRoute = BottomNavRoutes.DASHBOARD,
            onSelect = onNavigateToTab,
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = 24.dp),
        )
    }

    if (showProfileSheet && uiState.account != null) {
        ProfileMenuSheet(
            ownerName = uiState.account!!.owner_name,
            accountNumber = uiState.account!!.account_number,
            agencia = uiState.account!!.agencia,
            photoBitmap = photoBitmap,
            onEditPhoto = {
                photoPickerLauncher.launch(
                    PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
                )
            },
            onLogout = {
                showProfileSheet = false
                viewModel.logout()
            },
            onDismiss = { showProfileSheet = false },
        )
    }
}

@Composable
private fun DesenrolaSection(modifier: Modifier = Modifier) {
    Column(modifier = modifier) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(text = "Novo Desenrola Brasil", style = MaterialTheme.typography.titleLarge)
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = AcaiTextMuted)
        }
        Text(
            text = "Pague suas dívidas com desconto e tenha seu cartão de volta",
            color = AcaiPurple,
            style = MaterialTheme.typography.bodyLarge,
            modifier = Modifier.padding(top = 4.dp),
        )
        Text(
            text = "Condições especiais para resolver suas dívidas e limpar seu nome",
            color = AcaiTextMuted,
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.padding(top = 8.dp),
        )
        OutlinedButton(onClick = {}, modifier = Modifier.padding(top = 12.dp)) {
            Text("Conhecer ofertas")
        }
    }
}

@Composable
private fun EmprestimoSection(modifier: Modifier = Modifier) {
    Column(modifier = modifier) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(text = "Empréstimo", style = MaterialTheme.typography.titleLarge)
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = AcaiTextMuted)
        }
        Text(
            text = "Dinheiro na conta, parcelado em até 5x",
            color = AcaiTextMuted,
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}

private fun dashboardQuickActions(onNavigateToPixArea: () -> Unit): List<QuickActionSpec> = listOf(
    QuickActionSpec(
        icon = null,
        label = "Área Pix e Transferir",
        onClick = onNavigateToPixArea,
        customIcon = { PixLogoIcon(modifier = Modifier.size(24.dp), tint = AcaiTextPrimary) },
    ),
    QuickActionSpec(Icons.Filled.ViewWeek, "Pagar", onClick = {}),
    QuickActionSpec(Icons.Filled.Savings, "Pegar emprestado", badge = "FGTS", onClick = {}),
    QuickActionSpec(Icons.Filled.CalendarMonth, "Ajuda financeira", badge = "Desenrola", onClick = {}),
    QuickActionSpec(Icons.Filled.Smartphone, "Recarga de celular", onClick = {}),
    QuickActionSpec(Icons.Filled.Lock, "Caixinhas e Investir", onClick = {}),
)
