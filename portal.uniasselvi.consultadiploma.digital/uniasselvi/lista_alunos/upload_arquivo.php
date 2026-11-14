<?php
require dirname(__DIR__, 3) . '/arquivos_privados/config/db.php';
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
$uploadDir = "../uploads_uniasselvi/";

// Verifica e cria a pasta caso não exista
if (!is_dir($uploadDir)) {
    mkdir($uploadDir, 0777, true); // Cria a pasta com permissão total
}

// Identifica o arquivo enviado
$campoArquivo = key($_FILES);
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
    // Atualiza a tabela `uniasselvi_alunos` com o caminho do arquivo
    $sql = "UPDATE uniasselvi_alunos SET $campoArquivo = ? WHERE id = ?";
    $stmt = $pdo->prepare($sql);
    
    if ($stmt->execute([$caminhoArquivo, $id])) {
        echo json_encode(["success" => true, "path" => $caminhoArquivo]);
    } else {
        echo json_encode(["success" => false, "error" => "Erro ao salvar no banco de dados."]);
    }
} else {
    echo json_encode(["success" => false, "error" => "Erro ao mover o arquivo para o diretório de upload."]);
}
?>
