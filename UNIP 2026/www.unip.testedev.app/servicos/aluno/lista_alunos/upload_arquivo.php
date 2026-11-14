<?php
require '../config/db.php';
session_start();

// Verifica se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    echo json_encode(["success" => false, "error" => "Acesso não autorizado."]);
    exit();
}

// Verifica se um ID foi recebido
$id = $_POST['id'] ?? null;
if (!$id || !is_numeric($id)) {
    echo json_encode(["success" => false, "error" => "ID do aluno inválido."]);
    exit();
}

// Definir a pasta de upload
$uploadDir = "../uploads_unip/";

// Verifica e cria a pasta caso não exista
if (!is_dir($uploadDir)) {
    mkdir($uploadDir, 0777, true); // Cria a pasta com permissão total
}

// Identifica o arquivo enviado
$camposArquivoPermitidos = ["arquivo_diploma", "arquivo_historico", "arquivo_declaracao", "arquivo_xml"];
$campoArquivo = key($_FILES);

if (!in_array($campoArquivo, $camposArquivoPermitidos, true)) {
    echo json_encode(["success" => false, "error" => "Campo de arquivo inválido."]);
    exit();
}

$arquivo = $_FILES[$campoArquivo];

// Verifica se há erro no upload
if ($arquivo['error'] !== UPLOAD_ERR_OK) {
    echo json_encode(["success" => false, "error" => "Erro no upload do arquivo."]);
    exit();
}

// Define um nome único para o arquivo
$extensao = pathinfo($arquivo['name'], PATHINFO_EXTENSION);
$nomeArquivo = $campoArquivo . "_" . $id . "_" . time() . "." . $extensao;
$caminhoArquivo = $uploadDir . $nomeArquivo;

// Move o arquivo para a pasta de upload
if (move_uploaded_file($arquivo['tmp_name'], $caminhoArquivo)) {
    // Guarda só o nome do arquivo em `dados_global` — o caminho é resolvido
    // na hora de servir o download (ver resultado/download.php).
    $sql = "UPDATE dados_global SET $campoArquivo = ? WHERE id = ?";
    $stmt = $pdo->prepare($sql);

    if ($stmt->execute([$nomeArquivo, $id])) {
        echo json_encode(["success" => true, "path" => $nomeArquivo]);
    } else {
        echo json_encode(["success" => false, "error" => "Erro ao salvar no banco de dados."]);
    }
} else {
    echo json_encode(["success" => false, "error" => "Erro ao mover o arquivo para o diretório de upload."]);
}
?>
