<?php
require __DIR__ . '/../config/db.php';
require __DIR__ . '/../inc/certificados.php';

$camposPermitidos = ['arquivo_diploma', 'arquivo_historico', 'arquivo_declaracao', 'arquivo_xml'];

$codigo = isset($_GET['codigo']) ? trim($_GET['codigo']) : '';
$campo = $_GET['campo'] ?? '';

if ($codigo === '' || !in_array($campo, $camposPermitidos, true)) {
    http_response_code(404);
    exit('Arquivo não encontrado.');
}

$linha = buscar_dados_global($pdo, $codigo);
if (!$linha || empty($linha[$campo])) {
    http_response_code(404);
    exit('Arquivo não encontrado.');
}

// Guarda-se só o nome do arquivo no banco; basename() também protege
// contra valores antigos que ainda tenham o caminho completo.
$nomeArquivo = basename($linha[$campo]);

$localServer = $_SERVER['SERVER_NAME'] === 'localhost';
$uploadPath = $localServer ? '../uploads_unip/' : 'https://painel.diretordiploma.com/UNIP/uploads_unip/';

header('Location: ' . $uploadPath . rawurlencode($nomeArquivo));
exit();
