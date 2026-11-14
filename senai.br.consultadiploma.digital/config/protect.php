<?php
session_start();

// Define o tempo de inatividade (20 minutos)
$tempo_inatividade = 20 * 60; // 20 minutos em segundos

// Verifica se a sessão de autenticação existe
if (!isset($_SESSION['autenticado']) || $_SESSION['autenticado'] !== true) {
    header('Location: ../dashboard/login.php');
    exit();
}

// Verifica a inatividade
if (isset($_SESSION['ultimo_acesso'])) {
    $tempo_passado = time() - $_SESSION['ultimo_acesso'];

    if ($tempo_passado > $tempo_inatividade) {
        session_destroy(); // Destroi a sessão
        header('Location: ../dashboard/login.php'); // Redireciona para o login
        exit();
    }
}

// Atualiza o tempo do último acesso
$_SESSION['ultimo_acesso'] = time();
?>
