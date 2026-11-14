<?php
require '../config/db.php';
require '../inc/certificados.php';

header('Content-Type: application/json'); // Garante que o retorno seja JSON

if ($_SERVER["REQUEST_METHOD"] == "POST") {
    try {
        // Tipo decide o prefixo do codigo_consulta (TC = técnico, CF = treinamento/superior)
        $tipo_registro = ($_POST['tipo_registro'] ?? '') === 'tecnico' ? 'tecnico' : 'treinamento';
        $codigo_consulta = gerar_codigo_consulta($pdo, $tipo_registro);

        // documento_valor é armazenado só com dígitos
        $documento_valor = normalizar_documento_valor($_POST['documento_valor']);

        // Converte campos opcionais vazios para NULL para evitar erros
        $arquivo_diploma = !empty($_POST['arquivo_diploma']) ? $_POST['arquivo_diploma'] : NULL;
        $arquivo_historico = !empty($_POST['arquivo_historico']) ? $_POST['arquivo_historico'] : NULL;
        $arquivo_declaracao = !empty($_POST['arquivo_declaracao']) ? $_POST['arquivo_declaracao'] : NULL;
        $arquivo_xml = !empty($_POST['arquivo_xml']) ? $_POST['arquivo_xml'] : NULL;
        $reconhecimento_mec_curso = !empty($_POST['reconhecimento_mec_curso']) ? $_POST['reconhecimento_mec_curso'] : NULL;
        $reconhecimento_mec_instituicao = !empty($_POST['reconhecimento_mec_instituicao']) ? $_POST['reconhecimento_mec_instituicao'] : NULL;
        $data_validade = !empty($_POST['data_validade']) ? $_POST['data_validade'] : NULL;

        $pdo->beginTransaction();

        // Prepara a query SQL - dados principais em dados_global
        $stmt = $pdo->prepare("
            INSERT INTO dados_global
            (nome_completo, cidade_nascimento, documento_valor, data_nascimento, sexo, status_diploma,
             nome_curso, reconhecimento_mec_curso, endereco_instituicao, nome_instituicao,
             reconhecimento_mec_instituicao, data_inicio, data_fim_curso_superior, data_colecao_grau, data_expedicao,
             data_validade, arquivo_diploma, arquivo_historico, arquivo_declaracao, arquivo_xml, codigo_consulta)
            VALUES
            (:nome_completo, :cidade_nascimento, :documento_valor, :data_nascimento, :sexo, :status_diploma,
             :nome_curso, :reconhecimento_mec_curso, :endereco_instituicao, :nome_instituicao,
             :reconhecimento_mec_instituicao, :data_inicio, :data_fim_curso_superior, :data_colecao_grau, :data_expedicao,
             :data_validade, :arquivo_diploma, :arquivo_historico, :arquivo_declaracao, :arquivo_xml, :codigo_consulta)
        ");

        // Executa o SQL
        $stmt->execute([
            ':nome_completo' => $_POST['nome_completo'],
            ':cidade_nascimento' => $_POST['cidade_nascimento'],
            ':documento_valor' => $documento_valor,
            ':data_nascimento' => $_POST['data_nascimento'],
            ':sexo' => $_POST['sexo'],
            ':status_diploma' => $_POST['status_diploma'],
            ':nome_curso' => $_POST['nome_curso'],
            ':reconhecimento_mec_curso' => $reconhecimento_mec_curso,
            ':endereco_instituicao' => $_POST['endereco_instituicao'],
            ':nome_instituicao' => $_POST['nome_instituicao'],
            ':reconhecimento_mec_instituicao' => $reconhecimento_mec_instituicao,
            ':data_inicio' => $_POST['data_inicio'],
            ':data_fim_curso_superior' => $_POST['data_fim_curso_superior'],
            ':data_colecao_grau' => $_POST['data_colecao_grau'],
            ':data_expedicao' => $_POST['data_expedicao'],
            ':data_validade' => $data_validade,
            ':arquivo_diploma' => $arquivo_diploma,
            ':arquivo_historico' => $arquivo_historico,
            ':arquivo_declaracao' => $arquivo_declaracao,
            ':arquivo_xml' => $arquivo_xml,
            ':codigo_consulta' => $codigo_consulta
        ]);

        $dados_id = $pdo->lastInsertId();

        // Dados complementares (Brasil) em doc_br, ligados por dados_id
        $stmtDoc = $pdo->prepare("INSERT INTO doc_br (dados_id, rg) VALUES (:dados_id, :rg)");
        $stmtDoc->execute([
            ':dados_id' => $dados_id,
            ':rg' => $_POST['rg']
        ]);

        $pdo->commit();

        // Retorna um JSON de sucesso para o JavaScript
        echo json_encode(["success" => true, "codigoConsulta" => $codigo_consulta]);

    } catch (PDOException $e) {
        if ($pdo->inTransaction()) {
            $pdo->rollBack();
        }
        // Se houver erro, retorna um JSON com a mensagem de erro
        echo json_encode(["success" => false, "error" => $e->getMessage()]);
    }
} else {
    echo json_encode(["success" => false, "error" => "Método inválido."]);
}

exit();
?>
