<?php
require dirname(__DIR__, 3) . '/arquivos_privados/config/db.php';

header('Content-Type: application/json'); // Garante que o retorno seja JSON

if ($_SERVER["REQUEST_METHOD"] == "POST") {
    try {
        // Gera um código único para consulta
        $codigo_consulta = uniqid();

        // Prepara a query SQL
        $stmt = $pdo->prepare("
            INSERT INTO uniasselvi_alunos 
            (nome, naturalidade, cpf, rg, data_nascimento, sexo, status_registro, 
             nome_curso, reconhecimento_mec, endereco_instituicao, nome_instituicao, 
             reconhecimento_mec_instituicao, data_inicio, data_conclusao, data_colecao_grau, data_expedicao, 
             arquivo_diploma, arquivo_historico, arquivo_declaracao, arquivo_xml, codigo_consulta) 
            VALUES 
            (:nome, :naturalidade, :cpf, :rg, :data_nascimento, :sexo, :status_registro, 
             :nome_curso, :reconhecimento_mec, :endereco_instituicao, :nome_instituicao, 
             :reconhecimento_mec_instituicao, :data_inicio, :data_conclusao, :data_colecao_grau, :data_expedicao, 
             :arquivo_diploma, :arquivo_historico, :arquivo_declaracao, :arquivo_xml, :codigo_consulta)
        ");

        // Converte arquivos vazios para NULL para evitar erros
        $arquivo_diploma = !empty($_POST['arquivo_diploma']) ? $_POST['arquivo_diploma'] : NULL;
        $arquivo_historico = !empty($_POST['arquivo_historico']) ? $_POST['arquivo_historico'] : NULL;
        $arquivo_declaracao = !empty($_POST['arquivo_declaracao']) ? $_POST['arquivo_declaracao'] : NULL;
        $arquivo_xml = !empty($_POST['arquivo_xml']) ? $_POST['arquivo_xml'] : NULL;

        // Executa o SQL
        $stmt->execute([
            ':nome' => $_POST['nome'],
            ':naturalidade' => $_POST['naturalidade'],
            ':cpf' => $_POST['cpf'],
            ':rg' => $_POST['rg'],
            ':data_nascimento' => $_POST['data_nascimento'],
            ':sexo' => $_POST['sexo'],
            ':status_registro' => $_POST['status_registro'],
            ':nome_curso' => $_POST['nome_curso'],
            ':reconhecimento_mec' => $_POST['reconhecimento_mec'],
            ':endereco_instituicao' => $_POST['endereco_instituicao'],
            ':nome_instituicao' => $_POST['nome_instituicao'],
            ':reconhecimento_mec_instituicao' => $_POST['reconhecimento_mec_instituicao'],
            ':data_inicio' => $_POST['data_inicio'],
            ':data_conclusao' => $_POST['data_conclusao'],
            ':data_colecao_grau' => $_POST['data_colecao_grau'],
            ':data_expedicao' => $_POST['data_expedicao'],
            ':arquivo_diploma' => $arquivo_diploma,
            ':arquivo_historico' => $arquivo_historico,
            ':arquivo_declaracao' => $arquivo_declaracao,
            ':arquivo_xml' => $arquivo_xml,
            ':codigo_consulta' => $codigo_consulta
        ]);

        // Retorna um JSON de sucesso para o JavaScript
        echo json_encode(["success" => true, "codigoConsulta" => $codigo_consulta]);

    } catch (PDOException $e) {
        // Se houver erro, retorna um JSON com a mensagem de erro
        echo json_encode(["success" => false, "error" => $e->getMessage()]);
    }
} else {
    echo json_encode(["success" => false, "error" => "Método inválido."]);
}

exit();
?>
