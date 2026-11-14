<?php
include '../../public/functions/db.php';

// Iniciar a sessão
session_start();

// Verificar se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    header("Location: ../../page_privada/login.php");
    exit();
}

// Verifica se um ID foi passado na URL
if (isset($_GET['id']) && is_numeric($_GET['id'])) {
    $id = $_GET['id'];

    // Preparar a consulta para excluir o registro
    $query = "DELETE FROM senai_alunos WHERE id = ?";
    $stmt = $conn->prepare($query);
    if ($stmt) {
        $stmt->bind_param("i", $id);
        if ($stmt->execute()) {
            $msg = "Registro excluído com sucesso!";
        } else {
            $msg = "Erro ao excluir o registro.";
        }
    } else {
        $msg = "Erro na preparação da consulta.";
    }
} else {
    $msg = "ID inválido ou não fornecido.";
}

// Redireciona de volta para a página principal com a mensagem
header("Location: index.php?msg=" . urlencode($msg));
exit();
?>
