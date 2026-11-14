package com.scorpion.controleparental.signature

import android.graphics.Bitmap

data class SignaturePersonalData(
    val fullName: String,
    val birthDate: String,
    val cpf: String,
    val rg: String,
    val issuingAgency: String,
)

/**
 * Guarda os dados entre as telas de assinatura (dados pessoais → traço →
 * validação) dentro do mesmo processo — evita passar um Bitmap grande por
 * Intent extra, que tem limite de tamanho.
 */
object SignatureSession {
    var personalData: SignaturePersonalData? = null
    var signatureBitmap: Bitmap? = null

    fun clear() {
        personalData = null
        signatureBitmap = null
    }
}
