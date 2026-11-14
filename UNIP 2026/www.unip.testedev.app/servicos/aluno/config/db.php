<?php
// Credenciais reais ficam em _secreta/db.php, na raiz do site — fora da
// pasta pública deste módulo (servicos/aluno). O arquivo retorna um array.
$credenciais = require __DIR__ . '/../../../_secreta/db.php';

$servername = $credenciais['host'];
$username = $credenciais['user'];
$password = $credenciais['pass'];
$dbname = $credenciais['db'];
$charset = $credenciais['charset'] ?? 'utf8mb4';

// Conexão MySQLi (para códigos antigos)
$conn = new mysqli($servername, $username, $password, $dbname);
if ($conn->connect_error) {
    die("Erro na conexão (MySQLi): " . $conn->connect_error);
}

// Conexão PDO (para novos códigos)
try {
    $pdo = new PDO("mysql:host=$servername;dbname=$dbname;charset=$charset", $username, $password);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
} catch (PDOException $e) {
    die("Erro na conexão (PDO): " . $e->getMessage());
}
?>
