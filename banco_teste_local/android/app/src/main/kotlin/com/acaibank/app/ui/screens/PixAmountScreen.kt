package com.acaibank.app.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.acaibank.app.ui.formatCpfIfElevenDigits
import com.acaibank.app.ui.formatPixKeyDisplay
import com.acaibank.app.ui.theme.AcaiTextMuted
import com.acaibank.app.ui.theme.AcaiTextPrimary

private val fieldShape = RoundedCornerShape(6.dp)

@Composable
fun PixAmountScreen(
    pixKey: String,
    prefilledName: String?,
    prefilledBankName: String?,
    prefilledCpf: String?,
    onBack: () -> Unit,
    onContinue: (amount: String, recipientName: String, bankName: String, cpf: String) -> Unit,
) {
    var amount by remember { mutableStateOf("") }
    var recipientName by remember { mutableStateOf(prefilledName.orEmpty()) }
    var bankName by remember { mutableStateOf(prefilledBankName.orEmpty()) }
    var cpf by remember { mutableStateOf(prefilledCpf ?: formatCpfIfElevenDigits(pixKey)) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp)
            .navigationBarsPadding(),
    ) {
        IconButton(onClick = onBack, modifier = Modifier.padding(top = 12.dp)) {
            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Voltar", tint = AcaiTextPrimary)
        }

        Text(
            text = "Confirme os dados do Pix",
            color = AcaiTextPrimary,
            fontWeight = FontWeight.Bold,
            fontSize = 26.sp,
            modifier = Modifier.padding(top = 12.dp),
        )
        Text(
            text = "Transferindo para ${formatPixKeyDisplay(pixKey)}",
            color = AcaiTextMuted,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 8.dp, bottom = 28.dp),
        )

        OutlinedTextField(
            value = amount,
            onValueChange = { amount = it },
            label = { Text("Valor") },
            placeholder = { Text("R$ 0,00") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            shape = fieldShape,
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )

        OutlinedTextField(
            value = recipientName,
            onValueChange = { recipientName = it },
            label = { Text("Nome do destinatário") },
            placeholder = { Text("Como você quer identificar essa pessoa") },
            shape = fieldShape,
            singleLine = true,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 14.dp),
        )

        OutlinedTextField(
            value = bankName,
            onValueChange = { bankName = it },
            label = { Text("Nome do banco") },
            placeholder = { Text("Ex: AçaíBank") },
            shape = fieldShape,
            singleLine = true,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 14.dp),
        )

        OutlinedTextField(
            value = cpf,
            onValueChange = { cpf = it },
            label = { Text("CPF") },
            placeholder = { Text("000.000.000-00") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            shape = fieldShape,
            singleLine = true,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 14.dp),
        )

        val amountValue = amount.replace(",", ".").toDoubleOrNull()
        val isValid = amountValue != null && amountValue > 0.0 && recipientName.isNotBlank()

        Button(
            onClick = { onContinue(amount.replace(",", "."), recipientName.trim(), bankName.trim(), cpf.trim()) },
            enabled = isValid,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 24.dp),
        ) {
            Text("Continuar")
        }
    }
}
