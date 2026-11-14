<?php

// Configuração fixa para o banco local Scorpion (sem senha)
$servername = 'localhost';     // ou '127.0.0.1'
$username   = 'root';          // usuário padrão do MySQL local
$password   = '';              // sem senha
$dbname     = 'Scorpion';      // nome exato do banco (case-sensitive)
$charset    = 'utf8mb4';       // padrão recomendado

// Reporta erros de forma clara
mysqli_report(MYSQLI_REPORT_ERROR | MYSQLI_REPORT_STRICT);

// Conexão MySQLi (mais simples e comum no seu projeto)
$conn = new mysqli($servername, $username, $password, $dbname);

if ($conn->connect_error) {
    die("Falha na conexão MySQLi: " . $conn->connect_error);
}

$conn->set_charset($charset);

// Conexão PDO (mantida para compatibilidade com partes do código que usam PDO)
try {
    $dsn = "mysql:host={$servername};dbname={$dbname};charset={$charset}";
    $pdo = new PDO($dsn, $username, $password, [
        PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES  => false,
    ]);
} catch (PDOException $e) {
    die("Falha na conexão PDO: " . $e->getMessage());
}

// Opcional: teste rápido (remova depois)
echo "<!-- Conectado ao banco local Scorpion com sucesso -->";

?>