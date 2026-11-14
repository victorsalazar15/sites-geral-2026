package com.acaibank.app.data

import com.acaibank.app.data.remote.dto.TransactionResponse

/**
 * Holds the transaction the user just tapped (plus the viewer-dependent bits computed from
 * their own account) so the detail/receipt screen can read it without re-fetching or
 * serializing the whole object through navigation arguments.
 */
object SelectedTransactionHolder {
    var transaction: TransactionResponse? = null
    var isCredit: Boolean = false
    var myName: String = ""

    // Set when arriving from the Pix wizard, whose recipient name/bank were typed by the
    // sender (there's no real key-to-identity lookup) rather than the backend's own record.
    var displayNameOverride: String? = null
    var institution: String? = null
}
