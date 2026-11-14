package com.acaibank.app.ui

import java.time.LocalDate
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

private val ptBr = Locale.Builder().setLanguage("pt").setRegion("BR").build()
private val displayFormatter = DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm")
private val timeFormatter = DateTimeFormatter.ofPattern("HH:mm")
private val dateHeaderFormatter = DateTimeFormatter.ofPattern("dd 'de' MMMM", ptBr)

fun formatCurrency(value: String): String {
    val amount = value.toDoubleOrNull() ?: 0.0
    return String.format(ptBr, "R$ %,.2f", amount)
}

fun formatDateTime(iso: String): String {
    return try {
        LocalDateTime.parse(iso).format(displayFormatter)
    } catch (e: Exception) {
        iso
    }
}

fun formatTime(iso: String): String {
    return try {
        LocalDateTime.parse(iso).format(timeFormatter)
    } catch (e: Exception) {
        ""
    }
}

fun formatLongTransactionId(id: Int, iso: String): String {
    val digits = iso.filter { it.isDigit() }.take(14).padEnd(14, '0')
    return "E$digits${id.toString().padStart(6, '0')}"
}

fun formatCpfIfElevenDigits(key: String): String {
    val trimmed = key.trim()
    return if (trimmed.length == 11 && trimmed.all { it.isDigit() }) {
        "${trimmed.substring(0, 3)}.${trimmed.substring(3, 6)}.${trimmed.substring(6, 9)}-${trimmed.substring(9, 11)}"
    } else {
        ""
    }
}

fun formatPixKeyDisplay(key: String): String {
    val trimmed = key.trim()
    return if (trimmed.length == 11 && trimmed.all { it.isDigit() }) {
        "***.${trimmed.substring(3, 6)}.${trimmed.substring(6, 9)}-**"
    } else {
        trimmed
    }
}

fun formatDateHeader(iso: String): String {
    return try {
        val date = LocalDateTime.parse(iso).toLocalDate()
        val today = LocalDate.now()
        when (date) {
            today -> "Hoje"
            today.minusDays(1) -> "Ontem"
            else -> date.format(dateHeaderFormatter)
        }
    } catch (e: Exception) {
        iso
    }
}
