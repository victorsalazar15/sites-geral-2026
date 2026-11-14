package com.acaibank.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.acaibank.app.data.BankRepository
import com.acaibank.app.data.PixContact
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class PixContactsViewModel(repository: BankRepository) : ViewModel() {

    val contacts: StateFlow<List<PixContact>> = repository.pixContacts
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
}
