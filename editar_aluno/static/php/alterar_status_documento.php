<?php
include '../public/functions/db.php';

if ($_SERVER["REQUEST_METHOD"] == "POST") {
    $user_id = $_POST["user_id"];
    $documento = $_POST["documento"];
    $acao = $_POST["acao"];

    // Definir os nomes das colunas
    $coluna_ativa = $documento;
    $coluna_inativa = $documento . "_inativa";

    if ($acao == "ativar") {
        // Copia o valor da coluna inativa para a ativa e depois limpa a inativa
        $sql = "UPDATE users SET $coluna_ativa = (SELECT tmp.$coluna_inativa FROM (SELECT * FROM users) AS tmp WHERE tmp.id = ?), $coluna_inativa = NULL WHERE id = ?";
    } elseif ($acao == "desativar") {
        // Copia o valor da coluna ativa para a inativa e depois limpa a ativa
        $sql = "UPDATE users SET $coluna_inativa = (SELECT tmp.$coluna_ativa FROM (SELECT * FROM users) AS tmp WHERE tmp.id = ?), $coluna_ativa = NULL WHERE id = ?";
    } else {
        echo "Ação inválida!";
        exit;
    }

    $stmt = $conn->prepare($sql);
    $stmt->bind_param("ii", $user_id, $user_id); // Precisamos passar o ID duas vezes

    if ($stmt->execute()) {
        echo "Documento atualizado com sucesso!";
    } else {
        echo "Erro ao atualizar o documento.";
    }

    $stmt->close();
}
?>
