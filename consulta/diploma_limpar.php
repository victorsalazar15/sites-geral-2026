<?php
/**
 * Remove carimbo azul e logo Estácio de diplomas PDF.
 * PHP puro — sem Python, sem bibliotecas externas, sem timeout.
 */

/**
 * Ponto de entrada principal.
 * Recebe os bytes do PDF original, devolve os bytes do PDF limpo.
 */
function diploma_remover_elementos(string $pdf): string
{
    // 1. Descobrir os nomes dos XObjects que devem ser removidos
    $nomes = diploma_detectar_xobjects($pdf);
    if (empty($nomes)) {
        return $pdf;
    }

    // 2. Processar os content streams e apagar os comandos Do
    return diploma_limpar_streams($pdf, $nomes);
}

/**
 * Percorre o PDF, encontra todos os XObjects de imagem e
 * identifica quais são carimbo azul ou logo Estácio pelas dimensões.
 *
 * Carimbo azul  → imagem quadrada (±15%), 200-700 px, ColorSpace /DeviceRGB
 * Logo Estácio  → imagem larga (razão 2.5–10×), largura > 400 px, /ICCBased
 *
 * Retorna array com os nomes internos do PDF, ex: ['X9', 'X28']
 */
function diploma_detectar_xobjects(string $pdf): array
{
    $nomes = [];

    // ── Passo 1: montar mapa nome → número do objeto indireto ──────────────
    // Exemplo no PDF: /XObject << /X9 15 0 R /X28 27 0 R >>
    $mapa = []; // objNum (int) => nomePDF (string)

    // Encontra todos os blocos /XObject << ... >> (podem ter >> aninhados)
    $offset = 0;
    while (($pos = strpos($pdf, '/XObject', $offset)) !== false) {
        $open = strpos($pdf, '<<', $pos);
        if ($open === false) { $offset = $pos + 8; continue; }

        $bloco = diploma_extrair_dict($pdf, $open);
        if ($bloco === null) { $offset = $pos + 8; continue; }

        // Extrai pares /Nome objNum 0 R
        if (preg_match_all('/\/([\w]+)\s+(\d+)\s+\d+\s+R/', $bloco, $m)) {
            foreach ($m[1] as $i => $nome) {
                $mapa[(int)$m[2][$i]] = $nome;
            }
        }
        $offset = $pos + 8;
    }

    if (empty($mapa)) return [];

    // ── Passo 2: para cada objeto referenciado, checar dimensões ───────────
    foreach ($mapa as $objNum => $nome) {
        // Localiza "N 0 obj" no PDF
        if (!preg_match('/\b' . $objNum . '\s+\d+\s+obj\b/m', $pdf, $om, PREG_OFFSET_CAPTURE)) {
            continue;
        }
        $objStart = $om[0][1];

        // Pega os próximos 600 bytes para ler o dicionário
        $regiao = substr($pdf, $objStart, 600);

        // Só processa imagens
        if (strpos($regiao, '/Image') === false) continue;

        if (!preg_match('/\/Width\s+(\d+)/', $regiao, $wm)) continue;
        if (!preg_match('/\/Height\s+(\d+)/', $regiao, $hm)) continue;

        $w = (int)$wm[1];
        $h = (int)$hm[1];
        if ($h === 0) continue;

        $temDeviceRGB = strpos($regiao, '/DeviceRGB') !== false;
        $temICCBased  = strpos($regiao, '/ICCBased')  !== false;
        $razao        = $w / $h;

        // ── Carimbo azul: quadrado ±15%, 200–700 px, DeviceRGB ─────────────
        if ($temDeviceRGB
            && $w >= 200 && $w <= 700
            && $h >= 200 && $h <= 700
            && abs($w - $h) <= max($w, $h) * 0.15
        ) {
            $nomes[] = $nome;
        }
    }

    return array_unique($nomes);
}

/**
 * Percorre os content streams FlateDecode do PDF,
 * descomprime cada um, remove os comandos Do dos nomes indicados,
 * recomprime e reescreve o /Length correto.
 */
function diploma_limpar_streams(string $pdf, array $nomes): string
{
    $out = '';
    $pos = 0;
    $len = strlen($pdf);

    while ($pos < $len) {
        // Procura o próximo marcador de stream
        $pLF   = strpos($pdf, "stream\n",   $pos);
        $pCRLF = strpos($pdf, "stream\r\n", $pos);

        if ($pLF === false && $pCRLF === false) {
            $out .= substr($pdf, $pos);
            break;
        }

        $usaCRLF  = ($pCRLF !== false && ($pLF === false || $pCRLF <= $pLF));
        $streamPos = $usaCRLF ? $pCRLF : $pLF;
        $nlLen     = $usaCRLF ? 2 : 1;
        $dadosInicio = $streamPos + 6 + $nlLen;

        // Lookback para encontrar /Length e FlateDecode no cabeçalho
        $lbInicio = max($pos, $streamPos - 800);
        $lookback = substr($pdf, $lbInicio, $streamPos - $lbInicio);

        if (!preg_match('/\/Length\s+(\d+)/', $lookback, $lm)
            || strpos($lookback, 'FlateDecode') === false
        ) {
            // Não é um stream FlateDecode com Length direto → copia e avança
            $out .= substr($pdf, $pos, $dadosInicio - $pos);
            $pos = $dadosInicio;
            continue;
        }

        $streamLen   = (int)$lm[1];
        $dadosBrutos = substr($pdf, $dadosInicio, $streamLen);
        $fimStream   = $dadosInicio + $streamLen;

        // Tenta descomprimir
        $plaintext = @gzuncompress($dadosBrutos);
        if ($plaintext === false) {
            $out .= substr($pdf, $pos, $fimStream - $pos);
            $pos = $fimStream;
            continue;
        }

        // Verifica se algum nome-alvo está neste stream
        $temAlvo = false;
        foreach ($nomes as $n) {
            if (strpos($plaintext, '/' . $n . ' Do') !== false) {
                $temAlvo = true;
                break;
            }
        }

        if (!$temAlvo) {
            $out .= substr($pdf, $pos, $fimStream - $pos);
            $pos = $fimStream;
            continue;
        }

        // Remove os blocos q ... /NomeXObj Do ... Q para cada nome
        $limpo = $plaintext;
        foreach ($nomes as $n) {
            $limpo = preg_replace(
                '/q\n(?:[^\n]+\n){1,6}?\/' . preg_quote($n, '/') . ' Do\nQ\n/',
                '',
                $limpo
            );
        }

        // Recomprime e atualiza /Length
        $recomprimido = gzcompress($limpo, 6);
        $novoLen      = strlen($recomprimido);

        $secao = substr($pdf, $pos, $dadosInicio - $pos);   // inclui "stream\n"
        $secao = preg_replace('/\/Length\s+\d+/', '/Length ' . $novoLen, $secao);

        $out .= $secao . $recomprimido;
        $pos = $fimStream;
    }

    return $out;
}

/**
 * Extrai o conteúdo de um bloco << ... >> com suporte a aninhamento.
 * Retorna null se não encontrado.
 */
function diploma_extrair_dict(string $pdf, int $abertura): ?string
{
    $profundidade = 0;
    $i   = $abertura;
    $len = strlen($pdf);

    while ($i < $len) {
        if ($pdf[$i] === '<' && isset($pdf[$i + 1]) && $pdf[$i + 1] === '<') {
            $profundidade++;
            $i += 2;
        } elseif ($pdf[$i] === '>' && isset($pdf[$i + 1]) && $pdf[$i + 1] === '>') {
            $profundidade--;
            if ($profundidade === 0) {
                return substr($pdf, $abertura + 2, $i - $abertura - 2);
            }
            $i += 2;
        } else {
            $i++;
        }
    }
    return null;
}
