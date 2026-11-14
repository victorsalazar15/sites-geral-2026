<?php
declare(strict_types=1);

/**
 * Página de bloqueio. Chamada por index.php quando avaliar_requisicao()
 * recusa a requisição. O código HTTP e o texto já foram definidos por quem
 * chamou — este arquivo só desenha a mensagem, igual para qualquer visitante
 * que caia aqui.
 */

if (!isset($status)) {
    $status = 403;
}
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Acesso bloqueado — Faculdade de Tecnologia Equipe Darwin</title>
<link rel="icon" href="assets/img/favicon.ico?v=<?= (int) (@filemtime(__DIR__ . '/assets/img/favicon.ico') ?: time()) ?>" sizes="any">
<link rel="icon" type="image/png" href="assets/img/favicon.png?v=<?= (int) (@filemtime(__DIR__ . '/assets/img/favicon.png') ?: time()) ?>" sizes="512x512">
<link rel="stylesheet" href="assets/styles.css?v=<?= (int) (@filemtime(__DIR__ . '/assets/styles.css') ?: time()) ?>">
</head>
<body>

<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="index.php">
      <img class="brand-mark" src="assets/img/logo.png?v=<?= (int) (@filemtime(__DIR__ . '/assets/img/logo.png') ?: time()) ?>" alt="Faculdade de Tecnologia Equipe Darwin" height="32">
    </a>
  </div>
</header>

<main class="wrap" style="padding-top:56px; padding-bottom:64px;">
  <div class="aviso aviso-erro" role="alert" style="max-width:640px; margin:0 auto;">
    <h2>Acesso bloqueado</h2>
    <p>
      Esta requisição foi recusada por medidas de proteção contra uso automatizado
      do formulário de consulta.
    </p>
    <p class="aviso-nota">
      Se você é uma pessoa e chegou aqui por engano, aguarde um minuto e tente
      novamente pelo navegador, em <a href="index.php">index.php</a>.
      Código de resposta: <?= (int) $status ?>.
    </p>
  </div>
</main>

</body>
</html>
