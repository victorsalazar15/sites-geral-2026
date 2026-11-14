package com.acaibank.app.di

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.acaibank.app.data.BankRepository

@Composable
inline fun <reified VM : ViewModel> rememberBankViewModel(crossinline create: (BankRepository) -> VM): VM {
    val context = LocalContext.current
    val repository = remember { ServiceLocator.provideRepository(context) }
    return viewModel(factory = viewModelFactory { initializer { create(repository) } })
}
