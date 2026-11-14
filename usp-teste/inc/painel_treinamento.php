<?php
declare(strict_types=1);

/**
 * Painel de resultado para diplomas de curso superior. Incluído por
 * index.php quando $cert['tipo'] === 'treinamento'. Espera $cert e
 * $situacao em escopo.
 *
 * Campos e downloads iguais aos de resultado.html do projeto de consulta de
 * diploma — vêm das colunas de dados_global/doc_br (ver
 * inc/certificados.php e _secreta/schema.sql).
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
          <dt>Curso superior</dt>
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
          <dt>Colação</dt>
          <dd><?= e(data_br($cert['data_colacao'] ?? null)) ?></dd>
        </div>
        <div class="dado">
          <dt>Expedição</dt>
          <dd><?= e(data_br($cert['data_expedicao'] ?? null)) ?></dd>
        </div>
<?php if (!empty($cert['validade'])): ?>
        <div class="dado">
          <dt>Válido até</dt>
          <dd><?= e(data_br($cert['validade'])) ?></dd>
        </div>
<?php endif; ?>
        <div class="dado dado-largo">
          <dt>Reconhecimento MEC do curso</dt>
          <dd><?= e((string) ($cert['reconhecimento_mec_curso'] ?? '')) ?: '—' ?></dd>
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

<?php
      $downloads = [
          'xml'         => ['rotulo' => 'Baixar XML',         'arquivo' => $cert['arquivo_xml'] ?? null],
          'diploma'     => ['rotulo' => 'Baixar Diploma',     'arquivo' => $cert['arquivo_diploma'] ?? null],
          'historico'   => ['rotulo' => 'Baixar Histórico',   'arquivo' => $cert['arquivo_historico'] ?? null],
          'declaracao'  => ['rotulo' => 'Baixar Declaração',  'arquivo' => $cert['arquivo_declaracao'] ?? null],
      ];
      $downloadsDisponiveis = array_filter($downloads, static fn (array $item): bool => !empty($item['arquivo']));
?>
<?php if ($downloadsDisponiveis !== []): ?>
      <div class="downloads">
<?php foreach ($downloadsDisponiveis as $tipo => $item): ?>
        <a class="btn btn-secundario" href="download.php?arquivo=<?= urlencode((string) $item['arquivo']) ?>&tipo=<?= urlencode($tipo) ?>">
          <?= e($item['rotulo']) ?>
        </a>
<?php endforeach; ?>
      </div>
<?php endif; ?>
