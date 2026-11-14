<?php
// Iniciar sessão se ainda não estiver iniciada
if (session_status() === PHP_SESSION_NONE) {
    session_start();
}

// Verificar se o usuário está logado e tem permissão de acesso
if (!isset($_SESSION['super_admin_id']) && !isset($_SESSION['adm_id']) && !isset($_SESSION['funcionario_id'])) {
    header('Location: ../../page_privada/login.php'); // Redireciona para login se não estiver autenticado
    exit();
}

// Incluir conexão com o banco de dados
require __DIR__ . '/../config/db.php';
?>

<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Painel de Registro</title>
    <link rel="stylesheet" href="../assets/css/styles_criar_registro.css">
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
</head>
<body>

<!-- 🔔 Notificação Personalizada -->
<div id="notification" class="notification hidden"></div>

<!-- POPUP PARA CONFIRMAR O REGISTRO -->
<div id="popupConfirmacaoRegistro" class="popup hidden">
    <div class="popup-content">
        <h3>Confirmar Registro</h3>
        <p>Tem certeza de que deseja registrar este aluno?</p>
        <div class="popup-buttons">
            <button id="confirmarEnvioRegistro" class="btn-confirm">Sim</button>
            <button id="cancelarEnvioRegistro" class="btn-cancel">Cancelar</button>
        </div>
    </div>
</div>

<!-- POPUP PARA CONFIRMAÇÃO DO REGISTRO COM O CÓDIGO -->
<div id="popupRegistroSucesso" class="popup hidden">
    <div class="popup-content">
        <h3>Registro Salvo com Sucesso! ✅</h3>
        <p>O Código de Consulta é:</p>
        <div class="codigo-consulta-container">
            <span id="codigoConsulta"></span>
            <button onclick="copiarCodigoConsulta()">📋 Copiar</button>
        </div>
        <div class="popup-buttons">
            <button onclick="fecharPopupRegistro()">Fechar</button>
        </div>
    </div>
</div>

<div class="container">

<a href="javascript:history.back()">
        <button style="background-color: #35af00; color: white; border: none; padding: 10px 20px; border-radius: 5px;">
            <i class="fas fa-arrow-left"></i> Voltar
        </button>
    </a>

    <h2>Registrar Aluno</h2>

    <!-- Formulário de Registro -->
    <form id="registroForm" action="salvar_registro.php" method="POST" enctype="multipart/form-data" class="form-container">

        <!-- 🔹 Primeira Coluna -->
        <div class="form-box">
            <label>Nome:</label>
            <input type="text" name="nome_completo" required>

            <label>Naturalidade:</label>
            <input type="text" name="cidade_nascimento" required>

            <label>CPF:</label>
            <input type="text" name="documento_valor" id="cpf" required>

            <label>RG:</label>
            <input type="text" name="rg" required>

            <label>Data de Nascimento:</label>
            <input type="date" name="data_nascimento" required>

            <label>Sexo:</label>
            <select name="sexo" required>
                <option value="Masculino">Masculino</option>
                <option value="Feminino">Feminino</option>
                <option value="Outro">Outro</option>
            </select>
        </div>

        <!-- 🔹 Segunda Coluna -->
        <div class="form-box">
            <label>Tipo de Registro:</label>
            <select name="tipo_registro" required>
                <option value="treinamento">Treinamento / Curso Superior</option>
                <option value="tecnico">Técnico</option>
            </select>

            <label>Status do Registro:</label>
            <select name="status_diploma" required>
                <option value="Ativo">Ativo</option>
                <option value="Pendente">Pendente</option>
            </select>

            <label>Nome do Curso:</label>
            <input type="text" name="nome_curso" required>

            <label>Reconhecimento MEC do Curso (deixe em branco para treinamentos livres):</label>
            <textarea name="reconhecimento_mec_curso"></textarea>

            <label>Endereço da Instituição:</label>
            <textarea name="endereco_instituicao" required></textarea>

            <label>Nome da Instituição:</label>
            <input type="text" name="nome_instituicao" required>

            <label>Reconhecimento MEC da Instituição (deixe em branco se não houver):</label>
            <textarea name="reconhecimento_mec_instituicao"></textarea>
        </div>

        <!-- 🔹 Terceira Coluna -->
        <div class="form-box">
            <label>Data de Início do Curso:</label>
            <input type="date" name="data_inicio">

            <label>Data de Conclusão do Curso:</label>
            <input type="date" name="data_fim_curso_superior">

            <label>Data da Colação de Grau:</label>
            <input type="date" name="data_colecao_grau">

            <label>Data de Expedição do Diploma:</label>
            <input type="date" name="data_expedicao">

            <label>Data de Validade (deixe em branco se não expira):</label>
            <input type="date" name="data_validade">

            <label>Arquivo do Diploma (PDF):</label>
            <input type="file" name="arquivo_diploma" accept=".pdf">

            <label>Arquivo do Histórico (PDF):</label>
            <input type="file" name="arquivo_historico" accept=".pdf">

            <label>Arquivo da Declaração (PDF):</label>
            <input type="file" name="arquivo_declaracao" accept=".pdf">

            <label>Arquivo XML:</label>
            <input type="file" name="arquivo_xml" accept=".xml">
        </div>

        <!-- 🔹 Botão de Envio -->
        <button type="submit">Registrar</button>
    </form>
</div>

<script src="../assets/js/scripts_criar_registro.js"></script>
</body>
</html>
