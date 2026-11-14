<?php
$servername = "101.99.94.220";
$username = "comprardiploma_registros";
$password = "Scorpion@247866";
$dbname = "comprardiploma_registros";

// Conexão MySQLi (para códigos antigos)
$conn = new mysqli($servername, $username, $password, $dbname);
if ($conn->connect_error) {
    die("Erro na conexão (MySQLi): " . $conn->connect_error);
}

// Conexão PDO (para novos códigos)
try {
    $pdo = new PDO("mysql:host=$servername;dbname=$dbname;charset=utf8mb4", $username, $password);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
} catch (PDOException $e) {
    die("Erro na conexão (PDO): " . $e->getMessage());
}
?>
