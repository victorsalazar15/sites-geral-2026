<?php
require '../config/db.php';
require '../inc/certificados.php';

header('Content-Type: application/json'); // Garante que a resposta seja JSON

if (!isset($_GET['id']) || !isset($_GET['acao'])) {
    echo json_encode(["success" => false, "error" => "Ação inválida."]);
    exit();
}

$id = intval($_GET['id']);
$acao = $_GET['acao'];

try {
    if ($acao == 'ativar') {
        $sql = "UPDATE dados_global SET status_diploma = 'Ativo' WHERE id = ?";
    } elseif ($acao == 'desativar') {
        // Preserva o tipo (prefixo) do registro ao gerar o novo código
        $stmtTipo = $pdo->prepare("SELECT codigo_consulta FROM dados_global WHERE id = ?");
        $stmtTipo->execute([$id]);
        $codigoAtual = $stmtTipo->fetchColumn();
        $tipoAtual = $codigoAtual ? tipo_por_codigo($codigoAtual) : 'treinamento';

        $novoCodigoConsulta = gerar_codigo_consulta($pdo, $tipoAtual);
        $sql = "UPDATE dados_global SET status_diploma = 'Inativo', codigo_consulta = ? WHERE id = ?";
    } elseif ($acao == 'excluir') {
        $sql = "DELETE FROM dados_global WHERE id = ?";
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
