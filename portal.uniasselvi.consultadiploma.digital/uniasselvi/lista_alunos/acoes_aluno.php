<?php
require dirname(__DIR__, 3) . '/arquivos_privados/config/db.php';

header('Content-Type: application/json'); // Garante que a resposta seja JSON

if (!isset($_GET['id']) || !isset($_GET['acao'])) {
    echo json_encode(["success" => false, "error" => "Ação inválida."]);
    exit();
}

$id = intval($_GET['id']);
$acao = $_GET['acao'];

try {
    if ($acao == 'ativar') {
        $sql = "UPDATE uniasselvi_alunos SET status_registro = 'Ativo' WHERE id = ?";
    } elseif ($acao == 'desativar') {
        $novoCodigoConsulta = uniqid();
        $sql = "UPDATE uniasselvi_alunos SET status_registro = 'Inativo', codigo_consulta = ? WHERE id = ?";
    } elseif ($acao == 'excluir') {
        $sql = "DELETE FROM uniasselvi_alunos WHERE id = ?";
    } else {
        echo json_encode(["success" => false, "error" => "Ação inválida."]);
        exit();
    }

    $stmt = $pdo->prepare($sql);
    
    if ($acao == 'desativar') {
        $sucesso = $stmt->execute([$novoCodigoConsulta, $id]);
    } else {
        $sucesso = $stmt->execute([$id]);
    }

    if ($sucesso) {
        echo json_encode(["success" => true, "acao" => $acao]);
    } else {
        echo json_encode(["success" => false, "error" => "Erro ao executar ação no banco de dados."]);
    }
} catch (Exception $e) {
    echo json_encode(["success" => false, "error" => $e->getMessage()]);
}
exit();
