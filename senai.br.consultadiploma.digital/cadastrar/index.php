<?php
include '../../public/functions/db.php';

// Iniciar a sessão
session_start();

// Verificar se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    header("Location: ../../page_privada/login.php");
    exit();
}

// Verificar se é um administrador
$isAdm = isset($_SESSION['adm_id']);
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Cadastro de Certificado</title>
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
<style>
    body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Segoe UI Symbol", "Noto Color Emoji";
    font-size: 1rem;
    font-weight: 400;
    line-height: 1.5;
    color: #ffffff;
    text-align: left;
    background-color: #313131;
}

.bg-light {
    background-color: #393939 !important;
}

.form-control {
    display: block;
    width: 100%;
    height: calc(1.5em + .75rem + 2px);
    padding: .375rem .75rem;
    font-size: 1rem;
    font-weight: 400;
    line-height: 1.5;
    color: #495057;
    background-color: #b3b3b3;
    background-clip: padding-box;
    border: 1px solid #ced4da;
    border-radius: .25rem;
    transition: border-color .15sease-in-out, box-shadow .15sease-in-out;
    color: #000000;
}
</style>

</head>
<body>
    <div class="container mt-5">
    <a href="javascript:history.back()">
    <button style="background-color: #35af00; color: white; border: none; padding: 10px 20px; border-radius: 5px;">
        <i class="fas fa-arrow-left"></i> Voltar
    </button>
</a>

        <h2 class="text-center mb-4">Cadastro de Certificado - SENAI</h2>
        <form action="processar_cadastro.php" method="POST" enctype="multipart/form-data" class="border p-4 shadow-sm bg-light rounded">
            <h4>Dados Pessoais</h4>
            <div class="form-group">
                <label>Nome completo:</label>
                <input type="text" name="nome_completo" class="form-control" required>
            </div>
            <div class="form-group">
                <label>Data de nascimento:</label>
                <input type="date" name="nascimento" class="form-control" required>
            </div>
            <div class="form-group">
                <label>Cidade de nascimento:</label>
                <input type="text" name="cidade_nascimento" class="form-control" required>
            </div>
            <div class="form-group">
                <label>RG:</label>
                <input type="text" name="rg" class="form-control" required>
            </div>
            <div class="form-group">
                <label>CPF:</label>
                <input type="text" name="cpf" class="form-control" required>
            </div>
            <div class="form-group">
                <label>Órgão expedidor:</label>
                <input type="text" name="orgao_expedidor" class="form-control">
            </div>
            <div class="form-group">
                <label>Pai e Mãe:</label>
                <input type="text" name="pai_mae" class="form-control">
            </div>
            <div class="form-group">
                <label>Título de eleitor:</label>
                <input type="text" name="titulo_eleitor" class="form-control">
            </div>

            <h4 class="mt-4">Dados do Curso</h4>
            <div class="form-group">
                <label>Nome do Curso:</label>
                <input type="text" name="nome_curso" class="form-control" required>
            </div>
            <div class="form-group">
                <label>Data de conclusão do curso:</label>
                <input type="date" name="data_conclusao" class="form-control" required>
            </div>
            <div class="form-group">
                <label>Cidade da conclusão do curso:</label>
                <input type="text" name="cidade_conclusao" class="form-control">
            </div>
            <div class="form-group">
                <label>Nome da escola do ensino médio:</label>
                <input type="text" name="escola_ensino_medio" class="form-control">
            </div>
            <div class="form-group">
                <label>Data de conclusão do ensino médio:</label>
                <input type="date" name="data_conclusao_medio" class="form-control">
            </div>

            <h4 class="mt-4">Uploads</h4>
            <div class="form-group">
                <label>Foto 3x4:</label>
                <input type="file" name="foto_3x4" class="form-control-file" accept="image/*" required>
            </div>
            <div class="form-group">
                <label>Assinatura (Foto):</label>
                <input type="file" name="assinatura" class="form-control-file" accept="image/*" required>
            </div>

            <button type="submit" class="btn btn-success btn-block mt-4">Cadastrar</button>
        </form>
    </div>
</body>
</html>
