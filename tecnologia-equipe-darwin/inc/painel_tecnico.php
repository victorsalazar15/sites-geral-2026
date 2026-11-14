<?php
declare(strict_types=1);

/**
 * Painel de resultado para cursos técnicos. Incluído por index.php quando
 * $cert['tipo'] === 'tecnico'. Espera $cert e $situacao em escopo.
 *
 * Campos e download iguais aos de resultado_tec.html do projeto de consulta
 * de diploma — vêm das colunas de dados_global/doc_br (ver
 * inc/certificados.php e _secreta/schema.sql). Diferente do painel de
 * treinamento (inc/painel_treinamento.php): sem colação nem reconhecimento
 * MEC do curso, e só um arquivo para download (o certificado).
 */
?>
      <dl class="dados">
        <div class="dado dado-largo">
          <dt>Titular</dt>
          <dd><?= e((string) $cert['titular']) ?></dd>
        </div>
        <div class="dado">
          <dt>CPF</dt>
          <dd class="mono"><?= e(mascarar_cpf((string) $cert['cpf'])) ?></dd>
        </div>
        <div class="dado">
          <dt>RG</dt>
          <dd class="mono"><?= e((string) ($cert['rg'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado">
          <dt>Data de nascimento</dt>
          <dd><?= e(data_br($cert['data_nascimento'] ?? null)) ?></dd>
        </div>
        <div class="dado">
          <dt>Naturalidade</dt>
          <dd><?= e((string) ($cert['naturalidade'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado">
          <dt>Sexo</dt>
          <dd><?= e((string) ($cert['sexo'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado dado-largo">
          <dt>Curso técnico</dt>
          <dd><?= e((string) $cert['curso']) ?></dd>
        </div>
        <div class="dado">
          <dt>Início</dt>
          <dd><?= e(data_br($cert['data_inicio'] ?? null)) ?></dd>
        </div>
        <div class="dado">
          <dt>Conclusão</dt>
          <dd><?= e(data_br($cert['data_fim'] ?? null)) ?></dd>
        </div>
        <div class="dado">
          <dt>Expedição</dt>
          <dd><?= e(data_br($cert['data_expedicao'] ?? null)) ?></dd>
        </div>
        <div class="dado dado-largo">
          <dt>Instituição emissora</dt>
          <dd><?= e((string) ($cert['nome_instituicao'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado dado-largo">
          <dt>Endereço da instituição</dt>
          <dd><?= e((string) ($cert['endereco_instituicao'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado dado-largo">
          <dt>Reconhecimento MEC da instituição</dt>
          <dd><?= e((string) ($cert['reconhecimento_mec_instituicao'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado">
          <dt>Status do registro</dt>
          <dd><?= e((string) ($cert['status_registro'] ?? '')) ?: '—' ?></dd>
        </div>
        <div class="dado">
          <dt>Código de validação</dt>
          <dd class="mono"><?= e((string) $cert['codigo']) ?></dd>
        </div>
      </dl>

<?php if (!empty($cert['arquivo_diploma'])): ?>
      <div class="downloads">
        <a class="btn btn-secundario" href="download.php?arquivo=<?= urlencode((string) $cert['arquivo_diploma']) ?>&tipo=certificado">
          Baixar Certificado
        </a>
      </div>
<?php endif; ?>
