<?php
// Funções compartilhadas para consulta/emissão de certificados sobre
// as tabelas `dados_global` (dados principais) e `doc_br` (complementar, ligada por dados_id).

// Prefixo do codigo_consulta decide o tipo do registro.
// Códigos antigos (sem prefixo, formato numérico de 7 dígitos) são tratados como "treinamento".
function tipo_por_codigo(string $codigo): string {
    $codigo = strtoupper(trim($codigo));
    if (strpos($codigo, 'TC-') === 0) {
        return 'tecnico';
    }
    return 'treinamento';
}

// Gera um codigo_consulta único no formato XX-AAAA-XXXXXX (ex.: CF-2026-7K4M2P, TC-2026-5M2K8Q).
function gerar_codigo_consulta(PDO $pdo, string $tipo): string {
    $prefixo = ($tipo === 'tecnico') ? 'TC' : 'CF';
    $ano = date('Y');
    // Sem caracteres ambíguos (0/O, 1/I).
    $alfabeto = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    $tamanhoAlfabeto = strlen($alfabeto);

    do {
        $sufixo = '';
        for ($i = 0; $i < 6; $i++) {
            $sufixo .= $alfabeto[random_int(0, $tamanhoAlfabeto - 1)];
        }
        $codigo = "{$prefixo}-{$ano}-{$sufixo}";

        $stmt = $pdo->prepare("SELECT COUNT(*) FROM dados_global WHERE codigo_consulta = ?");
        $stmt->execute([$codigo]);
        $jaExiste = (int) $stmt->fetchColumn() > 0;
    } while ($jaExiste);

    return $codigo;
}

// Mantém só os dígitos de um CPF (documento_valor é armazenado sem pontuação).
function normalizar_documento_valor(string $documento): string {
    return preg_replace('/\D/', '', $documento) ?? '';
}

// ativo -> vencido (se houver data_validade e ela já passou) -> cancelado (se o status mencionar "cancel").
function situacao_certificado(?string $status, ?string $dataValidade): string {
    $statusNormalizado = strtolower((string) $status);

    if (strpos($statusNormalizado, 'cancel') !== false) {
        return 'cancelado';
    }

    if (!empty($dataValidade)) {
        $timestampValidade = strtotime($dataValidade);
        if ($timestampValidade !== false && $timestampValidade < strtotime('today')) {
            return 'vencido';
        }
    }

    return 'valido';
}

// Formata uma data ISO (AAAA-MM-DD) para dd/mm/AAAA. Retorna string vazia para valores vazios.
function data_br(?string $data): string {
    if (empty($data)) {
        return '';
    }
    $timestamp = strtotime($data);
    if ($timestamp === false) {
        return 'Data inválida';
    }
    return date('d/m/Y', $timestamp);
}

// Busca a linha bruta em dados_global + doc_br pelo codigo_consulta.
// Tolerante a traço e caixa (ex.: "cf20267k4m2p" também encontra "CF-2026-7K4M2P").
function buscar_dados_global(PDO $pdo, string $codigo): ?array {
    $codigoNormalizado = strtoupper(preg_replace('/[^A-Za-z0-9]/', '', $codigo));
    if ($codigoNormalizado === '') {
        return null;
    }

    $stmt = $pdo->prepare("
        SELECT dg.*, db.rg
        FROM dados_global dg
        LEFT JOIN doc_br db ON db.dados_id = dg.id
        WHERE REPLACE(UPPER(dg.codigo_consulta), '-', '') = :codigo
    ");
    $stmt->bindParam(':codigo', $codigoNormalizado, PDO::PARAM_STR);
    $stmt->execute();
    $linha = $stmt->fetch(PDO::FETCH_ASSOC);
    return $linha ?: null;
}

// A data de confirmação é opcional; quando informada, precisa bater com a
// data de colação de grau, de conclusão do curso ou de expedição/registro do diploma.
function data_confere_com_registro(array $linha, string $dataFornecida): bool {
    $dataFornecida = trim($dataFornecida);
    if ($dataFornecida === '') {
        return true;
    }

    $timestampFornecido = strtotime($dataFornecida);
    if ($timestampFornecido === false) {
        return false;
    }
    $dataFornecidaISO = date('Y-m-d', $timestampFornecido);

    $datasAceitas = [
        $linha['data_colecao_grau'] ?? null,
        $linha['data_fim_curso_superior'] ?? null,
        $linha['data_expedicao'] ?? null,
    ];

    foreach ($datasAceitas as $data) {
        if (!empty($data) && date('Y-m-d', strtotime($data)) === $dataFornecidaISO) {
            return true;
        }
    }

    return false;
}

// Converte a linha bruta do banco num formato comum para alimentar os painéis de resultado.
function mapear_linha_dados_global(array $linha): array {
    $tipo = tipo_por_codigo($linha['codigo_consulta']);

    return [
        'codigo_consulta' => $linha['codigo_consulta'],
        'tipo' => $tipo,
        'situacao' => situacao_certificado($linha['status_diploma'] ?? null, $linha['data_validade'] ?? null),
        'status_diploma' => $linha['status_diploma'],
        'motivo' => $linha['motivo_cancelamento'] ?? null,
        'titular' => [
            'nome_completo' => $linha['nome_completo'],
            'documento_valor' => $linha['documento_valor'],
            'data_nascimento' => data_br($linha['data_nascimento']),
            'cidade_nascimento' => $linha['cidade_nascimento'],
            'sexo' => $linha['sexo'],
            'rg' => $linha['rg'],
        ],
        'curso' => [
            'nome_curso' => $linha['nome_curso'],
            'data_inicio' => data_br($linha['data_inicio']),
            'data_fim' => data_br($linha['data_fim_curso_superior']),
            'data_colecao_grau' => empty($linha['data_colecao_grau']) ? null : data_br($linha['data_colecao_grau']),
            'data_expedicao' => data_br($linha['data_expedicao']),
            'data_validade' => empty($linha['data_validade']) ? null : data_br($linha['data_validade']),
            'reconhecimento_mec_curso' => $linha['reconhecimento_mec_curso'] ?: null,
        ],
        'instituicao' => [
            'nome_instituicao' => $linha['nome_instituicao'],
            'endereco_instituicao' => $linha['endereco_instituicao'],
            'reconhecimento_mec_instituicao' => $linha['reconhecimento_mec_instituicao'] ?: null,
        ],
        'documentos' => [
            'arquivo_diploma' => $linha['arquivo_diploma'] ?: null,
            'arquivo_historico' => $linha['arquivo_historico'] ?: null,
            'arquivo_declaracao' => $linha['arquivo_declaracao'] ?: null,
            'arquivo_xml' => $linha['arquivo_xml'] ?: null,
        ],
    ];
}
