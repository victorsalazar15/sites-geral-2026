<?php
require '../config/db.php';
session_start();

// Verifica se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    header("Location: ../../page_privada/login.php");
    exit();
}

// Obtém o ID do aluno da URL
if (!isset($_GET['id'])) {
    die("ID do aluno não fornecido.");
}

$id = intval($_GET['id']);

// Busca os dados do aluno
$sql = "SELECT dg.*, db.rg
        FROM dados_global dg
        LEFT JOIN doc_br db ON db.dados_id = dg.id
        WHERE dg.id = ?";
$stmt = $pdo->prepare($sql);
$stmt->execute([$id]);
$aluno = $stmt->fetch(PDO::FETCH_ASSOC);

if (!$aluno) {
    die("Aluno não encontrado.");
}

// Função para formatar a data para DD/MM/AAAA
function formatarData($data) {
    return date("d/m/Y", strtotime($data));
}

// Mesma lógica de caminho usada em resultado/index.php — os arquivos
// são guardados só pelo nome em `dados_global`.
$localServer = $_SERVER['SERVER_NAME'] === 'localhost';
$uploadPath = $localServer ? "../uploads_unip/" : "https://painel.diretordiploma.com/UNIP/uploads_unip/";
?>

<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Editar Aluno</title>
    <link rel="stylesheet" href="../assets/css/styles_editar_aluno.css">
    <script src="../assets/js/scripts_editar_aluno.js" defer></script>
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

    <h2>Editar Aluno</h2>
    <form id="editarAlunoForm" enctype="multipart/form-data">
        <input type="hidden" name="id" value="<?php echo $aluno['id']; ?>">

        <div class="form-grid">
            <?php
            $camposTexto = [
                "nome_completo" => "Nome",
                "documento_valor" => "CPF",
                "rg" => "RG",
                "data_nascimento" => "Data de Nascimento",
                "cidade_nascimento" => "Naturalidade",
                "sexo" => "Sexo",
                "status_diploma" => "Status do Registro",
                "nome_curso" => "Nome do Curso",
                "reconhecimento_mec_curso" => "Reconhecimento MEC do Curso",
                "endereco_instituicao" => "Endereço da Instituição",
                "nome_instituicao" => "Nome da Instituição",
                "reconhecimento_mec_instituicao" => "Reconhecimento MEC da Instituição",
                "data_inicio" => "Data de Início",
                "data_fim_curso_superior" => "Data de Conclusão",
                "data_colecao_grau" => "Data da Colação de Grau",
                "data_expedicao" => "Data de Expedição do Diploma",
                "data_validade" => "Data de Validade",
                "motivo_cancelamento" => "Motivo do Cancelamento",
                "codigo_consulta" => "Código de Consulta"
            ];

            foreach ($camposTexto as $campo => $label) {
                $valor = isset($aluno[$campo]) && strpos($campo, 'data') !== false ? formatarData($aluno[$campo]) : htmlspecialchars($aluno[$campo]);
                ?>
                <div class="form-group">
                    <label><?php echo $label; ?>:</label>
                    <input type="text" name="<?php echo $campo; ?>" value="<?php echo $valor; ?>" disabled>
                    <button type="button" onclick="habilitarEdicao('<?php echo $campo; ?>')">✏️ Editar</button>
                </div>
                <?php
            }
            ?>
        </div>

        <!-- Upload de Documentos -->
        <h3>Documentos:</h3>
        <div class="form-grid">
            <?php
            $camposArquivos = [
                "arquivo_diploma" => "Arquivo do Diploma (PDF)",
                "arquivo_historico" => "Arquivo do Histórico (PDF)",
                "arquivo_declaracao" => "Arquivo da Declaração (PDF)",
                "arquivo_xml" => "Arquivo XML"
            ];

            foreach ($camposArquivos as $campo => $label) {
                ?>
                <div class="form-group">
                    <label><?php echo $label; ?>:</label>
                    <input type="file" id="<?php echo $campo; ?>" name="<?php echo $campo; ?>" accept=".pdf, .xml">
                    <button type="button" onclick="enviarArquivo('<?php echo $campo; ?>')">📤 Enviar</button>
                    <div id="status_<?php echo $campo; ?>"></div>
                    <?php if (!empty($aluno[$campo])): ?>
                        <a href="<?php echo $uploadPath . rawurlencode(basename($aluno[$campo])); ?>" target="_blank">📄 Ver Arquivo</a>
                    <?php endif; ?>
                </div>
                <?php
            }
            ?>
        </div>

        <div class="form-buttons">
            <button type="button" onclick="salvarEdicao()">✅ Confirmar Edição</button>
            <button type="button" onclick="cancelarEdicao()">❌ Cancelar</button>
        </div>
    </form>
</div>

</body>
</html>
