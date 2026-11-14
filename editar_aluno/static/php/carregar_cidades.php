<?php
include '../public/functions/db.php';

if (isset($_POST['estado_id'])) {
    $estado_id = $_POST['estado_id']; // ID do estado enviado via AJAX
    
    // Carregar as cidades para o estado selecionado
    $sql_cidades = "SELECT id, nome FROM cidades_brasil WHERE estado_id = ? ORDER BY nome";
    $stmt_cidades = $conn->prepare($sql_cidades);
    $stmt_cidades->bind_param("i", $estado_id);
    $stmt_cidades->execute();
    $result_cidades = $stmt_cidades->get_result();
    
    $cidades = [];
    while ($cidade = $result_cidades->fetch_assoc()) {
        $cidades[] = $cidade;
    }
    
    // Retornar as cidades em formato JSON
    echo json_encode($cidades);
    exit();
}
?>
