<?php
require '../config/db.php';
require '../inc/certificados.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    die(json_encode(["success" => false, "error" => "Método inválido"]));
}

$id = $_POST['id'] ?? null;

// Verifica se o ID foi recebido corretamente
if (!$id || !is_numeric($id)) {
    die(json_encode(["success" => false, "error" => "ID inválido"]));
}

$camposPermitidosGlobal = [
    "nome_completo", "documento_valor", "data_nascimento", "cidade_nascimento",
    "sexo", "status_diploma", "motivo_cancelamento", "nome_curso", "reconhecimento_mec_curso",
    "endereco_instituicao", "nome_instituicao", "reconhecimento_mec_instituicao",
    "data_inicio", "data_fim_curso_superior", "data_colecao_grau", "data_expedicao",
    "data_validade", "codigo_consulta"
];
$camposPermitidosDoc = ["rg"];

function formatarValorCampo($campo, $valor) {
    if ($campo === 'documento_valor') {
        return normalizar_documento_valor($valor);
    }
    if (strpos($campo, 'data') !== false) {
        return date("Y-m-d", strtotime(str_replace('/', '-', $valor)));
    }
    return $valor;
}

$dadosAtualizar = [];
$valores = [];

foreach ($camposPermitidosGlobal as $campo) {
    if (isset($_POST[$campo]) && $_POST[$campo] !== '') {
        $dadosAtualizar[] = "$campo = ?";
        $valores[] = formatarValorCampo($campo, $_POST[$campo]);
    }
}

$dadosAtualizarDoc = [];
$valoresDoc = [];

foreach ($camposPermitidosDoc as $campo) {
    if (isset($_POST[$campo]) && $_POST[$campo] !== '') {
        $dadosAtualizarDoc[] = "$campo = ?";
        $valoresDoc[] = formatarValorCampo($campo, $_POST[$campo]);
    }
}

if (empty($dadosAtualizar) && empty($dadosAtualizarDoc)) {
    die(json_encode(["success" => false, "error" => "Nenhuma alteração feita"]));
}

try {
    $pdo->beginTransaction();

    if (!empty($dadosAtualizar)) {
        $valores[] = $id;
        $sql = "UPDATE dados_global SET " . implode(", ", $dadosAtualizar) . " WHERE id = ?";
        $stmt = $pdo->prepare($sql);
        $stmt->execute($valores);
    }

    if (!empty($dadosAtualizarDoc)) {
        // doc_br é ligada a dados_global por dados_id; garante a linha antes de atualizar
        $stmtInsertDoc = $pdo->prepare("INSERT IGNORE INTO doc_br (dados_id) VALUES (?)");
        $stmtInsertDoc->execute([$id]);

        $valoresDoc[] = $id;
        $sqlDoc = "UPDATE doc_br SET " . implode(", ", $dadosAtualizarDoc) . " WHERE dados_id = ?";
        $stmtDoc = $pdo->prepare($sqlDoc);
        $stmtDoc->execute($valoresDoc);
    }

    $pdo->commit();
    echo json_encode(["success" => true, "reload" => true]);
} catch (PDOException $e) {
    if ($pdo->inTransaction()) {
        $pdo->rollBack();
    }
    echo json_encode(["success" => false, "error" => "Erro ao atualizar banco de dados"]);
}
?>
