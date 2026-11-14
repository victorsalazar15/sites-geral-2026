<?php
// Inclui a conexão ao banco de dados
include 'config/db.php';

// Verifica se o ID foi passado via GET
if (!isset($_GET['id']) || empty($_GET['id'])) {
    die("Erro: Nenhum ID foi fornecido na URL.");
}

// Prepara e executa a consulta SQL com o ID
$id = $_GET['id'];
$stmt = $conn->prepare("SELECT * FROM senai_alunos WHERE id = ?");
$stmt->bind_param("i", $id);
$stmt->execute();
$result = $stmt->get_result();

// Verifica se o certificado existe
if ($result->num_rows === 0) {
    die("Certificado não encontrado para o ID informado.");
}

$dados = $result->fetch_assoc();
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Consulta de Certificado</title>
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
</head>
<body>
    <div class="container mt-5">
        <h2 class="text-center mb-4">Certificado</h2>
        <div class="card shadow-sm">
            <div class="card-body">
                <!-- Exibição dos dados -->
                <p><strong>Nome completo:</strong> <?php echo htmlspecialchars($dados['nome_completo']); ?></p>
                <p><strong>Data de nascimento:</strong> <?php echo date('d/m/Y', strtotime($dados['nascimento'])); ?></p>
                <p><strong>Cidade de nascimento:</strong> <?php echo htmlspecialchars($dados['cidade_nascimento']); ?></p>
                <p><strong>RG:</strong> <?php echo htmlspecialchars($dados['rg']); ?></p>
                <p><strong>CPF:</strong> <?php echo htmlspecialchars($dados['cpf']); ?></p>
                <p><strong>Órgão expedidor:</strong> <?php echo htmlspecialchars($dados['orgao_expedidor']); ?></p>
                <p><strong>Pai e mãe:</strong> <?php echo htmlspecialchars($dados['pai_mae']); ?></p>
                <p><strong>Título de eleitor:</strong> <?php echo htmlspecialchars($dados['titulo_eleitor']); ?></p>
                <p><strong>Nome do curso:</strong> <?php echo htmlspecialchars($dados['nome_curso']); ?></p>
                <p><strong>Data de conclusão do curso:</strong> <?php echo date('d/m/Y', strtotime($dados['data_conclusao'])); ?></p>
                <p><strong>Cidade da conclusão:</strong> <?php echo htmlspecialchars($dados['cidade_conclusao']); ?></p>
                <p><strong>Escola do ensino médio:</strong> <?php echo htmlspecialchars($dados['escola_ensino_medio']); ?></p>
                <p><strong>Data de conclusão do ensino médio:</strong> <?php echo date('d/m/Y', strtotime($dados['data_conclusao_medio'])); ?></p>
                <p><strong>Data de Cadastro:</strong> <?php echo date('d/m/Y H:i:s', strtotime($dados['created_at'])); ?></p>

                <!-- Imagens -->
                <div class="mt-3">
                    <p><strong>Foto 3x4:</strong></p>
                    <img src="<?php echo htmlspecialchars($dados['foto_3x4']); ?>" alt="Foto 3x4" class="img-thumbnail" width="150">
                </div>
                <div class="mt-3">
                    <p><strong>Assinatura:</strong></p>
                    <img src="<?php echo htmlspecialchars($dados['assinatura']); ?>" alt="Assinatura" class="img-thumbnail" width="150">
                </div>
            </div>
        </div>
    </div>

    <!-- Bootstrap JS -->
    <script src="https://code.jquery.com/jquery-3.5.1.slim.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@4.5.2/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>

<?php
// Fecha a conexão
$stmt->close();
$conn->close();
?>
