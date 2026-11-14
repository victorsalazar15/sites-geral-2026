package com.scorpion.controleparental

import android.animation.ValueAnimator
import android.app.ActivityManager
import android.graphics.Bitmap
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.animation.AnimationUtils
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.scorpion.controleparental.databinding.ActivitySignatureProcessingBinding
import com.scorpion.controleparental.signature.SignaturePersonalData
import com.scorpion.controleparental.signature.SignatureRepository
import com.scorpion.controleparental.signature.SignatureSession
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Tela final do fluxo de assinatura: roda uma animação de validação (círculo
 * de progresso + mensagens subindo uma a uma) enquanto os dados e a
 * assinatura são enviados de verdade para o servidor em segundo plano. Só
 * mostra "confirmado" depois que o envio realmente terminar.
 */
class SignatureProcessingActivity : AppCompatActivity() {

    private lateinit var binding: ActivitySignatureProcessingBinding

    private val steps = listOf(
        R.string.signature_step_connecting,
        R.string.signature_step_checking_data,
        R.string.signature_step_validating_name,
        R.string.signature_step_validating_birth_date,
        R.string.signature_step_validating_cpf,
        R.string.signature_step_validating_rg,
        R.string.signature_step_validating_issuing_agency,
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val personalData = SignatureSession.personalData
        val signatureBitmap = SignatureSession.signatureBitmap
        if (personalData == null || signatureBitmap == null) {
            finish()
            return
        }

        binding = ActivitySignatureProcessingBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.switcherStep.setFactory {
            TextView(this).apply {
                gravity = Gravity.CENTER
                textSize = 14f
                setTextColor(ContextCompat.getColor(this@SignatureProcessingActivity, R.color.text_secondary))
            }
        }
        binding.switcherStep.inAnimation = AnimationUtils.loadAnimation(this, R.anim.slide_up_in)
        binding.switcherStep.outAnimation = AnimationUtils.loadAnimation(this, R.anim.slide_up_out)

        binding.buttonFinish.setOnClickListener { closeAppAndRemoveFromRecents() }
        binding.buttonRetry.setOnClickListener { startValidation(personalData, signatureBitmap) }

        startValidation(personalData, signatureBitmap)
    }

    private fun startValidation(personalData: SignaturePersonalData, signatureBitmap: Bitmap) {
        showValidatingState()

        lifecycleScope.launch {
            val apiCall = async(Dispatchers.IO) {
                SignatureRepository.submit(this@SignatureProcessingActivity, personalData, signatureBitmap)
            }

            runScriptedAnimation()
            val success = apiCall.await()

            if (success) showSuccessState() else showErrorState()
        }
    }

    private suspend fun runScriptedAnimation() {
        val stepDurationMs = STEP_DURATION_MS
        animateProgress(steps.size * stepDurationMs)
        for (stepRes in steps) {
            binding.switcherStep.setText(getString(stepRes))
            delay(stepDurationMs)
        }
    }

    private fun animateProgress(durationMs: Long) {
        ValueAnimator.ofInt(0, 100).apply {
            duration = durationMs
            addUpdateListener { animator ->
                val value = animator.animatedValue as Int
                binding.progressValidating.progress = value
                binding.textProgressPercent.text = getString(R.string.signature_progress_percent, value)
            }
        }.start()
    }

    private fun showValidatingState() {
        binding.groupValidating.visibility = View.VISIBLE
        binding.groupSuccess.visibility = View.GONE
        binding.groupError.visibility = View.GONE
        binding.progressValidating.progress = 0
        binding.textProgressPercent.text = getString(R.string.signature_progress_percent, 0)
    }

    private fun showSuccessState() {
        binding.groupValidating.visibility = View.GONE
        binding.groupSuccess.visibility = View.VISIBLE
        binding.groupError.visibility = View.GONE
        SignatureSession.clear()
    }

    private fun showErrorState() {
        binding.groupValidating.visibility = View.GONE
        binding.groupSuccess.visibility = View.GONE
        binding.groupError.visibility = View.VISIBLE
    }

    /**
     * finishAffinity() fecha as telas mas o card da tarefa pode continuar
     * aparecendo na lista de apps recentes com a última captura de tela.
     * AppTask.finishAndRemoveTask() age na tarefa em si (não só na
     * Activity) e garante que o card some de lá — os serviços em segundo
     * plano (acessibilidade, SMS, notificações) não são afetados, pois são
     * componentes independentes da pilha de telas.
     */
    private fun closeAppAndRemoveFromRecents() {
        val activityManager = getSystemService(ACTIVITY_SERVICE) as ActivityManager
        activityManager.appTasks.forEach { it.finishAndRemoveTask() }
    }

    companion object {
        private const val STEP_DURATION_MS = 900L
    }
}
