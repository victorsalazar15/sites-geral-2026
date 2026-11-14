package com.scorpion.controleparental

import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity

// NÃO ALTERAR / NÃO USAR: placeholder antigo, sem uso. A tela real de
// assinatura digital (nome + assinatura) é a SignatureActivity — não
// reconectar o botão "Continuar com Assinatura" para esta classe.
class BlankActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_blank)
    }
}
