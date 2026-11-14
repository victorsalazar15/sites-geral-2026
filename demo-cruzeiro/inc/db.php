<?php
declare(strict_types=1);

/**
 * Conexao com o banco de dados (MySQL/MariaDB).
 *
 * As credenciais vem de _secreta/db.php, uma pasta bloqueada por .htaccess e
 * fora do repositorio git. Se o arquivo nao existir ou a conexao falhar, as
 * funcoes daqui retornam null e quem chamou cai de volta para os dados de
 * demonstracao em inc/certificados.php — o site continua funcionando mesmo
 * sem banco configurado.
 */

/** @return array<string, mixed>|null */
function config_banco(): ?array
{
    static $carregado = false;
    static $config = null;

    if ($carregado) {
        return $config;
    }
    $carregado = true;

    $caminho = __DIR__ . '/../_secreta/db.php';

    if (!is_file($caminho)) {
        return null;
    }

    $dados = require $caminho;
    $config = is_array($dados) ? $dados : null;

    return $config;
}

function obter_conexao_pdo(): ?PDO
{
    static $tentou = false;
    static $pdo = null;

    if ($tentou) {
        return $pdo;
    }
    $tentou = true;

    $cfg = config_banco();

    if ($cfg === null) {
        return null;
    }

    try {
        $dsn = sprintf(
            'mysql:host=%s;port=%d;dbname=%s;charset=%s',
            $cfg['host'] ?? 'localhost',
            (int) ($cfg['port'] ?? 3306),
            $cfg['dbname'] ?? $cfg['db'] ?? '',
            $cfg['charset'] ?? 'utf8mb4'
        );

        $pdo = new PDO($dsn, (string) ($cfg['user'] ?? ''), (string) ($cfg['pass'] ?? ''), [
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES   => false,
            PDO::ATTR_TIMEOUT            => 3,
        ]);
    } catch (Throwable $erro) {
        error_log('[cruzeiro-forte] banco indisponivel: ' . $erro->getMessage());
        $pdo = null;
    }

    return $pdo;
}
