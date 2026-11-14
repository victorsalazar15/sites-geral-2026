<?php
include '../public/functions/db.php';

$user_id = $_POST['user_id'];
$nome = $_POST['nome'];
$cpf = $_POST['cpf'];
$data_nascimento = $_POST['data_nascimento'];
$rg = $_POST['rg'];
$naturalidade = $_POST['naturalidade'];
$sexo = $_POST['sexo'];
$status_diploma = $_POST['status_diploma'];
$numero_registro = $_POST['numero_registro'];
$codigo_consulta = $_POST['codigo_consulta'];
$instituicao = $_POST['instituicao'];

// Recuperar o ID do curso, o ID do tipo e o nome do tipo do curso com base no nome do curso selecionado
$curso_nome = $_POST['curso_superior'];
$curso_id = null;
$tipo_id = null;
$tipo_curso = null;

// Consulta para pegar o ID do curso e o tipo de curso
$sql_curso = "SELECT c.id AS curso_id, c.nome AS curso_nome, t.id AS tipo_id, t.nome AS tipo_curso 
              FROM cursos_estacio c 
              JOIN tipos_curso t ON c.tipo_id = t.id 
              WHERE CONCAT(t.nome, ' - ', c.nome) = ?"; // Garante que está buscando pelo nome completo no mesmo formato do select

$stmt = $conn->prepare($sql_curso);
$stmt->bind_param("s", $curso_nome);
$stmt->execute();
$stmt->bind_result($curso_id, $curso_nome, $tipo_id, $tipo_curso);
$stmt->fetch();
$stmt->close();

// Atualizar os dados do usuário na tabela users
$sql_user = "UPDATE users SET 
    nome = ?, 
    cpf = ?, 
    data_nascimento = ?, 
    rg = ?, 
    naturalidade = ?, 
    sexo = ?, 
    status_diploma = ?, 
    numero_registro = ?, 
    codigo_consulta = ?, 
    instituicao = ?, 
    curso_id = ?, 
    curso_superior = ?, 
    tipo_id = ?, 
    tipo_curso = ?
    WHERE id = ?";

$stmt_update = $conn->prepare($sql_user);
$stmt_update->bind_param("ssssssssssisssi", 
    $nome, $cpf, $data_nascimento, $rg, $naturalidade, $sexo, 
    $status_diploma, $numero_registro, $codigo_consulta, $instituicao, 
    $curso_id, $curso_nome, $tipo_id, $tipo_curso, $user_id);

if ($stmt_update->execute()) {
    echo "Atualização realizada com sucesso!";
} else {
    echo "Erro ao atualizar os dados.";
}

$stmt_update->close();

// Atualizar dados na tabela user_details
$sql_details = "UPDATE user_details SET 
    curso_superior = '$_POST[curso_superior]', 
    data_conclusao_superior = '$_POST[data_conclusao_superior]', 
    cidade_conclusao_superior = '$_POST[cidade_conclusao_superior]',
    estado = '$_POST[estado]', 
    escola_medio = '$_POST[escola_medio]', 
    data_conclusao_medio = '$_POST[data_conclusao_medio]', 
    whatsapp = '$_POST[whatsapp]', 
    telegram = '$_POST[telegram]', 
    orgao_expedidor = '$_POST[orgao_expedidor]', 
    titulo_eleitor = '$_POST[titulo_eleitor]', 
    nome_mae = '$_POST[nome_mae]', 
    nome_pai = '$_POST[nome_pai]'
    WHERE user_id = $user_id";
$conn->query($sql_details);

// Upload de arquivos
if (isset($_FILES['foto_3x4']) && $_FILES['foto_3x4']['error'] == 0) {
    $foto_3x4 = basename($_FILES['foto_3x4']['name']);
    move_uploaded_file($_FILES['foto_3x4']['tmp_name'], "../public/uploads/" . $foto_3x4);

    $sql_update_foto = "UPDATE user_details SET foto_3x4 = '$foto_3x4' WHERE user_id = $user_id";
    $conn->query($sql_update_foto);
}

if (isset($_FILES['assinatura']) && $_FILES['assinatura']['error'] == 0) {
    $assinatura = basename($_FILES['assinatura']['name']);
    move_uploaded_file($_FILES['assinatura']['tmp_name'], "../public/uploads/" . $assinatura);

    $sql_update_assinatura = "UPDATE user_details SET assinatura = '$assinatura' WHERE user_id = $user_id";
    $conn->query($sql_update_assinatura);
}

echo "Atualização bem-sucedida!";
?>
