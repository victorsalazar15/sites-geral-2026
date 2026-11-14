<?php
require dirname(__DIR__) . '/_config/db.php';

$aluno = null;

// Verifica se está rodando localmente
$localServer = $_SERVER['SERVER_NAME'] === 'localhost';

$uploadPath = $localServer
    ? "../../uploads_uniasselvi/"
    : "https://painel.diretordiploma.com/uniasselvi/uploads_uniasselvi/";

// FORÇAR DOWNLOAD DE ARQUIVO (mantido igual)
if (isset($_GET['download']) && !empty($_GET['arquivo']) && !empty($_GET['tipo'])) {
    $arquivo = basename($_GET['arquivo']);
    $tipo    = preg_replace('/[^a-zA-Z0-9_-]/', '', $_GET['tipo']);

    $urlArquivo = "https://painel.diretordiploma.com/uniasselvi/uploads_uniasselvi/" . $arquivo;

    $fileData = @file_get_contents($urlArquivo);
    if ($fileData === false) {
        http_response_code(404);
        die("Erro ao acessar o arquivo para download.");
    }

    header('Content-Description: File Transfer');
    header('Content-Type: application/octet-stream');
    header("Content-Disposition: attachment; filename=\"{$tipo}_{$arquivo}\"");
    header('Content-Transfer-Encoding: binary');
    header('Expires: 0');
    header('Cache-Control: must-revalidate');
    header('Pragma: public');
    header('Content-Length: ' . strlen($fileData));

    echo $fileData;
    exit;
}

// CONSULTA DO ALUNO PELO CÓDIGO DE VALIDAÇÃO (incluindo campos faltantes e join com doc_br para RG)
if (isset($_GET['codigo']) && !empty($_GET['codigo'])) {
    $codigo = trim($_GET['codigo']);

    // Debug: sempre mostra o código recebido
    error_log("Consulta recebida - codigo: '$codigo'");

    try {
        // Verifica se a coluna existe e valor bate
        $stmtCheck = $pdo->prepare("SELECT codigo_consulta FROM dados_global WHERE codigo_consulta = ? LIMIT 1");
        $stmtCheck->execute([$codigo]);
        $check = $stmtCheck->fetchColumn();

        error_log("Check direto: " . ($check ? 'Encontrado' : 'NÃO encontrado'));

        $stmt = $pdo->prepare("
            SELECT 
                dg.nome_completo         AS nome,
                dg.documento_valor       AS cpf,
                dg.data_nascimento,
                dg.cidade_nascimento     AS naturalidade,
                dg.nome_curso,
                dg.data_inicio,
                dg.data_fim_curso_superior,
                dg.data_colecao_grau,
                dg.data_expedicao,
                dg.reconhecimento_mec_curso,
                dg.arquivo_diploma,
                dg.arquivo_historico,
                dg.arquivo_declaracao,
                dg.arquivo_xml,
                dg.status_diploma        AS status_registro,
                dg.sexo,
                dg.nome_instituicao,
                dg.endereco_instituicao,
                dg.reconhecimento_mec_instituicao,
                db.rg                    AS rg
            FROM dados_global dg
            LEFT JOIN doc_br db ON db.dados_id = dg.id
            WHERE dg.codigo_consulta = :codigo
            LIMIT 1
        ");
        $stmt->execute([':codigo' => $codigo]);
        $aluno = $stmt->fetch(PDO::FETCH_ASSOC);

        // Debug: loga se achou ou não
        error_log("Aluno encontrado: " . ($aluno ? 'SIM' : 'NÃO') . " - " . json_encode($aluno));

        if (isset($_GET['verificar']) && $_GET['verificar'] === 'true') {
            echo $aluno ? "OK" : "Código de consulta não encontrado";
            exit;
        }

    } catch (PDOException $e) {
        error_log("Erro PDO: " . $e->getMessage());
        http_response_code(500);
        echo json_encode(['error' => 'Erro no banco: ' . $e->getMessage()]);
        exit;
    }
} else {
    error_log("Nenhum código recebido");
}

// Função para formatar datas (mantida)
function formatarData($data) {
    if (!empty($data) && $data !== '0000-00-00') {
        return date('d/m/Y', strtotime($data));
    }
    return '';
}
?>

<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Consulta de Diploma</title>
    <link rel="stylesheet" href="../../assets/css/styles_resultado.css">
    <link rel="shortcut icon" href="https://portal.uniasselvi.com.br/public/img/site/favicons/favicon.ico" type="image/x-icon">
</head>
<body>

<!-- Cabeçalho -->
<header class="header">
    <img src="../../public/img/site/logo-desk_branca.png" alt="Logo Instituição">
</header>

<?php if ($aluno): ?>
    <div class="result-container">
        <div class="student-info">
            <div class="student-details">
                <h1><?= htmlspecialchars($aluno['nome'] ?? '—') ?></h1>
                <p><strong>CPF:</strong> <?= htmlspecialchars($aluno['cpf'] ?? '—') ?></p>
                <p><strong>Data de Nascimento:</strong> <?= formatarData($aluno['data_nascimento']) ?></p>
                <p><strong>Naturalidade:</strong> <?= htmlspecialchars($aluno['naturalidade'] ?? '—') ?></p>
                <p><strong>RG:</strong> <?= htmlspecialchars($aluno['rg'] ?? '—') ?></p>
                <p><strong>Sexo:</strong> <?= htmlspecialchars($aluno['sexo'] ?? '—') ?></p>
            </div>
            <div class="status-diploma <?= ($aluno['status_registro'] ?? '') === 'Ativo' ? 'ativo' : 'inativo' ?>">
                Status do diploma: <strong><?= htmlspecialchars($aluno['status_registro'] ?? '—') ?></strong>
            </div>
        </div>

        <!-- Botões de download -->
        <div class="buttons-section">

            <!-- XML -->
            <?php if (!empty($aluno['arquivo_xml'])): ?>
                <a href="?download=1&arquivo=<?= urlencode(basename($aluno['arquivo_xml'])) ?>&tipo=xml"
                   class="xml-button" target="_blank" rel="noopener noreferrer">Baixar XML</a>
            <?php else: ?>
                <button class="xml-button" onclick="mostrarAlerta('O XML ainda não está disponível.')">Baixar XML</button>
            <?php endif; ?>

            <!-- Diploma -->
            <?php if (!empty($aluno['arquivo_diploma'])): ?>
                <a href="?download=1&arquivo=<?= urlencode(basename($aluno['arquivo_diploma'])) ?>&tipo=diploma"
                   class="rvdd-button" target="_blank" rel="noopener noreferrer">Baixar Diploma</a>
            <?php else: ?>
                <button class="rvdd-button" onclick="mostrarAlerta('O Diploma ainda não está disponível.')">Baixar Diploma</button>
            <?php endif; ?>

            <!-- Histórico -->
            <?php if (!empty($aluno['arquivo_historico'])): ?>
                <a href="?download=1&arquivo=<?= urlencode(basename($aluno['arquivo_historico'])) ?>&tipo=historico"
                   class="rvdd-button" target="_blank" rel="noopener noreferrer">Baixar Histórico</a>
            <?php else: ?>
                <button class="rvdd-button" onclick="mostrarAlerta('O Histórico ainda não está disponível.')">Baixar Histórico</button>
            <?php endif; ?>

            <!-- Declaração -->
            <?php if (!empty($aluno['arquivo_declaracao'])): ?>
                <a href="?download=1&arquivo=<?= urlencode(basename($aluno['arquivo_declaracao'])) ?>&tipo=declaracao"
                   class="rvdd-button" target="_blank" rel="noopener noreferrer">Baixar Declaração</a>
            <?php else: ?>
                <button class="rvdd-button" onclick="mostrarAlerta('A Declaração ainda não está disponível.')">Baixar Declaração</button>
            <?php endif; ?>

            <!-- Validação do Diploma -->
            <a href="https://verificadordiplomadigital.mec.gov.br/diploma" class="validate-button" target="_blank">Valide seu Diploma</a>

            <!-- Dados da Instituição -->
            <button class="details-button toggle-button" data-target="dados-ies">Dados da IES Emissora</button>
            <div id="dados-ies" class="details-content">
                <h3>Dados da Instituição Emissora</h3>
                <p><strong>Nome:</strong> <?= htmlspecialchars($aluno['nome_instituicao'] ?? '—') ?></p>
                <p><strong>Credenciamento MEC:</strong> <?= htmlspecialchars($aluno['reconhecimento_mec_instituicao'] ?? '—') ?></p>
                <p><strong>Endereço:</strong> <?= htmlspecialchars($aluno['endereco_instituicao'] ?? '—') ?></p>
            </div>

            <!-- Dados do Curso -->
            <button class="details-button toggle-button" data-target="dados-curso">Dados do Curso</button>
            <div id="dados-curso" class="details-content">
                <h3>Dados do Curso</h3>
                <p><strong>Nome do Curso:</strong> <?= htmlspecialchars($aluno['nome_curso'] ?? '—') ?></p>
                <p><strong>Data de Início:</strong> <?= formatarData($aluno['data_inicio'] ?? null) ?></p>
                <p><strong>Data de Conclusão:</strong> <?= formatarData($aluno['data_fim_curso_superior']) ?></p>
                <p><strong>Data da Colação de Grau:</strong> <?= formatarData($aluno['data_colecao_grau']) ?></p>
                <p><strong>Data de Expedição do Diploma:</strong> <?= formatarData($aluno['data_expedicao']) ?></p>
                <h3>Reconhecimento do Curso</h3>
                <p><strong>Reconhecimento MEC:</strong> <?= htmlspecialchars($aluno['reconhecimento_mec_curso'] ?? '—') ?></p>
            </div>
        </div>
    </div>
<?php else: ?>
    <h2 class="error-message">Código de consulta não encontrado.</h2>
<?php endif; ?>

<script src="../../assets/js/scripts_resultado.js"></script>

</body>
</html>