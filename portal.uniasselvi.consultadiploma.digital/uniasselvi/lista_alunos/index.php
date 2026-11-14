<?php
require dirname(__DIR__, 3) . '/arquivos_privados/config/db.php';
session_start();

// Verifica se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    header("Location: ../../page_privada/login.php");
    exit();
}

// Buscar todos os alunos cadastrados
$sql = "SELECT id, nome, nome_curso, nome_instituicao, status_registro FROM uniasselvi_alunos ORDER BY id DESC";
$result = $pdo->query($sql);
$alunos = $result->fetchAll(PDO::FETCH_ASSOC);
?>

<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Lista de Alunos</title>
    <link rel="stylesheet" href="../assets/css/styles_lista_alunos.css">
    <script src="https://kit.fontawesome.com/a076d05399.js" crossorigin="anonymous"></script>
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
</head>
<body>

<!-- 🔔 Notificação Personalizada -->
<div id="notification" class="notification hidden"></div>

<div class="container">
    <a href="javascript:history.back()">
        <button style="background-color: #35af00; color: white; border: none; padding: 10px 20px; border-radius: 5px;">
            <i class="fas fa-arrow-left"></i> Voltar
        </button>
    </a>

    <h2>Lista de Alunos Cadastrados</h2>

    <!-- 🔍 Barra de Pesquisa -->
    <div class="search-container">
        <form onsubmit="return false;" class="search-form">
            <input type="search" id="searchBox" placeholder="Pesquisar aluno..." 
                oninput="filtrarAlunos()" 
                autocomplete="off" 
                spellcheck="false"
                name="pesquisa"
                aria-label="Pesquisar alunos">
            <button type="button"><i class="fas fa-search"></i></button>
        </form>
    </div>

    <table id="alunosTable">
        <thead>
            <tr>
                <th>ID</th>
                <th>Nome</th>
                <th>Curso</th>
                <th>Instituição</th>
                <th>Status</th>
                <th>Ações</th>
            </tr>
        </thead>
        <tbody>
            <?php foreach ($alunos as $aluno) { ?>
                <tr data-row-id="<?php echo $aluno['id']; ?>">
                    <td><?php echo $aluno['id']; ?></td>
                    <td><?php echo htmlspecialchars($aluno['nome']); ?></td>
                    <td><?php echo htmlspecialchars($aluno['nome_curso']); ?></td>
                    <td><?php echo htmlspecialchars($aluno['nome_instituicao']); ?></td>
                    <td data-status-id="<?php echo $aluno['id']; ?>" class="<?php echo ($aluno['status_registro'] == 'Ativo') ? 'ativo' : 'inativo'; ?>">
                        <?php echo htmlspecialchars($aluno['status_registro']); ?>
                    </td>
                    <td>
                        <!-- Botão Editar -->
                        <a href="editar_aluno.php?id=<?php echo $aluno['id']; ?>" class="btn btn-edit">✏️ Editar</a>

                        <!-- Botão Ativar/Desativar -->
                        <?php if ($aluno['status_registro'] == 'Ativo') { ?>
                            <button class="btn btn-desativar" data-id="<?php echo $aluno['id']; ?>" onclick="confirmarAcao(<?php echo $aluno['id']; ?>, 'desativar')">🔴 Desativar</button>
                        <?php } else { ?>
                            <button class="btn btn-ativar" data-id="<?php echo $aluno['id']; ?>" onclick="confirmarAcao(<?php echo $aluno['id']; ?>, 'ativar')">🟢 Ativar</button>
                        <?php } ?>

                        <!-- Botão Excluir -->
                        <button class="btn btn-excluir" onclick="confirmarExclusao(<?php echo $aluno['id']; ?>)">🗑️ Excluir</button>
                    </td>
                </tr>
            <?php } ?>
        </tbody>
    </table>
</div>

<!-- 🔹 POPUP PARA ATIVAR/DESATIVAR -->
<div id="popupConfirmacao" class="popup" style="display: none;">
    <div class="popup-content">
        <h3 id="popupTitulo"></h3>
        <p>Tem certeza que deseja continuar?</p>
        <button onclick="executarAcao()">Sim</button>
        <button onclick="fecharPopup()">Não</button>
    </div>
</div>

<!-- 🔹 POPUP PARA EXCLUSÃO -->
<div id="popupExclusao" class="popup" style="display: none;">
    <div class="popup-content">
        <h3>Confirmar Exclusão</h3>
        <p>Digite a senha para confirmar:</p>
        <input type="password" id="senhaConfirmacao" placeholder="Digite a senha">
        <button onclick="executarExclusao()">Confirmar</button>
        <button onclick="fecharPopup()">Cancelar</button>
    </div>
</div>

<!-- Importação do JavaScript -->
<script src="../assets/js/scripts_lista_alunos.js"></script>

</body>
</html>
