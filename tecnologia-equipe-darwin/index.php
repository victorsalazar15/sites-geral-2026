<?php
declare(strict_types=1);

session_start();

require __DIR__ . '/inc/protecao.php';
require __DIR__ . '/inc/helpers.php';
require __DIR__ . '/inc/certificados.php';

header('Content-Type: text/html; charset=utf-8');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header('Referrer-Policy: same-origin');

$avaliacao = avaliar_requisicao();

if ($avaliacao['bloqueado']) {
    // Mesma resposta para qualquer visitante que dispare a proteção — não
    // existe uma "página falsa" separada da real, só bloqueio honesto.
    http_response_code($avaliacao['status']);
    header('X-Robots-Tag: noindex, nofollow');
    header('Cache-Control: no-store');
    $status = $avaliacao['status'];
    require __DIR__ . '/bloqueado.php';
    exit;
}

$codigoBruto = '';
$consulta    = null;   // retorno de consultar_certificado()
$erro        = null;   // mensagem de erro do formulario
$protocolo   = '';
$momento     = new DateTimeImmutable('now');

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $codigoBruto = trim((string) ($_POST['codigo'] ?? ''));
} elseif (isset($_GET['codigo'])) {
    // Fluxo do QR Code impresso no certificado: index.php?codigo=CF-2026-7K4M2P
    $codigoBruto = trim((string) $_GET['codigo']);
}

if ($codigoBruto !== '') {
    $codigo = normalizar_codigo($codigoBruto);

    if (!consulta_permitida()) {
        $erro = 'Muitas consultas em sequência. Aguarde um minuto e tente novamente.';
    } elseif (preg_match('/^[A-Z]{2}-\d{4}-[A-Z0-9]{6}$/', $codigo) !== 1) {
        $erro = 'Código em formato inválido. O padrão é XX-AAAA-XXXXXX, como CF-2026-7K4M2P ou TC-2026-5M2K8Q.';
    } else {
        $consulta  = consultar_certificado($codigo);
        $protocolo = gerar_protocolo($codigo, $momento);
    }
}

$rotulos = [
    'valido'    => 'Diploma válido',
    'vencido'   => 'Diploma vencido',
    'cancelado' => 'Diploma cancelado',
];

// O tipo do registro escolhe o painel de campos (inc/painel_treinamento.php
// ou inc/painel_tecnico.php) — nunca o texto do código digitado pelo
// visitante. O prefixo (CF/TC) é só uma convenção de leitura humana.
$rotulosTipo = [
    'treinamento' => 'Curso superior',
    'tecnico'     => 'Curso técnico',
];

// Marca de versão pela data de modificação do arquivo: o navegador busca o
// CSS de novo sempre que ele muda, sem precisar de recarregamento forçado.
$versaoCss     = @filemtime(__DIR__ . '/assets/styles.css') ?: time();
$versaoJs      = @filemtime(__DIR__ . '/assets/mascara.js') ?: time();
$versaoLogo    = @filemtime(__DIR__ . '/assets/img/logo.png') ?: time();
$versaoFavicon = @filemtime(__DIR__ . '/assets/img/favicon.ico') ?: time();
$versaoBanner  = @filemtime(__DIR__ . '/assets/img/banner_consulta.jpg') ?: time();

$urlBase = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off' ? 'https://' : 'http://')
         . ($_SERVER['HTTP_HOST'] ?? 'cruzeiroforte.consultadiploma.digital');

$ogTitulo    = 'Consulta de Diploma — Faculdade de Tecnologia Equipe Darwin';
$ogDescricao = 'Verifique a autenticidade de diplomas emitidos pela Faculdade de Tecnologia Equipe Darwin usando o código de validação impresso no documento.';
$ogImagem    = $urlBase . '/assets/img/banner_consulta.jpg?v=' . (int) $versaoBanner;
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= e($ogTitulo) ?></title>
<meta name="description" content="<?= e($ogDescricao) ?>">
<meta name="theme-color" content="#1d1a4e">

<meta property="og:type" content="website">
<meta property="og:site_name" content="Faculdade de Tecnologia Equipe Darwin">
<meta property="og:url" content="<?= e($urlBase . '/index.php') ?>">
<meta property="og:title" content="<?= e($ogTitulo) ?>">
<meta property="og:description" content="<?= e($ogDescricao) ?>">
<meta property="og:image" content="<?= e($ogImagem) ?>">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="pt_BR">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="<?= e($ogTitulo) ?>">
<meta name="twitter:description" content="<?= e($ogDescricao) ?>">
<meta name="twitter:image" content="<?= e($ogImagem) ?>">

<link rel="icon" href="assets/img/favicon.ico?v=<?= (int) $versaoFavicon ?>" sizes="any">
<link rel="icon" type="image/png" href="assets/img/favicon.png?v=<?= (int) $versaoFavicon ?>" sizes="512x512">
<link rel="preconnect" href="https://rsms.me">
<link rel="stylesheet" href="https://rsms.me/inter/inter.css">
<link rel="stylesheet" href="assets/styles.css?v=<?= (int) $versaoCss ?>">
</head>
<body>

<a class="skip-link" href="#conteudo">Ir para o conteúdo</a>

<div class="topo-marca">
  <div class="wrap">
    <span><strong>Central oficial</strong><span class="separador">|</span>Validação pública de documentos acadêmicos</span>
    <span>Portal seguro<span class="separador">·</span>Protocolo registrado a cada consulta</span>
  </div>
</div>

<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="index.php">
      <img class="brand-mark" src="assets/img/logo.png?v=<?= (int) $versaoLogo ?>" alt="Faculdade de Tecnologia Equipe Darwin">
    </a>
    <p class="header-tag">Central de validação de documentos</p>
  </div>
</header>

<main id="conteudo">

  <section class="hero">
    <div class="wrap hero-inner">
      <span class="hero-badge">Verificação em tempo real</span>
      <h1>Consulta de <span class="destaque">Diploma</span></h1>
      <p class="hero-sub">
        Informe o código de validação impresso no rodapé do diploma para conferir
        se o documento foi realmente emitido pela Faculdade de Tecnologia Equipe Darwin e se continua válido.
      </p>

      <form class="consulta" method="post" action="index.php" novalidate>
        <!-- Campo-armadilha: invisível para pessoas, formulários automáticos
             costumam preenchê-lo. Ver honeypot_preenchido() em inc/protecao.php. -->
        <div class="campo-armadilha" aria-hidden="true">
          <label for="empresa">Não preencha este campo</label>
          <input id="empresa" name="empresa" type="text" tabindex="-1" autocomplete="off">
        </div>

        <div class="campo campo-codigo">
          <label for="codigo">Código de autenticidade</label>
          <input id="codigo" name="codigo" type="text" autocomplete="off" spellcheck="false"
                 placeholder="CF-2026-7K4M2P" value="<?= e($codigoBruto) ?>"
                 aria-describedby="ajuda-codigo" required>
          <p class="dica" id="ajuda-codigo">
            Formato CF-AAAA-XXXXXX para cursos superiores e TC-AAAA-XXXXXX para cursos técnicos.
            Pode digitar com ou sem traços.
          </p>
        </div>

        <div class="campo campo-acao">
          <button class="btn btn-primario" type="submit">
            <svg viewBox="0 0 20 20" aria-hidden="true" focusable="false" class="ico">
              <circle cx="9" cy="9" r="5.5" fill="none" stroke="currentColor" stroke-width="1.8"/>
              <path d="M13.2 13.2L17 17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
            </svg>
            <span>Validar documento</span>
          </button>
        </div>
      </form>
    </div>
  </section>

  <section class="resultado-area wrap" aria-live="polite">
<?php if ($erro !== null): ?>
    <div class="aviso aviso-erro" role="alert">
      <h2>Não foi possível consultar</h2>
      <p><?= e($erro) ?></p>
    </div>
<?php elseif ($consulta !== null && $consulta['resultado'] === 'nao_encontrado'): ?>
    <div class="aviso aviso-negativo" role="alert">
      <h2>Certificado não localizado</h2>
      <p>
        O código <strong class="mono"><?= e(normalizar_codigo($codigoBruto)) ?></strong> não consta
        na base de emissões da Faculdade de Tecnologia Equipe Darwin. Confira a digitação: 0 e O, 1 e I costumam ser trocados.
      </p>
      <p class="aviso-nota">
        Se o código estiver correto conforme o documento em mãos, o diploma não foi
        emitido por nós. Entre em contato com a secretaria antes de aceitá-lo.
      </p>
    </div>
<?php elseif ($consulta !== null && $consulta['resultado'] === 'encontrado'):
    $cert     = $consulta['certificado'];
    $situacao = $consulta['situacao'];
    ?>
    <article class="cartao-resultado situacao-<?= e($situacao) ?>">
      <header class="cartao-topo">
        <div>
          <p class="cartao-etiqueta">
            Resultado da consulta
            <span class="etiqueta-tipo"><?= e($rotulosTipo[$cert['tipo']] ?? $cert['tipo']) ?></span>
          </p>
          <h2 class="cartao-titulo"><?= e($rotulos[$situacao]) ?></h2>
        </div>
        <span class="selo selo-<?= e($situacao) ?>"><?= e(strtoupper($situacao)) ?></span>
      </header>

      <?php if ($situacao === 'cancelado'): ?>
      <p class="faixa faixa-cancelado">
        Documento cancelado pela emissora. <?= e((string) $cert['motivo']) ?>
      </p>
      <?php elseif ($situacao === 'vencido'): ?>
      <p class="faixa faixa-vencido">
        A emissão é autêntica, mas o prazo de validade venceu em
        <?= e(data_br($cert['validade'])) ?>. Procure a secretaria para regularizar a situação.
      </p>
      <?php else: ?>
      <p class="faixa faixa-valido">
        Emissão autêntica e dentro do prazo de validade.
      </p>
      <?php endif; ?>

<?php if (($cert['tipo'] ?? 'treinamento') === 'tecnico'): ?>
      <?php require __DIR__ . '/inc/painel_tecnico.php'; ?>
<?php else: ?>
      <?php require __DIR__ . '/inc/painel_treinamento.php'; ?>
<?php endif; ?>

      <footer class="cartao-rodape">
        <p class="carimbo">
          Consulta realizada em <?= e($momento->format('d/m/Y')) ?> às <?= e($momento->format('H:i')) ?>.
          Protocolo <span class="mono"><?= e($protocolo) ?></span>.
        </p>
        <button class="btn btn-secundario naoimprimir" type="button" onclick="window.print()">
          Imprimir comprovante
        </button>
      </footer>
    </article>
<?php endif; ?>
  </section>

  <section class="ajuda wrap">
    <h2>Dúvidas frequentes</h2>
    <div class="ajuda-grid">
      <article class="card-ajuda">
        <h3>Onde fica o código?</h3>
        <p>
          No rodapé do diploma, ao lado do QR Code, na linha
          <em>Código de autenticidade</em>. Ele também consta no e-mail de entrega do documento.
        </p>
      </article>
      <article class="card-ajuda">
        <h3>O código não foi encontrado</h3>
        <p>
          Confira se não houve troca entre os caracteres 0 e O, 1 e I. Persistindo,
          o documento não consta na nossa base e deve ser tratado como não autêntico.
        </p>
      </article>
      <article class="card-ajuda">
        <h3>Diploma vencido</h3>
        <p>
          A emissão continua autêntica, mas o prazo de validade do registro expirou.
          Procure a secretaria para regularizar a situação.
        </p>
      </article>
    </div>
  </section>

</main>

<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-marca">
      <p>Faculdade de Tecnologia Equipe Darwin</p>
      <p class="footer-legal">
        Instituição de ensino superior e técnico — treinamentos, capacitação profissional
        e emissão oficial de diplomas e certificados.
      </p>
    </div>
    <div class="footer-marca">
      <p>Central de validação</p>
      <p class="footer-legal">
        Esta página valida exclusivamente documentos emitidos pela própria Faculdade
        de Tecnologia Equipe Darwin. Toda consulta é registrada por protocolo único.
      </p>
    </div>
  </div>
  <div class="wrap footer-meta">
    <span>&copy; <?= (int) date('Y') ?> Faculdade de Tecnologia Equipe Darwin. Todos os direitos reservados.</span>
    <span>Documentos regidos pela legislação educacional vigente.</span>
  </div>
</footer>

<script src="assets/mascara.js?v=<?= (int) $versaoJs ?>" defer></script>
</body>
</html>
