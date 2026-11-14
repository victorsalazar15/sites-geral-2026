<?php
declare(strict_types=1);

/**
 * Download dos arquivos do certificado/diploma (XML, diploma, historico,
 * declaracao), equivalente a rota /download do projeto de consulta de
 * diploma.
 *
 * basename() descarta qualquer parte de diretorio do parametro "arquivo":
 * sem isso, um valor como "../../inc/db.php" escaparia das pastas permitidas.
 */

require __DIR__ . '/inc/helpers.php';

/**
 * Onde procurar o arquivo, em ordem.
 *
 * Quem recebe os uploads e o painel dash: ele grava os PDFs na propria pasta
 * static/uploads/ e salva esse caminho no banco (dados_global.arquivo_diploma,
 * no formato "/static/uploads/CODIGO_diploma.pdf"). A pasta uploads/ local
 * pode estar vazia -- o fallback vai ao diretorio central do dashboard.
 */
const PASTAS_ARQUIVOS = [
    __DIR__ . '/uploads/',
    '/www/dash.diretordiploma.com/static/uploads/',
];

$arquivo = (string) ($_GET['arquivo'] ?? '');
$tipo    = (string) ($_GET['tipo'] ?? '');

if ($arquivo === '' || $tipo === '') {
    http_response_code(400);
    exit('Parametros ausentes.');
}

$nomeArquivo = basename($arquivo);
$caminho     = '';

if ($nomeArquivo !== '' && $nomeArquivo !== '.' && $nomeArquivo !== '..') {
    foreach (PASTAS_ARQUIVOS as $pasta) {
        $tentativa = $pasta . $nomeArquivo;
        if (is_file($tentativa) && is_readable($tentativa)) {
            $caminho = $tentativa;
            break;
        }
    }
}

if ($caminho === '') {
    http_response_code(404);
    exit('Arquivo nao encontrado.');
}

$tipoSeguro = preg_replace('/[^A-Za-z0-9_-]/', '', $tipo) ?? '';
$nomeSaida  = ($tipoSeguro !== '' ? $tipoSeguro . '_' : '') . $nomeArquivo;

header('Content-Type: application/octet-stream');
header('Content-Disposition: attachment; filename="' . $nomeSaida . '"');
header('Content-Length: ' . (string) filesize($caminho));
header('X-Content-Type-Options: nosniff');
header('Cache-Control: no-store');

readfile($caminho);
exit;
