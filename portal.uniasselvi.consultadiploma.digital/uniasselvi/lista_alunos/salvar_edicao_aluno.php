<?php
require dirname(__DIR__, 3) . '/arquivos_privados/config/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    die(json_encode(["success" => false, "error" => "Método inválido"]));
}

$id = $_POST['id'] ?? null;

// Verifica se o ID foi recebido corretamente
if (!$id || !is_numeric($id)) {
    die(json_encode(["success" => false, "error" => "ID inválido"]));
}

$camposPermitidos = [
    "nome", "cpf", "rg", "data_nascimento", "naturalidade",
    "sexo", "status_registro", "nome_curso", "reconhecimento_mec",
    "endereco_instituicao", "nome_instituicao", "reconhecimento_mec_instituicao",
    "data_inicio", "data_conclusao", "data_colecao_grau", "data_expedicao", "codigo_consulta"
];

$dadosAtualizar = [];
$valores = [];

foreach ($camposPermitidos as $campo) {
    if (isset($_POST[$campo]) && $_POST[$campo] !== '') {
        // Se o campo for uma data, converte para formato SQL
        if (strpos($campo, 'data') !== false) {
            $dataFormatada = date("Y-m-d", strtotime(str_replace('/', '-', $_POST[$campo])));
            $dadosAtualizar[] = "$campo = ?";
            $valores[] = $dataFormatada;
        } else {
            $dadosAtualizar[] = "$campo = ?";
            $valores[] = $_POST[$campo];
        }
    }
}

if (empty($dadosAtualizar)) {
    die(json_encode(["success" => false, "error" => "Nenhuma alteração feita"]));
}

// Adiciona o ID para a condição WHERE
$valores[] = $id;

// Monta a query de atualização
$sql = "UPDATE uniasselvi_alunos SET " . implode(", ", $dadosAtualizar) . " WHERE id = ?";
$stmt = $pdo->prepare($sql);
$sucesso = $stmt->execute($valores);

if ($sucesso) {
    echo json_encode(["success" => true, "reload" => true]);
} else {
    echo json_encode(["success" => false, "error" => "Erro ao atualizar banco de dados"]);
}
?>
