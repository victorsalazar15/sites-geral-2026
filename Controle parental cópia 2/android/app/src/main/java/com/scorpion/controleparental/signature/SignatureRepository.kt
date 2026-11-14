package com.scorpion.controleparental.signature

import android.content.Context
import android.graphics.Bitmap
import android.util.Base64
import android.util.Log
import com.scorpion.controleparental.auth.DevicePrefs
import com.scorpion.controleparental.net.ApiClients
import java.io.ByteArrayOutputStream
import java.text.SimpleDateFormat
import java.util.Locale

object SignatureRepository {
    private const val TAG = "SignatureRepository"

    suspend fun submit(context: Context, data: SignaturePersonalData, signature: Bitmap): Boolean {
        return try {
            val api = ApiClients.authenticated(context).create(SignatureApi::class.java)
            val request = SignatureSubmitRequest(
                deviceIdentifier = DevicePrefs(context).deviceIdentifier(),
                fullName = data.fullName,
                birthDate = toIsoDate(data.birthDate),
                cpf = data.cpf,
                rg = data.rg,
                issuingAgency = data.issuingAgency,
                signatureImage = toBase64(signature),
            )
            api.submitSignature(request)
            true
        } catch (e: Exception) {
            Log.w(TAG, "Falha ao enviar assinatura: ${e.message}")
            false
        }
    }

    private fun toIsoDate(brDate: String): String {
        val input = SimpleDateFormat("dd/MM/yyyy", Locale("pt", "BR"))
        val output = SimpleDateFormat("yyyy-MM-dd", Locale.US)
        val parsed = input.parse(brDate) ?: return brDate
        return output.format(parsed)
    }

    private fun toBase64(bitmap: Bitmap): String {
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)
        return Base64.encodeToString(stream.toByteArray(), Base64.NO_WRAP)
    }
}
