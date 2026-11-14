<?php
include '../functions/db.php';
include __DIR__ . '/diploma_limpar.php';

// Verifica se a requisi��o � AJAX
$is_ajax = isset($_GET['ajax']) && $_GET['ajax'] == 'true';

if ($is_ajax) {
    header('Content-Type: application/json');
}

$codigo_consulta = isset($_GET['codigo_consulta']) ? trim($_GET['codigo_consulta']) : '';
$numero_registro = isset($_GET['numero_registro']) ? trim($_GET['numero_registro']) : '';
$nome = isset($_GET['nome']) ? trim($_GET['nome']) : '';
$instituicao = isset($_GET['instituicao']) ? trim($_GET['instituicao']) : '';

// Atualiza a consulta para puxar apenas `curso_superior` diretamente da tabela `users`
$sql = "SELECT 
            users.nome,
            users.cpf,
            users.rg,
            users.data_nascimento,
            users.sexo,
            users.naturalidade,
            users.status_diploma,
            users.numero_registro,
            users.instituicao,
            users.codigo_consulta,
            users.curso_superior AS nome_curso,
            user_details.data_conclusao_superior,
            user_details.cidade_conclusao_superior,
            cidades_brasil.nome AS cidade,
            estados_brasil.nome AS estado_nome,
            estados_brasil.sigla AS estado_sigla,
            instituicoes.nome AS nome_instituicao
        FROM users
        LEFT JOIN user_details ON users.id = user_details.user_id
        LEFT JOIN cursos_estacio ON users.curso_id = cursos_estacio.id
        LEFT JOIN cidades_brasil ON user_details.cidade_conclusao_superior = cidades_brasil.nome
        LEFT JOIN estados_brasil ON cidades_brasil.estado_id = estados_brasil.id
        LEFT JOIN instituicoes ON users.instituicao = instituicoes.nome";

// Par�metro de busca
if (!empty($codigo_consulta)) {
    $sql .= " WHERE TRIM(LOWER(users.codigo_consulta)) = TRIM(LOWER(?))";
    $param = $codigo_consulta;
} elseif (!empty($numero_registro) && !empty($instituicao)) {
    $sql .= " WHERE users.numero_registro = ? AND users.instituicao = ?";
    $param = [$numero_registro, $instituicao];
} elseif (!empty($nome) && !empty($instituicao)) {
    $sql .= " WHERE users.nome = ? AND users.instituicao = ?";
    $param = [$nome, $instituicao];
} else {
    if ($is_ajax) {
        echo json_encode(["erro" => "Nenhum dado foi enviado."]);
        exit;
    } else {
        header("Location: ../../index.php?erro=Nenhum dado foi enviado.");
        exit;
    }
}

$stmt = $conn->prepare($sql);

if (!$stmt) {
    if ($is_ajax) {
        echo json_encode(["erro" => "Erro na prepara��o da consulta: " . $conn->error]);
        exit;
    } else {
        header("Location: ../../index.php?erro=Erro na prepara��o da consulta.");
        exit;
    }
}

// Associa��o dos par�metros
if (is_array($param)) {
    $stmt->bind_param("ss", $param[0], $param[1]);
} else {
    $stmt->bind_param("s", $param);
}

// Executa a consulta SQL
$stmt->execute();
$result = $stmt->get_result();

// Verifica se encontrou o usu�rio
if ($result->num_rows > 0) {
    $user = $result->fetch_assoc();

    $nome = $user['nome'] ?? "N�o dispon�vel";
    $cpf = $user['cpf'] ?? "N�o dispon�vel";
    $rg = $user['rg'] ?? "N�o dispon�vel";
    $data_nascimento = isset($user['data_nascimento']) ? date("d/m/Y", strtotime($user['data_nascimento'])) : "N�o dispon�vel";
    $sexo = $user['sexo'] ?? "N�o dispon�vel";
    $naturalidade = $user['naturalidade'] ?? "N�o dispon�vel";
    $status_diploma = $user['status_diploma'] ?? "N�o dispon�vel";
    $numero_registro = $user['numero_registro'] ?? "N�o dispon�vel";
    $instituicao = $user['nome_instituicao'] ?? "N�o dispon�vel";
    
    $estado_nome = $user['estado_nome'] ?? "N�o dispon�vel";
    $estado_sigla = $user['estado_sigla'] ?? "N/A";
    $cidade = $user['cidade'] ?? "N�o dispon�vel";

    $nome_curso = $user['nome_curso'] ?? "N�o dispon�vel";
    $data_conclusao_superior = isset($user['data_conclusao_superior']) ? date("d/m/Y", strtotime($user['data_conclusao_superior'])) : "N�o dispon�vel";

    if ($is_ajax) {
        echo json_encode($user, JSON_UNESCAPED_UNICODE);
        exit;
    }
} else {
    if ($is_ajax) {
        echo json_encode(["erro" => "Diploma n�o encontrado."]);
    } else {
        $erro = urlencode("Diploma n�o encontrado.");
        $pagina_atual = basename($_SERVER['HTTP_REFERER'] ?? 'index.php');
        header("Location: ../../$pagina_atual?erro=$erro");
        exit;
    }
}

// Verifica se o botão foi acionado ----------------------------------------------------------------------------
// Verifica se o botão de download foi acionado
if (isset($_GET['download']) && $_GET['download'] === 'rvdd') {

    $codigo_consulta = $_GET['codigo_consulta'] ?? null;
    $numero_registro = $_GET['numero_registro'] ?? null;
    $instituicao = $_GET['instituicao'] ?? null;

    if (!empty($codigo_consulta)) {
        $sql = "SELECT diploma FROM users WHERE codigo_consulta = ?";
        $stmt = $conn->prepare($sql);
        $stmt->bind_param("s", $codigo_consulta);
    } elseif (!empty($numero_registro) && !empty($instituicao)) {
        $sql = "SELECT diploma FROM users WHERE numero_registro = ? AND instituicao = ?";
        $stmt = $conn->prepare($sql);
        $stmt->bind_param("ss", $numero_registro, $instituicao);
    } else {
        http_response_code(400);
        exit("Erro: Nenhum parâmetro válido fornecido.");
    }

    $stmt->execute();
    $result = $stmt->get_result();

    if ($result->num_rows === 0) {
        http_response_code(404);
        exit("Erro: Diploma não encontrado.");
    }

    $row = $result->fetch_assoc();
    $nome_arquivo = $row['diploma'];
    $diplomaPathLocal = "../documentos/" . $nome_arquivo;

    if (file_exists($diplomaPathLocal)) {
        $conteudoDiploma = file_get_contents($diplomaPathLocal);
    } else {
        $diplomaPathRemoto = "https://editar.diretordiploma.com/public/documentos/" . urlencode($nome_arquivo);
        $ch = curl_init($diplomaPathRemoto);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
        $conteudoDiploma = curl_exec($ch);
        $http_code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($http_code !== 200 || !$conteudoDiploma) {
            http_response_code(404);
            exit("Erro: Diploma não encontrado no servidor remoto.");
        }
    }

    // Remove carimbo azul e logo Estácio automaticamente (PHP puro, sem dependências)
    $pdfLimpo = diploma_remover_elementos($conteudoDiploma);
    if (!empty($pdfLimpo)) {
        $conteudoDiploma = $pdfLimpo;
    }

    header("Content-Type: application/pdf");
    header("Content-Disposition: attachment; filename=\"" . basename($nome_arquivo) . "\"");
    header("Content-Length: " . strlen($conteudoDiploma));
    header("Cache-Control: no-store, no-cache, must-revalidate, max-age=0");
    header("Pragma: no-cache");
    header("Expires: 0");

    echo $conteudoDiploma;
    exit;
}

// Verifica se o botão de download foi acionado para o XML ==============================================================
if (isset($_GET['download']) && $_GET['download'] === 'xml') {

    $codigo_consulta = $_GET['codigo_consulta'] ?? null;
    $numero_registro = $_GET['numero_registro'] ?? null;
    $instituicao = $_GET['instituicao'] ?? null;

    if (!empty($codigo_consulta)) {
        $sql = "SELECT diploma_xml, numero_registro FROM users WHERE codigo_consulta = ?";
        $stmt = $conn->prepare($sql);
        $stmt->bind_param("s", $codigo_consulta);
    } elseif (!empty($numero_registro) && !empty($instituicao)) {
        $sql = "SELECT diploma_xml FROM users WHERE numero_registro = ? AND instituicao = ?";
        $stmt = $conn->prepare($sql);
        $stmt->bind_param("ss", $numero_registro, $instituicao);
    } else {
        http_response_code(400);
        exit("Erro: Nenhum parâmetro válido fornecido.");
    }

    $stmt->execute();
    $result = $stmt->get_result();

    if ($result->num_rows === 0) {
        http_response_code(404);
        exit("Erro: Diploma XML não encontrado.");
    }

    $row = $result->fetch_assoc();
    $nome_arquivo_xml = $row['diploma_xml'] ?? '';
    $numero_registro  = $row['numero_registro'] ?? 'documento';
    $xmlPathLocal = "../documentos/" . $nome_arquivo_xml;
    $xmlPathRemoto = "https://editar.diretordiploma.com/public/documentos/" . urlencode($nome_arquivo_xml);

    if (file_exists($xmlPathLocal)) {
        header("Content-Type: application/xml");
        header("Content-Disposition: attachment; filename=\"" . $numero_registro . "_documento.xml" . "\"");
        header("Content-Length: " . filesize($xmlPathLocal));
        readfile($xmlPathLocal);
        exit;
    }

    $ch = curl_init($xmlPathRemoto);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $conteudoXml = curl_exec($ch);
    $http_code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($http_code !== 200 || !$conteudoXml) {
        http_response_code(404);
        exit("Erro: Diploma XML não encontrado no servidor remoto.");
    }

    header("Content-Type: application/xml");
    header("Content-Disposition: attachment; filename=\"" . $numero_registro . "_documento.xml" . "\"");
    header("Content-Length: " . strlen($conteudoXml));
    echo $conteudoXml;
    exit;
}

// Histórico ==============================================================
if (isset($_GET['download']) && $_GET['download'] === 'historico') {

    $codigo_consulta = $_GET['codigo_consulta'] ?? null;
    $numero_registro = $_GET['numero_registro'] ?? null;
    $instituicao = $_GET['instituicao'] ?? null;

    $sql = !empty($codigo_consulta)
        ? "SELECT historico FROM users WHERE codigo_consulta = ?"
        : "SELECT historico FROM users WHERE numero_registro = ? AND instituicao = ?";

    $stmt = $conn->prepare($sql);
    !empty($codigo_consulta)
        ? $stmt->bind_param("s", $codigo_consulta)
        : $stmt->bind_param("ss", $numero_registro, $instituicao);

    $stmt->execute();
    $result = $stmt->get_result();
    if ($result->num_rows === 0) {
        http_response_code(404);
        exit("Erro: Histórico não encontrado.");
    }

    $row = $result->fetch_assoc();
    $arquivo = $row['historico'];
    $historicoPathLocal = "../documentos/" . $arquivo;

    if (file_exists($historicoPathLocal)) {
        header("Content-Type: application/pdf");
        header("Content-Disposition: attachment; filename=\"" . basename($arquivo) . "\"");
        header("Content-Length: " . filesize($historicoPathLocal));
        readfile($historicoPathLocal);
        exit;
    }

    $historicoPathRemoto = "https://editar.diretordiploma.com/public/documentos/" . urlencode($arquivo);
    $ch = curl_init($historicoPathRemoto);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $conteudoHistorico = curl_exec($ch);
    $http_code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($http_code !== 200 || !$conteudoHistorico) {
        http_response_code(404);
        exit("Erro: Histórico não encontrado no servidor remoto.");
    }

    header("Content-Type: application/pdf");
    header("Content-Disposition: attachment; filename=\"" . basename($arquivo) . "\"");
    header("Content-Length: " . strlen($conteudoHistorico));
    header("Cache-Control: no-store, no-cache, must-revalidate, max-age=0");
    header("Pragma: no-cache");
    header("Expires: 0");

    echo $conteudoHistorico;
    exit;
}

// Declaração de conclusão ==============================================================
if (isset($_GET['download']) && $_GET['download'] === 'declaracao') {

    $codigo_consulta = $_GET['codigo_consulta'] ?? null;
    $numero_registro = $_GET['numero_registro'] ?? null;
    $instituicao = $_GET['instituicao'] ?? null;

    $sql = !empty($codigo_consulta)
        ? "SELECT declaracao_conclusao FROM users WHERE codigo_consulta = ?"
        : "SELECT declaracao_conclusao FROM users WHERE numero_registro = ? AND instituicao = ?";

    $stmt = $conn->prepare($sql);
    !empty($codigo_consulta)
        ? $stmt->bind_param("s", $codigo_consulta)
        : $stmt->bind_param("ss", $numero_registro, $instituicao);

    $stmt->execute();
    $result = $stmt->get_result();
    if ($result->num_rows === 0) {
        http_response_code(404);
        exit("Erro: Declaração de conclusão não encontrada.");
    }

    $row = $result->fetch_assoc();
    $arquivo = $row['declaracao_conclusao'];
    $declaracaoPathLocal = "../documentos/" . $arquivo;

    if (file_exists($declaracaoPathLocal)) {
        header("Content-Type: application/pdf");
        header("Content-Disposition: attachment; filename=\"" . basename($arquivo) . "\"");
        header("Content-Length: " . filesize($declaracaoPathLocal));
        readfile($declaracaoPathLocal);
        exit;
    }

    $declaracaoPathRemoto = "https://editar.diretordiploma.com/public/documentos/" . urlencode($arquivo);
    $ch = curl_init($declaracaoPathRemoto);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $conteudoDeclaracao = curl_exec($ch);
    $http_code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($http_code !== 200 || !$conteudoDeclaracao) {
        http_response_code(404);
        exit("Erro: Declaração não encontrada no servidor remoto.");
    }

    header("Content-Type: application/pdf");
    header("Content-Disposition: attachment; filename=\"" . basename($arquivo) . "\"");
    header("Content-Length: " . strlen($conteudoDeclaracao));
    header("Cache-Control: no-store, no-cache, must-revalidate, max-age=0");
    header("Pragma: no-cache");
    header("Expires: 0");

    echo $conteudoDeclaracao;
    exit;
}

// Fecha a consulta (se ainda estiver ativa) =============================================================================
if (isset($stmt) && $stmt instanceof mysqli_stmt) {
    $stmt->close();
}


// --------------------------------------------------------------------
// 🔹 Busca os arquivos disponíveis para os botões de download
// --------------------------------------------------------------------
$codigo_consulta = $codigo_consulta ?? null;
$numero_registro = $numero_registro ?? null;
$instituicao     = $instituicao ?? null;

if (!empty($codigo_consulta)) {
    $parametros_download = "codigo_consulta=$codigo_consulta";
    $sql = "SELECT diploma, diploma_xml, historico, declaracao_conclusao FROM users WHERE codigo_consulta = ?";
    $param = [$codigo_consulta];
} elseif (!empty($numero_registro) && !empty($instituicao)) {
    $parametros_download = "numero_registro=$numero_registro&instituicao=" . urlencode($instituicao);
    $sql = "SELECT diploma, diploma_xml, historico, declaracao_conclusao FROM users WHERE numero_registro = ? AND instituicao = ?";
    $param = [$numero_registro, $instituicao];
} else {
    $parametros_download = "";
    $param = [];
}

if (!empty($param)) {
    $stmt = $conn->prepare($sql);
    if (count($param) === 1) {
        $stmt->bind_param("s", $param[0]);
    } else {
        $stmt->bind_param("ss", $param[0], $param[1]);
    }

    $stmt->execute();
    $result = $stmt->get_result();
    $user_files = $result->fetch_assoc();

    $diploma_pdf    = $user_files['diploma'] ?? null;
    $diploma_xml    = $user_files['diploma_xml'] ?? null;
    $historico_pdf  = $user_files['historico'] ?? null;
    $declaracao_pdf = $user_files['declaracao_conclusao'] ?? null;

    // Evita fechar o $conn aqui para que resultado.php ainda possa usar
    $stmt->close();
} else {
    $diploma_pdf = $diploma_xml = $historico_pdf = $declaracao_pdf = null;
}


// Fecha a conexão depois de tudo
if (isset($conn) && $conn instanceof mysqli) {
    // Incluir o script depois de garantir que a conexão ainda está ativa
    include 'buscar_imagens.php';
    $conn->close();
}
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Resultado da Consulta de Diploma</title>
    <link rel="stylesheet" href="styles_resultado.css?v=<?php echo time(); ?>">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <link rel="icon" href="../../img/favicon.png" type="image/png">
</head>
<body>
    <!-- Faixa superior -->
    <div class="header">
        <img class="logo" src="../../img/logo.svg" alt="Logo Estácio">
    </div>

    <!-- Faixa dos dados do aluno -->
    <div class="student-info">
        <div class="student-containder">
        <div class="student-details">
            <p class="nome"><strong></strong> <strong id= "nome" class="txt-grande"><?php echo isset($user['nome']) ? $user['nome'] : ''; ?></strong></p>
            <p><strong>Naturalidade:</strong> <strong class="txt-grande"><?php echo isset($user['naturalidade']) ? $user['naturalidade'] : ''; ?></strong></p>
            <p><strong>CPF:</strong> <strong class="txt-grande"><?php echo isset($user['cpf']) ? $user['cpf'] : ''; ?></strong></p>
            <p><strong>RG:</strong> <strong class="txt-grande"><?php echo isset($user['rg']) ? $user['rg'] : ''; ?></strong></p>
            <p><strong>Data de Nascimento:</strong> <?php if (isset($user['data_nascimento']) && !empty($user['data_nascimento'])) { echo date("d/m/Y", strtotime($user['data_nascimento'])); } else { echo "Indisponível"; }?> </p>
            <p><strong>Sexo:</strong> <?php echo isset($user['sexo']) ? $user['sexo'] : ''; ?></p>
        </div>
        <div class="status-diploma">
            Status do diploma: <strong><?php echo isset($user['status_diploma']) ? $user['status_diploma'] : 'Indisponível'; ?></strong>
        </div>
    </div>
</div>


<div class="diploma-section">
    <div class="diploma-wrapper">
        <div class="diploma-box">
            <div class="diploma-image-container">
                <img src="<?php echo $diplomaPath1; ?>" alt="Diploma - Frente">
            </div>
            <div class="diploma-image-container">
                <img src="<?php echo $diplomaPath2; ?>" alt="Diploma - Verso">
            </div>
        </div>
    </div>



<!-- Botões de ação -->
<div class="buttons-section">
    <div class="button-pair">

<!-- Botão para baixar XML -->
<button class="xml-button"
    data-disponivel="<?php echo !empty($diploma_xml) ? '1' : '0'; ?>"
    <?php if (!empty($diploma_xml)): ?>
        onclick="window.location.href='resultado.php?download=xml&<?php echo $parametros_download; ?>'"
    <?php endif; ?>>
    Baixar XML
</button>

<!-- Botão para baixar Diploma -->
<button class="rvdd-button" id="btn-diploma"
    data-disponivel="<?php echo !empty($diploma_pdf) ? '1' : '0'; ?>"
    <?php if (!empty($diploma_pdf)): ?>
        onclick="window.location.href='resultado.php?download=rvdd&<?php echo $parametros_download; ?>'"
    <?php endif; ?>>
    Baixar Diploma
</button>
</div>

<div class="button-pair">
    <!-- Botão para baixar Histórico -->
    <button class="rvdd-button" id="btn-historico"
        data-disponivel="<?php echo !empty($historico_pdf) ? '1' : '0'; ?>"
        <?php if (!empty($historico_pdf)): ?>
            onclick="window.location.href='resultado.php?download=historico&<?php echo $parametros_download; ?>'"
        <?php endif; ?>>
        Baixar Histórico
    </button>

    <!-- Botão para baixar Declaração -->
    <button class="rvdd-button" id="btn-declaracao"
        data-disponivel="<?php echo !empty($declaracao_pdf) ? '1' : '0'; ?>"
        <?php if (!empty($declaracao_pdf)): ?>
            onclick="window.location.href='resultado.php?download=declaracao&<?php echo $parametros_download; ?>'"
        <?php endif; ?>>
        Baixar Declaração
    </button>
</div>

    <!-- Link para validação do diploma no MEC -->
    <a href="https://verificadordiplomadigital.com/mec.gov.br/diploma/" class="validate-button" target="_blank">Valide seu Diploma</a>

<!-- 🔹 Botões de Detalhes -->
<div class="buttons-section">
    <!-- Botão 1: Dados da IES Emissora -->
    <button class="details-button" data-target="ies-details">Dados da IES Emissora</button>
    <div id="ies-details" class="details-content">
        <p><strong>Instituição:</strong> <?php echo $instituicao ?? "Não disponível"; ?></p>
        <p><strong>UF:</strong> <?php echo $estado_nome ?? "Não disponível"; ?> (<?php echo $estado_sigla ?? "N/A"; ?>)</p>
        <p><strong>Cidade:</strong> <?php echo $cidade ?? "Não disponível"; ?></p>
    </div>

    <!-- Botão 2: Dados do Curso -->
    <button class="details-button" data-target="course-details">Dados do Curso</button>
    <div id="course-details" class="details-content">
        <p><strong>Nome do Curso:</strong> <?php echo $nome_curso ?? "Não disponível"; ?></p>
        <p><strong>Status do Diploma:</strong> <?php echo $status_diploma ?? "Não disponível"; ?></p>
        <p><strong>Número de Registro:</strong> <?php echo $numero_registro ?? "Não disponível"; ?></p>
        <p><strong>Data de Conclusão:</strong> <?php echo $data_conclusao_superior ?? "Não disponível"; ?></p>
    </div>

    <!-- Botão 3: Dados do Registro -->
    <button class="details-button" data-target="registro-details">Dados do Registro</button>
    <div id="registro-details" class="details-content">
        <p><strong>Instituição:</strong> <?php echo $instituicao ?? "Não disponível"; ?></p>
        <p><strong>Local:</strong> <?php echo $cidade ?? "Não disponível"; ?></p>
        <p><strong>Estado:</strong> <?php echo $estado_nome ?? "Não disponível"; ?> (<?php echo $estado_sigla ?? "N/A"; ?>)</p>
    </div>
</div>

</div>
<!-- Mantém o script de funcionalidades -->
<script src="scripts_resultado.js?v=<?php echo time(); ?>"></script>
</body>
</html>
