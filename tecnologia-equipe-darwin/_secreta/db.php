<?php
declare(strict_types=1);

/**
 * Credenciais do banco de dados (MySQL/MariaDB).
 *
 * Este arquivo fica fora do alcance da URL (veja _secreta/.htaccess) e nao
 * deve ser versionado em git — adicione "_secreta/db.php" ao .gitignore do
 * projeto assim que ele virar um repositorio.
 *
 * Em produção (VPS), preencha com as credenciais do banco que já existe lá
 * (tabelas dados_global e doc_br — ver _secreta/schema.sql). Se este arquivo
 * já existir no servidor com as credenciais reais, NÃO sobrescreva-o ao
 * publicar — ele não deve ser substituído pelo arquivo de desenvolvimento.
 */

return [
    'host'    => 'localhost',
    'port'    => 3306,
    'dbname'  => 'cruzeiroforte',
    'user'    => 'root',
    'pass'    => '',
    'charset' => 'utf8mb4',
];
