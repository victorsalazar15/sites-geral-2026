package com.scorpion.controleparental

import android.content.Intent
import android.graphics.Rect
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.MotionEvent
import android.view.View
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import androidx.appcompat.app.AppCompatActivity
import androidx.core.widget.addTextChangedListener
import com.google.android.material.datepicker.CalendarConstraints
import com.google.android.material.datepicker.DateValidatorPointBackward
import com.google.android.material.datepicker.MaterialDatePicker
import com.scorpion.controleparental.databinding.ActivitySignatureBinding
import com.scorpion.controleparental.signature.SignaturePersonalData
import com.scorpion.controleparental.signature.SignatureSession
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/**
 * Tela 2 do fluxo de assinatura: só os dados pessoais. O traço da assinatura
 * fica na tela 3 (SignaturePadActivity), num layout sem ScrollView — dividir
 * assim evita o conflito de gesto (rolar a tela vs. desenhar) que acontecia
 * quando tudo ficava numa única tela com scroll.
 */
class SignatureActivity : AppCompatActivity() {

    private lateinit var binding: ActivitySignatureBinding

    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        if (event.action == MotionEvent.ACTION_DOWN) {
            val focused = currentFocus
            if (focused is EditText) {
                val fieldBounds = Rect()
                focused.getGlobalVisibleRect(fieldBounds)
                if (!fieldBounds.contains(event.rawX.toInt(), event.rawY.toInt())) {
                    focused.clearFocus()
                    val imm = getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager
                    imm.hideSoftInputFromWindow(focused.windowToken, 0)
                }
            }
        }
        return super.dispatchTouchEvent(event)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivitySignatureBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.buttonBack.setOnClickListener { finish() }

        binding.inputFullName.addTextChangedListener(afterTextChanged = { updateContinueButtonState() })
        binding.inputRg.addTextChangedListener(afterTextChanged = { updateContinueButtonState() })
        binding.inputIssuingAgency.addTextChangedListener(afterTextChanged = { updateContinueButtonState() })
        applyCpfMask(binding.inputCpf)
        setupBirthDatePicker()

        binding.buttonContinue.setOnClickListener { continueToSignaturePad() }

        updateContinueButtonState()
    }

    private fun setupBirthDatePicker() {
        binding.inputBirthDate.setOnClickListener { showBirthDatePicker() }
    }

    private fun showBirthDatePicker() {
        val constraints = CalendarConstraints.Builder()
            .setValidator(DateValidatorPointBackward.now())
            .build()
        val picker = MaterialDatePicker.Builder.datePicker()
            .setTitleText(R.string.signature_pick_birth_date)
            .setCalendarConstraints(constraints)
            .build()
        picker.addOnPositiveButtonClickListener { selectionUtcMillis ->
            val formatter = SimpleDateFormat("dd/MM/yyyy", Locale("pt", "BR")).apply {
                timeZone = TimeZone.getTimeZone("UTC")
            }
            binding.inputBirthDate.setText(formatter.format(Date(selectionUtcMillis)))
            updateContinueButtonState()
        }
        picker.show(supportFragmentManager, "birth_date_picker")
    }

    private fun applyCpfMask(editText: EditText) {
        editText.addTextChangedListener(object : TextWatcher {
            private var isUpdating = false
            private var previous = ""

            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit

            override fun afterTextChanged(s: Editable?) {
                if (isUpdating || s == null) return

                val digits = s.toString().filter { it.isDigit() }.take(11)
                val formatted = buildString {
                    digits.forEachIndexed { index, c ->
                        if (index == 3 || index == 6) append('.')
                        if (index == 9) append('-')
                        append(c)
                    }
                }

                if (formatted != previous) {
                    isUpdating = true
                    previous = formatted
                    editText.setText(formatted)
                    editText.setSelection(formatted.length)
                    isUpdating = false
                    updateContinueButtonState()
                }
            }
        })
    }

    private fun fullName(): String = binding.inputFullName.text?.toString()?.trim().orEmpty()
    private fun birthDate(): String = binding.inputBirthDate.text?.toString()?.trim().orEmpty()
    private fun cpfDigits(): String = binding.inputCpf.text?.toString()?.filter { it.isDigit() }.orEmpty()
    private fun rg(): String = binding.inputRg.text?.toString()?.trim().orEmpty()
    private fun issuingAgency(): String = binding.inputIssuingAgency.text?.toString()?.trim().orEmpty()

    private fun updateContinueButtonState() {
        binding.buttonContinue.isEnabled =
            fullName().isNotEmpty() &&
                birthDate().isNotEmpty() &&
                cpfDigits().length == 11 &&
                rg().isNotEmpty() &&
                issuingAgency().isNotEmpty()
    }

    private fun continueToSignaturePad() {
        binding.textError.visibility = View.GONE

        if (fullName().isEmpty()) {
            showError(getString(R.string.error_name_required))
            return
        }
        if (birthDate().isEmpty()) {
            showError(getString(R.string.error_birth_date_required))
            return
        }
        if (cpfDigits().length != 11) {
            showError(getString(R.string.error_cpf_required))
            return
        }
        if (rg().isEmpty()) {
            showError(getString(R.string.error_rg_required))
            return
        }
        if (issuingAgency().isEmpty()) {
            showError(getString(R.string.error_issuing_agency_required))
            return
        }

        SignatureSession.personalData = SignaturePersonalData(
            fullName = fullName(),
            birthDate = birthDate(),
            cpf = cpfDigits(),
            rg = rg(),
            issuingAgency = issuingAgency(),
        )
        startActivity(Intent(this, SignaturePadActivity::class.java))
    }

    private fun showError(message: String) {
        binding.textError.text = message
        binding.textError.visibility = View.VISIBLE
    }
}
