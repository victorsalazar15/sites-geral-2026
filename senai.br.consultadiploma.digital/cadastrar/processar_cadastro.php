<?php
include '../../public/functions/db.php';

// Função para tratar valores vazios e definir como NULL
function tratarInput($valor) {
    return isset($valor) && trim($valor) !== "" ? "'".$valor."'" : "NULL";
}

// Receber os dados do formulário
$nome_completo = tratarInput($_POST['nome_completo']);
$nascimento = tratarInput($_POST['nascimento']);
$cidade_nascimento = tratarInput($_POST['cidade_nascimento']);
$rg = tratarInput($_POST['rg']);
$cpf = tratarInput($_POST['cpf']);
$orgao_expedidor = tratarInput($_POST['orgao_expedidor']);
$pai_mae = tratarInput($_POST['pai_mae']);
$titulo_eleitor = tratarInput($_POST['titulo_eleitor']);
$nome_curso = tratarInput($_POST['nome_curso']);
$data_conclusao = tratarInput($_POST['data_conclusao']);
$cidade_conclusao = tratarInput($_POST['cidade_conclusao']);
$escola_ensino_medio = tratarInput($_POST['escola_ensino_medio']);
$data_conclusao_medio = tratarInput($_POST['data_conclusao_medio']);

// Geração do número aleatório de 11 dígitos
$codigo_consulta = str_pad(mt_rand(1, 99999999999), 11, '0', STR_PAD_LEFT);

// Upload de arquivos (se enviados)
$foto_3x4 = isset($_FILES["foto_3x4"]["name"]) && $_FILES["foto_3x4"]["name"] !== "" ? "../alunos/uploads/" . basename($_FILES["foto_3x4"]["name"]) : NULL;
$assinatura = isset($_FILES["assinatura"]["name"]) && $_FILES["assinatura"]["name"] !== "" ? "../alunos/uploads/" . basename($_FILES["assinatura"]["name"]) : NULL;

// Mover arquivos apenas se não estiverem vazios
if (!is_null($foto_3x4)) {
    move_uploaded_file($_FILES["foto_3x4"]["tmp_name"], $foto_3x4);
}
if (!is_null($assinatura)) {
    move_uploaded_file($_FILES["assinatura"]["tmp_name"], $assinatura);
}

// Preparar query SQL
$sql = "INSERT INTO senai_alunos (
            nome_completo, nascimento, cidade_nascimento, rg, cpf, orgao_expedidor, pai_mae, 
            titulo_eleitor, nome_curso, data_conclusao, cidade_conclusao, escola_ensino_medio, 
            data_conclusao_medio, foto_3x4, assinatura, codigo_consulta
        ) VALUES (
            $nome_completo, $nascimento, $cidade_nascimento, $rg, $cpf, 
            $orgao_expedidor, $pai_mae, $titulo_eleitor, $nome_curso, $data_conclusao, 
            $cidade_conclusao, $escola_ensino_medio, $data_conclusao_medio, 
            " . (!is_null($foto_3x4) ? "'$foto_3x4'" : "NULL") . ", 
            " . (!is_null($assinatura) ? "'$assinatura'" : "NULL") . ", 
            '$codigo_consulta'
        )";

// Executar a query
if ($conn->query($sql) === TRUE):
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sucesso!</title>
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
    <style>
        body {
            margin: 0;
            font-family: Arial, sans-serif;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            background: linear-gradient(135deg, #e6ffed, #e0ffe0);
            color: #333;
            animation: fadeIn 1.5s ease-in-out;
        }

        @keyframes fadeIn {
            from { opacity: 0; }
            to { opacity: 1; }
        }

        .success-container {
            text-align: center;
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0px 10px 20px rgba(0, 0, 0, 0.2);
            transform: scale(0.9);
            animation: popUp 0.6s ease-in-out forwards;
        }

        @keyframes popUp {
            to { transform: scale(1); }
        }

        .success-container i {
            font-size: 60px;
            color: #28a745;
            animation: bounce 1.5s infinite;
        }

        @keyframes bounce {
            0%, 100% { transform: translateY(0); }
            50% { transform: translateY(-10px); }
        }

        h1 {
            margin-top: 20px;
            font-size: 28px;
            color: #333;
        }

        p {
            font-size: 18px;
            margin-top: 10px;
            color: #555;
        }

        a {
            display: inline-block;
            margin-top: 20px;
            text-decoration: none;
            background: #28a745;
            color: white;
            padding: 10px 20px;
            border-radius: 5px;
            transition: background 0.3s;
        }

        a:hover {
            background: #218838;
        }
    </style>
</head>
<body>
    <div class="success-container">
        <i class="fas fa-check-circle"></i>
        <h1>Formulário Enviado com Sucesso!</h1>
        <p>Seu cadastro foi realizado com sucesso.</p>
        <a href="index.php">Voltar ao início</a>
    </div>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/js/all.min.js"></script>
</body>
</html>

<?php
else:
    echo "Erro ao cadastrar: " . $conn->error;
endif;

// Fechar conexão
$conn->close();
?>
