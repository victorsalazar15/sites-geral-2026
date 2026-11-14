<?php
include '../public/functions/db.php';

// Ativa logs de erro para depuração
ini_set('display_errors', 1);
ini_set('display_startup_errors', 1);
error_reporting(E_ALL);

// Cria diretório de logs se não existir
$logDir = "../public/logs/";
if (!file_exists($logDir)) {
    mkdir($logDir, 0777, true);
}

// Detecta sistema operacional para definir o caminho do Poppler
$os = PHP_OS_FAMILY;
if ($os === 'Windows') {
    $popplerPath = realpath("../public/biblioteca/poppler/24.08.0-0/bin/pdftoppm.exe");
} else {
    $popplerPath = "/usr/bin/pdftoppm"; // Caminho do Poppler na VPS (Linux)
}

if (!$popplerPath || !file_exists($popplerPath)) {
    die("Erro: O Poppler não foi encontrado no caminho especificado.");
}

if ($_SERVER["REQUEST_METHOD"] == "POST") {
    $user_id = $_POST['user_id'] ?? null;
    if (!$user_id) {
        die("Erro: ID do usuário não recebido.");
    }

    // Obtém o número de registro do usuário
    $stmt = $conn->prepare("SELECT numero_registro FROM users WHERE id = ?");
    $stmt->bind_param("i", $user_id);
    $stmt->execute();
    $stmt->bind_result($numero_registro);
    $stmt->fetch();
    $stmt->close();

    if (!$numero_registro) {
        die("Erro: Número de registro do usuário não encontrado.");
    }

    // Lista de documentos permitidos
    $documentos = ['diploma', 'historico', 'declaracao_conclusao', 'certidao_colacao'];

    // Define diretório de uploads
    $uploadDir = "../public/documentos/";

    if (!file_exists($uploadDir)) {
        if (!mkdir($uploadDir, 0777, true)) {
            die("Erro ao criar o diretório de uploads.");
        } else {
            chmod($uploadDir, 0777);
        }
    }

    if (!is_writable($uploadDir)) {
        die("Erro: O diretório de uploads não tem permissões de escrita.");
    }

    foreach ($documentos as $documento) {
        if (!empty($_FILES[$documento]['name'])) {
            if ($_FILES[$documento]['error'] != 0) {
                die("Erro ao enviar o documento '$documento'. Código de erro: " . $_FILES[$documento]['error']);
            }

            // Define nome do arquivo baseado no número de registro
            $extensao = pathinfo($_FILES[$documento]['name'], PATHINFO_EXTENSION);
            $filename = $numero_registro . "_" . $documento . "." . $extensao;
            $targetPath = $uploadDir . $filename;

            // Remove arquivos anteriores antes de salvar o novo
            array_map('unlink', glob($uploadDir . $numero_registro . "_" . $documento . ".*"));

            // Move o arquivo para a pasta de uploads
            if (move_uploaded_file($_FILES[$documento]['tmp_name'], $targetPath)) {
                if (!file_exists($targetPath)) {
                    die("Erro crítico: O arquivo '$documento' não foi salvo corretamente.");
                }

                // Converte o PDF para WebP (todas as páginas)
                $outputImageBase = $uploadDir . $numero_registro . "_" . $documento;
                $cmd = "\"$popplerPath\" -png \"$targetPath\" \"$outputImageBase\"";
                
                exec($cmd . " 2>&1", $output, $return_var);

                // Salva logs para depuração
                file_put_contents("$logDir/conversao.log", print_r([
                    "Comando Executado" => $cmd,
                    "Saída" => $output,
                    "Código de Retorno" => $return_var
                ], true), FILE_APPEND);

                if ($return_var !== 0) {
                    die("Erro ao converter PDF para WebP. Código de retorno: $return_var. Veja o log em $logDir/conversao.log");
                }

                // Converte todas as páginas PNG geradas para WebP
                $pagina = 1;
                while (true) {
                    $pngImage = "{$outputImageBase}-{$pagina}.png";
                    $webpImage = "{$outputImageBase}_{$pagina}.webp";

                    if (!file_exists($pngImage)) {
                        if ($pagina == 1) {
                            die("Erro: Nenhuma imagem PNG foi gerada pelo Poppler.");
                        }
                        break; // Sai do loop quando não houver mais imagens
                    }

                    $image = imagecreatefrompng($pngImage);
                    if ($image) {
                        imagewebp($image, $webpImage, 80);
                        imagedestroy($image);
                        unlink($pngImage); // Remove PNG após conversão
                    } else {
                        die("Erro ao processar a conversão para WebP na página $pagina.");
                    }

                    $pagina++;
                }

                // Atualiza o banco de dados desativando a versão ativa e ativando a nova
                $campo_ativo = $documento;
                $campo_inativo = $documento . "_inativa";

                $sql_disable = "UPDATE users SET $campo_ativo = NULL WHERE id = ?";
                $stmt_disable = $conn->prepare($sql_disable);
                $stmt_disable->bind_param("i", $user_id);
                $stmt_disable->execute();

                $sql = "UPDATE users SET $campo_inativo = ? WHERE id = ?";
                $stmt = $conn->prepare($sql);
                $stmt->bind_param("si", $filename, $user_id);

                if ($stmt->execute()) {
                    echo "Documento '$documento' enviado e convertido com sucesso para WebP! Todas as páginas foram processadas.";
                } else {
                    die("Erro ao salvar '$documento' no banco de dados.");
                }
            } else {
                die("Erro ao mover o arquivo '$documento'. Verifique as permissões da pasta.");
            }
        }
    }
}
?>
