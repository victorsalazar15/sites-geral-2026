package com.acaibank.app.ui.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.acaibank.app.data.PixTransferDraft
import com.acaibank.app.di.ServiceLocator
import com.acaibank.app.ui.components.BottomNavRoutes
import com.acaibank.app.ui.screens.AccountDetailScreen
import com.acaibank.app.ui.screens.AppLockScreen
import com.acaibank.app.ui.screens.DashboardScreen
import com.acaibank.app.ui.screens.ForgotPasswordScreen
import com.acaibank.app.ui.screens.LoginScreen
import com.acaibank.app.ui.screens.PixAmountScreen
import com.acaibank.app.ui.screens.PixAreaScreen
import com.acaibank.app.ui.screens.PixKeyEntryScreen
import com.acaibank.app.ui.screens.PixProcessingScreen
import com.acaibank.app.ui.screens.PlaceholderTabScreen
import com.acaibank.app.ui.screens.QrScannerScreen
import com.acaibank.app.ui.screens.RegisterScreen
import com.acaibank.app.ui.screens.SecuritySetupScreen
import com.acaibank.app.ui.screens.TransactionDetailScreen
import kotlinx.coroutines.flow.first

private object Routes {
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val FORGOT_PASSWORD = "forgot_password"
    const val SECURITY_SETUP = "security_setup"
    const val LOCK = "lock"
    const val DASHBOARD = BottomNavRoutes.DASHBOARD
    const val PIX_AREA = "pix_area"
    const val PIX_KEY_ENTRY = "pix_key_entry"
    const val PIX_AMOUNT = "pix_amount"
    const val PIX_PROCESSING = "pix_processing"
    const val QR_SCANNER = "qr_scanner"
    const val ACCOUNT_DETAIL = "account_detail"
    const val TRANSACTION_DETAIL = "transaction_detail"
}

@Composable
fun AppNavHost() {
    val context = LocalContext.current
    val repository = remember { ServiceLocator.provideRepository(context) }
    val navController = rememberNavController()
    var startDestination by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        startDestination = when {
            !repository.isAuthenticated.first() -> Routes.LOGIN
            repository.isSecurityConfigured() -> Routes.LOCK
            else -> Routes.DASHBOARD
        }
    }

    val destination = startDestination
    if (destination == null) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        return
    }

    // Once the initial auth check has settled, react to the session being invalidated
    // from anywhere (e.g. an expired token on any screen's API call) by bouncing to Login,
    // instead of leaving whichever screen made the call stuck on a dead-end error.
    val isAuthenticated by repository.isAuthenticated.collectAsStateWithLifecycle(initialValue = true)
    LaunchedEffect(isAuthenticated) {
        val currentRoute = navController.currentDestination?.route
        if (!isAuthenticated && currentRoute != Routes.LOGIN && currentRoute != Routes.REGISTER && currentRoute != Routes.FORGOT_PASSWORD) {
            navController.navigate(Routes.LOGIN) { popUpTo(0) }
        }
    }

    val navigateToTab: (String) -> Unit = { route ->
        navController.navigate(route) {
            popUpTo(Routes.DASHBOARD) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }

    NavHost(navController = navController, startDestination = destination) {
        composable(Routes.LOGIN) {
            LoginScreen(
                onLoginSuccess = {
                    navController.navigate(Routes.DASHBOARD) {
                        popUpTo(Routes.LOGIN) { inclusive = true }
                    }
                },
                onNavigateToRegister = { navController.navigate(Routes.REGISTER) },
                onNavigateToForgotPassword = { navController.navigate(Routes.FORGOT_PASSWORD) },
            )
        }
        composable(Routes.FORGOT_PASSWORD) {
            ForgotPasswordScreen(onBack = { navController.popBackStack() })
        }
        composable(Routes.REGISTER) {
            RegisterScreen(
                onRegisterSuccess = {
                    navController.navigate(Routes.SECURITY_SETUP) {
                        popUpTo(Routes.LOGIN) { inclusive = true }
                    }
                },
                onNavigateToLogin = { navController.popBackStack() },
            )
        }
        composable(Routes.SECURITY_SETUP) {
            SecuritySetupScreen(
                onSetupComplete = {
                    navController.navigate(Routes.DASHBOARD) {
                        popUpTo(Routes.SECURITY_SETUP) { inclusive = true }
                    }
                },
            )
        }
        composable(Routes.LOCK) {
            AppLockScreen(
                onUnlocked = {
                    navController.navigate(Routes.DASHBOARD) {
                        popUpTo(Routes.LOCK) { inclusive = true }
                    }
                },
                onLoggedOut = {
                    navController.navigate(Routes.LOGIN) {
                        popUpTo(0)
                    }
                },
            )
        }
        composable(Routes.DASHBOARD) {
            DashboardScreen(
                onNavigateToPixArea = { navController.navigate(Routes.PIX_AREA) },
                onNavigateToAccountDetail = { navController.navigate(Routes.ACCOUNT_DETAIL) },
                onNavigateToTab = navigateToTab,
                onLoggedOut = {
                    navController.navigate(Routes.LOGIN) {
                        popUpTo(0)
                    }
                },
            )
        }
        composable(Routes.PIX_AREA) {
            PixAreaScreen(
                onClose = { navController.popBackStack() },
                onNavigateToTransfer = { navController.navigate(Routes.PIX_KEY_ENTRY) },
                onOpenScanner = { navController.navigate(Routes.QR_SCANNER) },
            )
        }
        composable(Routes.PIX_KEY_ENTRY) {
            PixKeyEntryScreen(
                onClose = { navController.popBackStack() },
                onOpenScanner = { navController.navigate(Routes.QR_SCANNER) },
                onContinue = { key, prefilledName, prefilledBankName, prefilledCpf ->
                    PixTransferDraft.key = key
                    PixTransferDraft.prefilledName = prefilledName
                    PixTransferDraft.prefilledBankName = prefilledBankName
                    PixTransferDraft.prefilledCpf = prefilledCpf
                    navController.navigate(Routes.PIX_AMOUNT)
                },
            )
        }
        composable(Routes.QR_SCANNER) {
            QrScannerScreen(onBack = { navController.popBackStack() })
        }
        composable(Routes.PIX_AMOUNT) {
            PixAmountScreen(
                pixKey = PixTransferDraft.key,
                prefilledName = PixTransferDraft.prefilledName,
                prefilledBankName = PixTransferDraft.prefilledBankName,
                prefilledCpf = PixTransferDraft.prefilledCpf,
                onBack = { navController.popBackStack() },
                onContinue = { amount, recipientName, bankName, cpf ->
                    PixTransferDraft.amount = amount
                    PixTransferDraft.recipientName = recipientName
                    PixTransferDraft.bankName = bankName
                    PixTransferDraft.cpf = cpf
                    navController.navigate(Routes.PIX_PROCESSING)
                },
            )
        }
        composable(Routes.PIX_PROCESSING) {
            PixProcessingScreen(
                onDone = { navController.popBackStack(Routes.PIX_KEY_ENTRY, true) },
                onCancel = { navController.popBackStack(Routes.PIX_KEY_ENTRY, true) },
                onOpenReceipt = { navController.navigate(Routes.TRANSACTION_DETAIL) },
            )
        }
        composable(Routes.ACCOUNT_DETAIL) {
            AccountDetailScreen(
                onBack = { navController.popBackStack() },
                onNavigateToTransfer = { navController.navigate(Routes.PIX_KEY_ENTRY) },
                onNavigateToTransactionDetail = { navController.navigate(Routes.TRANSACTION_DETAIL) },
            )
        }
        composable(Routes.TRANSACTION_DETAIL) {
            TransactionDetailScreen(onBack = { navController.popBackStack() })
        }
        composable(BottomNavRoutes.MONEY) {
            PlaceholderTabScreen(selectedRoute = BottomNavRoutes.MONEY, onNavigateToTab = navigateToTab)
        }
        composable(BottomNavRoutes.GIFT) {
            PlaceholderTabScreen(selectedRoute = BottomNavRoutes.GIFT, onNavigateToTab = navigateToTab)
        }
        composable(BottomNavRoutes.PHONE) {
            PlaceholderTabScreen(selectedRoute = BottomNavRoutes.PHONE, onNavigateToTab = navigateToTab)
        }
    }
}
