<?php
include '../../public/functions/db.php';

// Iniciar a sessão
session_start();

// Verificar se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    header("Location: ../../page_privada/login.php");
    exit();
}

// Função para converter valores vazios em NULL
function tratarInput($valor) {
    return (isset($valor) && trim($valor) !== "") ? $valor : NULL;
}

// Atualizar registro
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['update'])) {
    $id = $_POST['id'];
    $updates = [];
    $params = [];
    $types = "";

    // Lista de todas as colunas que podem ser atualizadas (exceto id e codigo_backup)
    $allowed_columns = [
        "nome_completo", "nascimento", "cpf", "rg", "orgao_expedidor", "cidade_nascimento",
        "pai_mae", "titulo_eleitor", "nome_curso", "tipo_curso", "data_conclusao",
        "carga_horaria", "cidade_conclusao", "data_conclusao_medio",
        "escola_ensino_medio", "nome_unidade", "foto_3x4", "assinatura",
        "codigo_consulta" // 🔹 Adicionando aqui para garantir que possa ser atualizado
    ];
    
    foreach ($allowed_columns as $column) {
        if (isset($_POST[$column])) {
            $value = tratarInput($_POST[$column]);
            $updates[] = "`$column` = ?";
            $params[] = $value;
            $types .= "s";
        }
    }

    // **Correção do código_consulta**
    if (isset($_POST['codigo_consulta']) && trim($_POST['codigo_consulta']) !== "") {
        $codigo_consulta = $_POST['codigo_consulta'];
    
        // Verifica se já existe outro registro com o mesmo código
        $checkQuery = "SELECT COUNT(*) as total FROM senai_alunos WHERE codigo_consulta = ? AND id != ?";
        $stmt = $conn->prepare($checkQuery);
        $stmt->bind_param("si", $codigo_consulta, $id);
        $stmt->execute();
        $result = $stmt->get_result();
        $rowCheck = $result->fetch_assoc();
    
        if ($rowCheck['total'] > 0) {
            $msg = "Erro: Código de consulta já está em uso.";
        } else {
            $updates[] = "`codigo_consulta` = ?";
            $params[] = $codigo_consulta;
            $types .= "s";
        }
    }
    
    $params[] = $id;
    $types .= "i";

    if (!empty($updates)) {
        $query = "UPDATE senai_alunos SET " . implode(", ", $updates) . " WHERE id = ?";
        $stmt = $conn->prepare($query);
        if ($stmt) {
            $stmt->bind_param($types, ...$params);
            $stmt->execute();
            $msg = "Registro atualizado com sucesso!";
        } else {
            $msg = "Erro ao atualizar: " . $conn->error;
        }
    }
}

// Excluir registro
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['delete'])) {
    $id = $_POST['id'];
    $query = "DELETE FROM senai_alunos WHERE id = ?";
    $stmt = $conn->prepare($query);
    if ($stmt) {
        $stmt->bind_param("i", $id);
        $stmt->execute();
        $msg = "Registro removido com sucesso!";
    } else {
        $msg = "Erro ao excluir: " . $conn->error;
    }
}

// Congelar/Descongelar registro
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['freeze'])) {
    $id = $_POST['id'];
    $congelado = $_POST['congelado'];

    if ($congelado == 0) {
        // Congelar: Transferir `codigo_consulta` para `codigo_backup` e desativar `codigo_consulta`
        $query = "UPDATE senai_alunos SET congelado = 1, codigo_backup = codigo_consulta, codigo_consulta = NULL WHERE id = ?";
        $msg = "Registro congelado!";
    } else {
        // Descongelar: Restaurar `codigo_consulta` do `codigo_backup` e limpar `codigo_backup`
        $query = "UPDATE senai_alunos SET congelado = 0, codigo_consulta = codigo_backup, codigo_backup = NULL WHERE id = ?";
        $msg = "Registro descongelado!";
    }

    $stmt = $conn->prepare($query);
    if ($stmt) {
        $stmt->bind_param("i", $id);
        $stmt->execute();
    } else {
        $msg = "Erro ao processar a solicitação.";
    }
}

// Carregar todos os registros em ordem decrescente
$result = $conn->query("SELECT * FROM senai_alunos ORDER BY id DESC");
$count = 1; // Contador para numerar os alunos
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Registro de Alunos</title>
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
    <link rel="stylesheet" href="styles.css?v=<?php echo time(); ?>">
    <script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
</head>
<body>
<div class="container mt-4">
<a href="javascript:history.back()">
    <button style="background-color: #35af00; color: white; border: none; padding: 10px 20px; border-radius: 5px;">
        <i class="fas fa-arrow-left"></i> Voltar
    </button>
</a>

    <h2 class="text-center text-danger">Registro de Alunos</h2>

    <!-- Campo de pesquisa -->
    <div class="mb-3">
        <input type="text" id="search" class="form-control" placeholder="🔍 Pesquisar aluno...">
    </div>

    <div id="usuariosContainer">
        <?php 
        $count = 1; // Contador de registros
        while ($row = $result->fetch_assoc()): 
        ?>
        <div class="card mb-3 aluno">
            <div class="card-header d-flex justify-content-between align-items-center" onclick="toggleCard(<?php echo $row['id']; ?>)">
                <strong><?php echo $count; ?> - <?php echo htmlspecialchars($row['nome_completo'] ?? ""); ?></strong>
                <span class="badge <?php echo ($row['congelado'] ? 'badge-warning' : 'badge-success'); ?>">
                    <?php echo ($row['congelado'] ? 'Congelado' : 'Ativo'); ?>
                </span>
            </div>
            <div class="card-body" id="cardBody<?php echo $row['id']; ?>">
            <form method="POST">
    <input type="hidden" name="id" value="<?php echo $row['id']; ?>">

    <h4>📌 Informações Pessoais</h4>
    <div class="form-group"><label>Nome Completo:</label>
        <input type="text" class="form-control" name="nome_completo" value="<?php echo htmlspecialchars($row['nome_completo'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Data de Nascimento:</label>
        <input type="date" class="form-control" name="nascimento" value="<?php echo $row['nascimento'] ?? ""; ?>">
    </div>
    <div class="form-group"><label>CPF:</label>
        <input type="text" class="form-control" name="cpf" value="<?php echo htmlspecialchars($row['cpf'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>RG:</label>
        <input type="text" class="form-control" name="rg" value="<?php echo htmlspecialchars($row['rg'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Órgão Expedidor:</label>
        <input type="text" class="form-control" name="orgao_expedidor" value="<?php echo htmlspecialchars($row['orgao_expedidor'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Cidade de Nascimento:</label>
        <input type="text" class="form-control" name="cidade_nascimento" value="<?php echo htmlspecialchars($row['cidade_nascimento'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Nome do Pai/Mãe:</label>
        <input type="text" class="form-control" name="pai_mae" value="<?php echo htmlspecialchars($row['pai_mae'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Título de Eleitor:</label>
        <input type="text" class="form-control" name="titulo_eleitor" value="<?php echo htmlspecialchars($row['titulo_eleitor'] ?? ""); ?>">
    </div>

    <h4>📚 Informações Acadêmicas</h4>
    <div class="form-group"><label>Curso:</label>
        <input type="text" class="form-control" name="nome_curso" value="<?php echo htmlspecialchars($row['nome_curso'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Tipo de Curso:</label>
        <input type="text" class="form-control" name="tipo_curso" value="<?php echo htmlspecialchars($row['tipo_curso'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Data de Conclusão do Curso:</label>
        <input type="date" class="form-control" name="data_conclusao" value="<?php echo $row['data_conclusao'] ?? ""; ?>">
    </div>
    <div class="form-group"><label>Cidade de Conclusão:</label>
        <input type="text" class="form-control" name="cidade_conclusao" value="<?php echo htmlspecialchars($row['cidade_conclusao'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Escola de Ensino Médio:</label>
        <input type="text" class="form-control" name="escola_ensino_medio" value="<?php echo htmlspecialchars($row['escola_ensino_medio'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Data de Conclusão do Ensino Médio:</label>
        <input type="date" class="form-control" name="data_conclusao_medio" value="<?php echo $row['data_conclusao_medio'] ?? ""; ?>">
    </div>
    <div class="form-group"><label>Nome da Unidade:</label>
        <input type="text" class="form-control" name="nome_unidade" value="<?php echo htmlspecialchars($row['nome_unidade'] ?? ""); ?>">
    </div>
    <div class="form-group"><label>Carga Horária:</label>
        <input type="text" class="form-control" name="carga_horaria" value="<?php echo htmlspecialchars($row['carga_horaria'] ?? ""); ?>">
    </div>

    <h4>📑 Código de Consulta</h4>
    <div class="form-group">
        <label>Código de Consulta:</label>
        <input type="text" class="form-control" name="codigo_consulta" value="<?php echo htmlspecialchars($row['codigo_consulta'] ?? ""); ?>">
    </div>

    <h4>📷 Documentos e Imagens</h4>
    <div class="form-group">
        <label>Foto 3x4:</label>
        <input type="file" class="form-control" name="foto_3x4" accept="image/*">
        <?php if (!empty($row['foto_3x4'])): ?>
            <img src="<?php echo htmlspecialchars($row['foto_3x4']); ?>" alt="Foto 3x4" class="preview-img" style="display:block;">
            <a href="<?php echo htmlspecialchars($row['foto_3x4']); ?>" download class="btn btn-info btn-sm">Baixar</a>
        <?php endif; ?>
    </div>
    <div class="form-group">
        <label>Assinatura:</label>
        <input type="file" class="form-control" name="assinatura" accept="image/*">
        <?php if (!empty($row['assinatura'])): ?>
            <img src="<?php echo htmlspecialchars($row['assinatura']); ?>" alt="Assinatura" class="preview-img" style="display:block;">
            <a href="<?php echo htmlspecialchars($row['assinatura']); ?>" download class="btn btn-info btn-sm">Baixar</a>
        <?php endif; ?>
    </div>

    <h4>🛠️ Ações</h4>
    <button type="submit" name="update" class="btn btn-success">Atualizar</button>
    <button type="button" class="btn btn-danger" onclick="confirmDelete(<?php echo $row['id']; ?>)">Remover</button>
</form>

<!-- Formulário de Congelamento -->
<form method="POST">
    <input type="hidden" name="id" value="<?php echo $row['id']; ?>">
    <input type="hidden" name="congelado" value="<?php echo isset($row['congelado']) ? $row['congelado'] : 0; ?>">
    <button type="submit" name="freeze" class="btn btn-warning mt-2">
        <?php echo $row['congelado'] ? "Descongelar Registro" : "Congelar Registro"; ?>
    </button>
</form>
</div>
</div>
<?php $count++; endwhile; ?>
</div>
</div>

<!-- Bootstrap Modal para Confirmar Exclusão -->
<div class="modal fade" id="confirmDeleteModal" tabindex="-1" role="dialog" aria-labelledby="confirmDeleteLabel" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered" role="document">
        <div class="modal-content">
            <div class="modal-header bg-danger text-white">
                <h5 class="modal-title" id="confirmDeleteLabel">Confirmação de Exclusão</h5>
                <button type="button" class="close" data-dismiss="modal" aria-label="Fechar">
                    <span aria-hidden="true">&times;</span>
                </button>
            </div>
            <div class="modal-body">
                Tem certeza que deseja excluir este registro? Esta ação não pode ser desfeita.
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" data-dismiss="modal">Cancelar</button>
                <a id="confirmDeleteBtn" href="#" class="btn btn-danger">Excluir</a>
            </div>
        </div>
    </div>
</div>

<!-- Scripts -->
<script src="scripts.js?v=<?php echo time(); ?>"></script>

<!-- Adicionar Bootstrap para Modal funcionar -->
<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>
<script src="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/js/bootstrap.min.js"></script>

</body>
</html>
