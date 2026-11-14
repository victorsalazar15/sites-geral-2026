package com.acaibank.app.data

/**
 * In-memory scratch state for the multi-step Pix transfer wizard, so each step
 * doesn't need to serialize the whole draft through Navigation Compose arguments.
 */
object PixTransferDraft {
    var key: String = ""
    var prefilledName: String? = null
    var prefilledBankName: String? = null
    var prefilledCpf: String? = null
    var amount: String = ""
    var recipientName: String = ""
    var bankName: String = ""
    var cpf: String = ""
}
