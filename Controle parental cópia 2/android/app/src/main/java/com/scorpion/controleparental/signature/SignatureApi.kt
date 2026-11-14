package com.scorpion.controleparental.signature

import com.google.gson.annotations.SerializedName
import retrofit2.http.Body
import retrofit2.http.POST

data class SignatureSubmitRequest(
    @SerializedName("device_identifier") val deviceIdentifier: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("birth_date") val birthDate: String,
    val cpf: String,
    val rg: String,
    @SerializedName("issuing_agency") val issuingAgency: String,
    @SerializedName("signature_image") val signatureImage: String,
)

interface SignatureApi {
    @POST("api/signature/")
    suspend fun submitSignature(@Body request: SignatureSubmitRequest): Map<String, String>
}
