package com.scorpion.controleparental

import android.content.Intent
import android.os.Bundle
import android.view.View
import androidx.appcompat.app.AppCompatActivity
import com.scorpion.controleparental.databinding.ActivitySignaturePadBinding
import com.scorpion.controleparental.signature.SignatureSession

/**
 * Tela 3 do fluxo de assinatura: só o traço assinado. De propósito não tem
 * ScrollView — como é a única coisa na tela, não precisa rolar, e assim o
 * gesto de desenhar nunca é interpretado como rolagem.
 */
class SignaturePadActivity : AppCompatActivity() {

    private lateinit var binding: ActivitySignaturePadBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        if (SignatureSession.personalData == null) {
            // Não deveria acontecer no fluxo normal (só chega aqui vindo da
            // tela de dados), mas evita crash se a Activity for recriada sem
            // os dados em memória (ex: processo do sistema encerrado).
            finish()
            return
        }

        binding = ActivitySignaturePadBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.buttonBack.setOnClickListener { finish() }

        binding.viewSignature.onSignatureStarted = {
            binding.textSignaturePlaceholder.visibility = View.GONE
            updateConfirmButtonState()
        }

        binding.buttonClearSignature.setOnClickListener {
            binding.viewSignature.clear()
            binding.textSignaturePlaceholder.visibility = View.VISIBLE
            updateConfirmButtonState()
        }

        binding.buttonConfirmSignature.setOnClickListener { confirmSignature() }

        updateConfirmButtonState()
    }

    private fun updateConfirmButtonState() {
        binding.buttonConfirmSignature.isEnabled = binding.viewSignature.hasSignature
    }

    private fun confirmSignature() {
        if (!binding.viewSignature.hasSignature) {
            binding.textError.text = getString(R.string.error_signature_required)
            binding.textError.visibility = View.VISIBLE
            return
        }

        SignatureSession.signatureBitmap = binding.viewSignature.exportBitmap()
        startActivity(Intent(this, SignatureProcessingActivity::class.java))
    }
}
