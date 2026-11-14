<?php
require __DIR__ . '/../config/db.php';
require __DIR__ . '/../inc/certificados.php';

$certificado = null;

if (isset($_GET['codigo']) && !empty($_GET['codigo'])) {
    $codigo = trim($_GET['codigo']);
    // Data de confirmação é opcional; quando enviada, precisa bater com
    // colação, conclusão ou expedição/registro (ver data_confere_com_registro()).
    $dataInformada = isset($_GET['data_conclusao']) ? trim($_GET['data_conclusao']) : '';

    try {
        $linha = buscar_dados_global($pdo, $codigo);
        if ($linha && data_confere_com_registro($linha, $dataInformada)) {
            $certificado = mapear_linha_dados_global($linha);
        }
    } catch (PDOException $e) {
        die("Erro na consulta: " . $e->getMessage());
    }
}
?>

<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Consulta de Diploma</title>
    <link rel="stylesheet" href="../assets/css/styles_resultado.css">
<!-- Favicons -->
<link href="../../../assets/img/favicon.png" rel="icon">
<link href="../../../assets/img/apple-touch-icon.png" rel="apple-touch-icon">

    <!-- CSS -->
<link href="../../../assets/css/bootstrap.min.css" rel="stylesheet">
<link href="../../../assets/css/estilos.minf1c5.css?vs07122023" rel="stylesheet">

</head>
<body>

<!-- 🔹 Cabeçalho -->
<header style="margin-bottom:-5px">
  <div class="container-fluid pb-0">
    <nav class="fixed-top bg-white" style="z-index: 9999;">
      <ul class="nav links-topo justify-content-center justify-content-md-end">
        <li class="nav-item pt-1 d-none d-sm-none d-md-block"> <a href="https://www.unip.br/acessibilidade.aspx" title="Dicas de Acessibilidade" class="nav-link p-2" aria-label="Acessibilidade">
          <svg aria-labelledby="icon-accessible.svg" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 448 512" class="svg-fill-quaternary mb-2 svg-14">
            <path d="M423.9 255.8L411 413.1c-3.3 40.7-63.9 35.1-60.6-4.9l10-122.5-41.1 2.3c10.1 20.7 15.8 43.9 15.8 68.5 0 41.2-16.1 78.7-42.3 106.5l-39.3-39.3c57.9-63.7 13.1-167.2-74-167.2-25.9 0-49.5 9.9-67.2 26L73 243.2c22-20.7 50.1-35.1 81.4-40.2l75.3-85.7-42.6-24.8-51.6 46c-30 26.8-70.6-18.5-40.5-45.4l68-60.7c9.8-8.8 24.1-10.2 35.5-3.6 0 0 139.3 80.9 139.5 81.1 16.2 10.1 20.7 36 6.1 52.6L285.7 229l106.1-5.9c18.5-1.1 33.6 14.4 32.1 32.7zm-64.9-154c28.1 0 50.9-22.8 50.9-50.9C409.9 22.8 387.1 0 359 0c-28.1 0-50.9 22.8-50.9 50.9 0 28.1 22.8 50.9 50.9 50.9zM179.6 456.5c-80.6 0-127.4-90.6-82.7-156.1l-39.7-39.7C36.4 287 24 320.3 24 356.4c0 130.7 150.7 201.4 251.4 122.5l-39.7-39.7c-16 10.9-35.3 17.3-56.1 17.3z"></path>
          </svg>
          Acessibilidade </a> </li>
        <li class="nav-item pt-1 d-none d-sm-none d-md-block"> <a href="https://www.unip.br/atendimento" title="Confira os canais de atendimento da UNIP" class="nav-link p-2">
          <svg aria-labelledby="icon-phone-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" class="svg-fill-quaternary mb-2 svg-14">
            <path d="M497.39 361.8l-112-48a24 24 0 0 0-28 6.9l-49.6 60.6A370.66 370.66 0 0 1 130.6 204.11l60.6-49.6a23.94 23.94 0 0 0 6.9-28l-48-112A24.16 24.16 0 0 0 122.6.61l-104 24A24 24 0 0 0 0 48c0 256.5 207.9 464 464 464a24 24 0 0 0 23.4-18.6l24-104a24.29 24.29 0 0 0-14.01-27.6z"></path>
          </svg>
          Fale Conosco </a> </li>
        <li class="nav-item pt-1 d-none d-sm-none d-md-block"> <a href="#" class="dropdown-toggle nav-link p-2" data-toggle="dropdown" aria-haspopup="true" aria-expanded="false" title="Links R&aacute;pidos do Site">
          <svg width="200px" height="200px" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" class="mb-1 svg-20">
            <g>
              <path id="Vector" d="M8 12H16M15 8H17C19.2091 8 21 9.79086 21 12C21 14.2091 19.2091 16 17 16H15M9 8H7C4.79086 8 3 9.79086 3 12C3 14.2091 4.79086 16 7 16H9" stroke="#075ebd" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </g>
          </svg>
          Links R&aacute;pidos </a>
          <div class="dropdown-menu mt-1" data-display="static"> <a class="dropdown-item" href="https://www.unip.br/atendimento" title="Canais de Atendimento da UNIP">Atendimento</a> <a class="dropdown-item" href="https://inscricoes.unip.br/inscricao/central-candidato" title="Fa&ccedil;a sua matr&iacute;cula sem sair de casa">Fa&ccedil;a sua matr&iacute;cula</a> <a class="dropdown-item" href="https://www.unip.br/universidade/localidades" title="Confira a UNIP mais pr&oacute;xima de voc&ecirc;">Localidades</a> <a class="dropdown-item font-weight-bold" href="https://www.unip.br/reaberturadematricula" title="Reabra sua matr&iacute;cula">Reabertura de matr&iacute;cula</a> <a class="dropdown-item" href="https://www.unip.br/transferenciaimediata" title="Venha para a UNIP">Transfira-se pra UNIP</a> <a class="dropdown-item" href="https://www.unip.br/enem" title="Use a sua nota do ENEM">Use sua nota do ENEM</a> <a class="dropdown-item" href="https://www.unip.br/inscricoes/" title="Fa&ccedil;a o vestibular sem sair de casa">Vestibular <em>On-line</em></a> <a class="dropdown-item" href="https://www.unip.br/universidade/mapa.aspx" title="Acessar o mapa do site">Mapa do site</a></div>
        </li>
        <li class="nav-item pt-1 d-none d-lg-block"> <a href="https://outlook.com/docente.unip.br" title="Acesso ao Webmail" target="_blank" class="nav-link py-2 px-1" rel="noopener">
          <svg aria-labelledby="icon-envelope-square-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 448 512" class="svg-fill-quaternary svg-18">
            <path d="M400 32H48C21.49 32 0 53.49 0 80v352c0 26.51 21.49 48 48 48h352c26.51 0 48-21.49 48-48V80c0-26.51-21.49-48-48-48zM178.117 262.104C87.429 196.287 88.353 196.121 64 177.167V152c0-13.255 10.745-24 24-24h272c13.255 0 24 10.745 24 24v25.167c-24.371 18.969-23.434 19.124-114.117 84.938-10.5 7.655-31.392 26.12-45.883 25.894-14.503.218-35.367-18.227-45.883-25.895zM384 217.775V360c0 13.255-10.745 24-24 24H88c-13.255 0-24-10.745-24-24V217.775c13.958 10.794 33.329 25.236 95.303 70.214 14.162 10.341 37.975 32.145 64.694 32.01 26.887.134 51.037-22.041 64.72-32.025 61.958-44.965 81.325-59.406 95.283-70.199z"></path>
          </svg>
          </a> </li>
        <li class="nav-item pt-1 d-none d-lg-block"> <a href="https://www.facebook.com/UNIPOficial" title="Siga a UNIP no Facebook" target="_blank" class="nav-link py-2 px-1" rel="noopener">
          <svg aria-labelledby="icon-facebook-square" role="img" aria-hidden="true" focusable="false" viewBox="0 0 448 512" xmlns="http://www.w3.org/2000/svg" class="svg-fill-quaternary svg-18">
            <path d="M400 32H48A48 48 0 0 0 0 80v352a48 48 0 0 0 48 48h137.25V327.69h-63V256h63v-54.64c0-62.15 37-96.48 93.67-96.48 27.14 0 55.52 4.84 55.52 4.84v61h-31.27c-30.81 0-40.42 19.12-40.42 38.73V256h68.78l-11 71.69h-57.78V480H400a48 48 0 0 0 48-48V80a48 48 0 0 0-48-48z"></path>
          </svg>
          </a> </li>
        <li class="nav-item pt-1 d-none d-lg-block"> <a href="https://www.linkedin.com/school/unip/" title="Siga a UNIP no Linkedin" target="_blank" class="nav-link py-2 px-1" rel="noopener">
          <svg aria-labelledby="icon-linkedin" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 448 512" class="svg-fill-quaternary svg-18">
            <path d="M416 32H31.9C14.3 32 0 46.5 0 64.3v383.4C0 465.5 14.3 480 31.9 480H416c17.6 0 32-14.5 32-32.3V64.3c0-17.8-14.4-32.3-32-32.3zM135.4 416H69V202.2h66.5V416zm-33.2-243c-21.3 0-38.5-17.3-38.5-38.5S80.9 96 102.2 96c21.2 0 38.5 17.3 38.5 38.5 0 21.3-17.2 38.5-38.5 38.5zm282.1 243h-66.4V312c0-24.8-.5-56.7-34.5-56.7-34.6 0-39.9 27-39.9 54.9V416h-66.4V202.2h63.7v29.2h.9c8.9-16.8 30.6-34.5 62.9-34.5 67.2 0 79.7 44.3 79.7 101.9V416z"></path>
          </svg>
          </a> </li>
        <li class="nav-item pt-1 d-none d-lg-block"> <a href="https://www.instagram.com/_unipoficial/" title="Siga a UNIP no Instagram" target="_blank" class="nav-link py-2 px-1" rel="noopener">
          <svg aria-labelledby="icon-instagram" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 448 512" class="svg-fill-quaternary svg-18">
            <path d="M224.1 141c-63.6 0-114.9 51.3-114.9 114.9s51.3 114.9 114.9 114.9S339 319.5 339 255.9 287.7 141 224.1 141zm0 189.6c-41.1 0-74.7-33.5-74.7-74.7s33.5-74.7 74.7-74.7 74.7 33.5 74.7 74.7-33.6 74.7-74.7 74.7zm146.4-194.3c0 14.9-12 26.8-26.8 26.8-14.9 0-26.8-12-26.8-26.8s12-26.8 26.8-26.8 26.8 12 26.8 26.8zm76.1 27.2c-1.7-35.9-9.9-67.7-36.2-93.9-26.2-26.2-58-34.4-93.9-36.2-37-2.1-147.9-2.1-184.9 0-35.8 1.7-67.6 9.9-93.9 36.1s-34.4 58-36.2 93.9c-2.1 37-2.1 147.9 0 184.9 1.7 35.9 9.9 67.7 36.2 93.9s58 34.4 93.9 36.2c37 2.1 147.9 2.1 184.9 0 35.9-1.7 67.7-9.9 93.9-36.2 26.2-26.2 34.4-58 36.2-93.9 2.1-37 2.1-147.8 0-184.8zM398.8 388c-7.8 19.6-22.9 34.7-42.6 42.6-29.5 11.7-99.5 9-132.1 9s-102.7 2.6-132.1-9c-19.6-7.8-34.7-22.9-42.6-42.6-11.7-29.5-9-99.5-9-132.1s-2.6-102.7 9-132.1c7.8-19.6 22.9-34.7 42.6-42.6 29.5-11.7 99.5-9 132.1-9s102.7-2.6 132.1 9c19.6 7.8 34.7 22.9 42.6 42.6 11.7 29.5 9 99.5 9 132.1s2.7 102.7-9 132.1z"></path>
          </svg>
          </a> </li>
        <li class="nav-item pt-1 d-none d-lg-block"> <a href="https://www.tiktok.com/@_unipoficial" title="Siga a UNIP no TikTok da UNIP" target="_blank" class="nav-link py-2 px-1" rel="noopener">
          <svg aria-labelledby="icon-tiktok" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" class="svg-fill-quaternary svg-20">
            <path d="M21,2H3A1,1,0,0,0,2,3V21a1,1,0,0,0,1,1H21a1,1,0,0,0,1-1V3A1,1,0,0,0,21,2Zm-3.281,8.725h0c-.109.011-.219.016-.328.017A3.571,3.571,0,0,1,14.4,9.129v5.493a4.061,4.061,0,1,1-4.06-4.06c.085,0,.167.008.251.013v2a2.067,2.067,0,1,0-.251,4.119A2.123,2.123,0,0,0,12.5,14.649l.02-9.331h1.914A3.564,3.564,0,0,0,17.719,8.5Z"></path>
          </svg>
          </a> </li>
        <li class="nav-item pt-1 d-none d-lg-block"> <a href="https://www.youtube.com/UNIPoficial" title="Inscreva-se no canal da UNIP no YouTube" target="_blank" class="nav-link py-2 px-1" rel="noopener">
          <svg aria-labelledby="icon-youtube" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 576 512" class="svg-fill-quaternary svg-20">
            <path d="M549.655 124.083c-6.281-23.65-24.787-42.276-48.284-48.597C458.781 64 288 64 288 64S117.22 64 74.629 75.486c-23.497 6.322-42.003 24.947-48.284 48.597-11.412 42.867-11.412 132.305-11.412 132.305s0 89.438 11.412 132.305c6.281 23.65 24.787 41.5 48.284 47.821C117.22 448 288 448 288 448s170.78 0 213.371-11.486c23.497-6.321 42.003-24.171 48.284-47.821 11.412-42.867 11.412-132.305 11.412-132.305s0-89.438-11.412-132.305zm-317.51 213.508V175.185l142.739 81.205-142.739 81.201z"></path>
          </svg>
          </a> </li>
        <li class="nav-item area-whatsapp"><a href="https://api.whatsapp.com/send?1=pt_BR&amp;phone=5511943035000" title="Fale conosco no WhatsApp" class="nav-link p-1 mt-1">
          <button type="button" class="btn btn-success btn-sm text-white" aria-label="WhatsApp UNIP">
          <svg aria-labelledby="icon-whatsapp" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 448 512" class="svg-fill-white svg-18">
            <path d="M380.9 97.1C339 55.1 283.2 32 223.9 32c-122.4 0-222 99.6-222 222 0 39.1 10.2 77.3 29.6 111L0 480l117.7-30.9c32.4 17.7 68.9 27 106.1 27h.1c122.3 0 224.1-99.6 224.1-222 0-59.3-25.2-115-67.1-157zm-157 341.6c-33.2 0-65.7-8.9-94-25.7l-6.7-4-69.8 18.3L72 359.2l-4.4-7c-18.5-29.4-28.2-63.3-28.2-98.2 0-101.7 82.8-184.5 184.6-184.5 49.3 0 95.6 19.2 130.4 54.1 34.8 34.9 56.2 81.2 56.1 130.5 0 101.8-84.9 184.6-186.6 184.6zm101.2-138.2c-5.5-2.8-32.8-16.2-37.9-18-5.1-1.9-8.8-2.8-12.5 2.8-3.7 5.6-14.3 18-17.6 21.8-3.2 3.7-6.5 4.2-12 1.4-32.6-16.3-54-29.1-75.5-66-5.7-9.8 5.7-9.1 16.3-30.3 1.8-3.7.9-6.9-.5-9.7-1.4-2.8-12.5-30.1-17.1-41.2-4.5-10.8-9.1-9.3-12.5-9.5-3.2-.2-6.9-.2-10.6-.2-3.7 0-9.7 1.4-14.8 6.9-5.1 5.6-19.4 19-19.4 46.3 0 27.3 19.9 53.7 22.6 57.4 2.8 3.7 39.1 59.7 94.8 83.8 35.2 15.2 49 16.5 66.6 13.9 10.7-1.6 32.8-13.4 37.4-26.4 4.6-13 4.6-24.1 3.2-26.4-1.3-2.5-5-3.9-10.5-6.6z"></path>
          </svg>
          </button>
          </a></li>
        <li class="nav-item d-block d-sm-block d-md-none area-faleconosco"><a href="https://www.unip.br/atendimento" title="Atendimento" class="nav-link p-2">
          <button type="button" class="btn btn-success btn-sm text-white" aria-label="Atendimento da UNIP">
          <svg aria-labelledby="icon-phone-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" class="svg-fill-white svg-18">
            <path d="M497.39 361.8l-112-48a24 24 0 0 0-28 6.9l-49.6 60.6A370.66 370.66 0 0 1 130.6 204.11l60.6-49.6a23.94 23.94 0 0 0 6.9-28l-48-112A24.16 24.16 0 0 0 122.6.61l-104 24A24 24 0 0 0 0 48c0 256.5 207.9 464 464 464a24 24 0 0 0 23.4-18.6l24-104a24.29 24.29 0 0 0-14.01-27.6z"></path>
          </svg>
          </button>
          </a></li>
        <li class="nav-item area px-1"><a href="https://inscricoes.unip.br/inscricao/central-candidato" title="Fa&ccedil;a sua prova, veja o resultado ou gerencie sua inscri&ccedil;&atilde;o" class="nav-link px-0">
          <button type="button" class="btn btn-quaternary btn-sm text-white" aria-label="&Aacute;rea do Candidato"> <span class="texto-area"></span> Candidato(a)</button>
          </a></li>
        <li class="nav-item area pl-1 pr-2"><a href="https://www.unip.br/aluno" title="Tudo que o(a) aluno(a) da UNIP precisa em um s&oacute; lugar" class="nav-link px-0">
          <button type="button" class="btn btn-tertiary btn-sm text-white" aria-label="&Aacute;rea do(a) Aluno(a)"> <span class="texto-area"></span> Aluno(a)</button>
          </a></li>
      </ul>
    </nav>
  </div>
  <nav id="navbar-top" class="navbar navbar-expand-lg navbar-dark fixed-top shadow-sm" style="margin-top: 46px" role="img" aria-label="Logo da UNIP"> <a class="navbar-brand px-0 px-sm-4" href="https://www.unip.br/" title="V&aacute; para a P&aacute;gina Inicial do site da UNIP"><img src="https://www.unip.br/assets/img/logo/logo-unip.svg" alt="Logo da Universidade Paulista - UNIP" width="120" height="42"></a>
    <button class="navbar-toggler" type="button" data-toggle="collapse" data-target="#main_nav" aria-expanded="false" aria-label="Menu"><span class="navbar-toggler-icon"></span></button>
    <div class="collapse navbar-collapse" id="main_nav">
      <ul class="navbar-nav ml-auto py-2 py-sm-0 scrollable-menu">
        <li class="nav-item dropdown has-megamenu"><a class="nav-link dropdown-toggle" href="#" data-toggle="dropdown" title="Saiba mais sobre a UNIP" aria-haspopup="true" aria-expanded="true"> Universidade </a>
          <div class="dropdown-menu megamenu border-0 rounded-0 m-0" role="menu">
            <div class="row" role="menuitem">
              <div class="col-md-4">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/arquivo_academico.aspx" title="Acesse a p&aacute;gina Arquivo Acad&ecirc;mico">Arquivo Acad&ecirc;mico</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/localidades/unidades-proprias" title="Acesse a p&aacute;gina dos campi da UNIP"><em>Campi</em></a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/clinicas.aspx" title="Acesse a p&aacute;gina Cl&iacute;nicas">Cl&iacute;nicas</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/cpa.aspx" title="Acesse a p&aacute;gina Comiss&atilde;o Pr&oacute;pria de Avalia&ccedil;&atilde;o - CPA">Comiss&atilde;o Pr&oacute;pria de Avalia&ccedil;&atilde;o - CPA</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      Dados Institucionais
                      <ul>
                        <li><a href="https://www.unip.br/universidade/dados_institucionais.aspx" title="Dados Institucionais - Infraestrutura">Infraestrutura</a></li>
                        <li><a href="https://www.unip.br/universidade/dados_institucionais_relatorios.aspx" title="Dados Institucionais - Relatório de Transparência e Igualdade Salarial de Mulheres e Homens">Relatório de Transparência e Igualdade Salarial de Mulheres e Homens</a></li>
                      </ul>
                    </li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/estatuto.aspx" title="Acesse a p&aacute;gina Estatuto">Estatuto</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/historico.aspx" title="Acesse a p&aacute;gina Hist&oacute;rico/Sobre a UNIP">Hist&oacute;rico/Sobre a UNIP</a></li>
                  </ul>
                </div>
              </div>
              <div class="col-md-4">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/institutos.aspx" title="Acesse a p&aacute;gina Institutos">Institutos</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/internacionalizacao_academica" title="Acesse a p&aacute;gina Internacionaliza&ccedil;&atilde;o Acad&ecirc;mica">Internacionaliza&ccedil;&atilde;o Acad&ecirc;mica</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/infraestrutura.aspx" title="Acesse a p&aacute;gina Infraestrutura">Laboratórios (Infraestrutura)</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/localidades" title="Conhe&ccedil;a nossas Localidades">Localidades</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/missao.aspx" title="Acesse a p&aacute;gina Miss&atilde;o">Miss&atilde;o</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/noticias.aspx" title="Acesse a p&aacute;gina Not&iacute;cias">Not&iacute;cias</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/objetivos.aspx" title="Acesse a p&aacute;gina Objetivos">Objetivos</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/ouvidoria.aspx" title="Acesse a p&aacute;gina Ouvidoria">Ouvidoria</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/reitoria.aspx" title="Acesse a p&aacute;gina Reitoria">Reitoria</a></li>
                  </ul>
                </div>
              </div>
              <div class="col-md-4">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/regimento.aspx" title="Acesse a p&aacute;gina Regimento Geral">Regimento Geral</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/seja_polo_parceiro.aspx" title="Acesse a p&aacute;gina Seja um Polo Parceiro">Seja um Polo Parceiro</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      Seja uma Empresa Conveniada
                      <ul>
                        <li><a href="https://www.unip.br/universidade/empresa_conveniada.aspx" title="Vantagens de ser uma empresa conveniada">Vantagens</a></li>
                        <li><a href="https://www.unip.br/universidade/empresa_conveniada_cadastro.aspx" title="Solicite um contato e seja uma empresa conveniada">Solicite um contato</a></li>
                        <li><a href="https://www.unip.br/universidade/empresa_conveniada_relacao.aspx" title="Confira a rela&ccedil;&atilde;o de empresas conveniadas">Rela&ccedil;&atilde;o de empresas conveniadas</a></li>
                      </ul>
                    </li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/sobre_ead.aspx" title="Saiba mais sobre o EaD">Sobre o EaD</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/universidade/trabalhe_conosco.aspx" title="Acesse a p&aacute;gina Trabalhe Conosco">Trabalhe Conosco</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/umdianocampus" title="Saiba mais sobre o projeto Um Dia no Campus">Um Dia no <em>Campus</em></a></li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </li>
        <li class="nav-item dropdown has-megamenu"><a class="nav-link" href="https://medicina.unip.br/" title="Inscreva-se para o vestibular de Medicina da UNIP"> <span class="text-warning"> <strong>Medicina</strong></span></a></li>
        <li class="nav-item dropdown has-megamenu"> <a class="nav-link dropdown-toggle" href="#" data-toggle="dropdown" aria-haspopup="true" aria-expanded="true" title="Fa&ccedil;a sua inscri&ccedil;&atilde;o"> <strong>Vestibular</strong> </a>
          <div class="dropdown-menu megamenu border-0 rounded-0 m-0" role="menu">
            <div class="row" role="menuitem">
              <div class="d-none d-sm-none d-md-none d-lg-block col-md-3 order-1">
                <div class="col-megamenu">
                  <svg aria-labelledby="icon-trophy-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 576 512" class="svg-fill-white svg-36">
                    <path d="M552 64H448V24c0-13.3-10.7-24-24-24H152c-13.3 0-24 10.7-24 24v40H24C10.7 64 0 74.7 0 88v56c0 35.7 22.5 72.4 61.9 100.7 31.5 22.7 69.8 37.1 110 41.7C203.3 338.5 240 360 240 360v72h-48c-35.3 0-64 20.7-64 56v12c0 6.6 5.4 12 12 12h296c6.6 0 12-5.4 12-12v-12c0-35.3-28.7-56-64-56h-48v-72s36.7-21.5 68.1-73.6c40.3-4.6 78.6-19 110-41.7 39.3-28.3 61.9-65 61.9-100.7V88c0-13.3-10.7-24-24-24zM99.3 192.8C74.9 175.2 64 155.6 64 144v-16h64.2c1 32.6 5.8 61.2 12.8 86.2-15.1-5.2-29.2-12.4-41.7-21.4zM512 144c0 16.1-17.7 36.1-35.3 48.8-12.5 9-26.7 16.2-41.8 21.4 7-25 11.8-53.6 12.8-86.2H512v16z"></path>
                  </svg>
                  <p><small>Por 10 anos consecutivos, &eacute; <strong>TOP no mercado de trabalho</strong><br>
                    <em>Ranking Universit&aacute;rio Folha &ndash; RUF</em></small></p>
                  <p class="h4">Vestibular</p>
                  <p><a href="https://www.unip.br/inscricoes" title="Inscreva-se" class="btn btn-lg btn-success px-4 font-weight-bold" role="button">INSCREVA-SE</a></p>
                </div>
              </div>
              <div class="col-md-3 order-sm-2 order-md-3">
                <div class="col-megamenu">
                  <p class="d-block d-sm-none"><a href="https://www.unip.br/inscricoes" title="Inscreva-se" class="btn btn-lg btn-success px-4 font-weight-bold" role="button">INSCREVA-SE</a></p>
                  <p class="h5">Formas de Ingresso</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://inscricoes.unip.br/inscricao" title="Inscreva-se no Vestibular On-line"><strong>Vestibular <em>On-line</em></strong></a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/enem" title="Use sua nota do ENEM"><strong>Use sua nota do ENEM</strong></a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://sec7.unip.br/segunda-graduacao-inicio" title="Fa&ccedil;a sua Segunda Gradua&ccedil;&atilde;o">Segunda Gradua&ccedil;&atilde;o</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/transferenciaimediata" title="Venha para a UNIP"> Transfer&ecirc;ncia</a></li>
                  </ul>
                  <p class="h5 mt-2 text-warning">Matr&iacute;culas</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://inscricoes.unip.br/inscricao/central-candidato" title="Fa&ccedil;a sua matr&iacute;cula" class="text-warning">Matr&iacute;cula <em>On-line</em></a></li>
                  </ul>
                </div>
              </div>
              <div class="col-md-6 order-sm-3 order-md-2">
                <div class="col-megamenu">
                  <p class="h5">Bolsas e Descontos</p>
                  <div class="row">
                    <div class="col-12 col-sm-6 ">
                      <ul class="list-unstyled">
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aunipinvesteemvoce/#concurso-bolsas" title="Saiba mais sobre Concurso de Bolsas">Concurso de Bolsas</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/prouni" title="Saiba mais sobre Prouni">Prouni</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/fies" title="Saiba mais sobre FIES">FIES</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aunipinvesteemvoce/#pravaler" title="Saiba mais sobre Cr&eacute;dito Universit&aacute;rio PRAVALER">Cr&eacute;dito Universit&aacute;rio PRAVALER</a></li>
                      </ul>
                    </div>
                    <div class="col-12 col-sm-6">
                      <ul class="list-unstyled">
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aunipinvesteemvoce/#atletica" title="Saiba mais sobre a Atl&eacute;tica">Atl&eacute;tica</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aunipinvesteemvoce/#convenio-empresa" title="Saiba mais sobre Conv&ecirc;nio-Empresa">Conv&ecirc;nio-Empresa</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aunipinvesteemvoce/#ovg" title="Saiba mais sobre OVG">OVG</a></li>
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </li>
        <li class="nav-item dropdown has-megamenu"> <a class="nav-link dropdown-toggle" href="#" data-toggle="dropdown" title="Conhe&ccedil;a nossos cursos" aria-haspopup="true" aria-expanded="true"> Cursos </a>
          <div class="dropdown-menu megamenu border-0 rounded-0 m-0" role="menu">
            <div class="row" role="menuitem">
              <div class="d-none d-sm-none d-md-none d-lg-block col-lg-7"> 
                <!-- <div class="col-megamenu"> <a href="/cursos" title="Conhe&ccedil;a nossos cursos">!<img src="" class="card-img-top" alt="Conhe&ccedil;a nossos cursos" aria-hidden="true"></a> </div> --> 
              </div>
              <div class="col-md-6 col-lg-5">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/cursos/graduacao/index.aspx" title="Confira nossos cursos de Gradua&ccedil;&atilde;o"> Gradua&ccedil;&atilde;o</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://posunip.com.br/" target="_blank" title="Confira nossos cursos de Especializa&ccedil;&atilde;o e MBA" rel="noopener"> Cursos de Especializa&ccedil;&atilde;o e MBA</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/cursos/pos_graduacao/strictosensu/index.aspx" title="Confira nossos Programas de Mestrado e Doutorado acad&ecirc;micos e profissionais"> Programas de Mestrado e Doutorado acad&ecirc;micos e profissionais</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/cursos/extensao_comunitaria.aspx" title="Saiba mais sobre Extens&atilde;o"> Extens&atilde;o</a></li>
                    <!--li class="border-bottom border-primary py-1"> <svg class="svg-fill-white svg-16 opacity-50">
                    <use xlink:href="/assets/img/icones.svg#icon-angle-right-solid"></use>
                  </svg> <a href="/cursos/index.aspx" title="Todos os Cursos"> Todos os Cursos</a></li-->
                  </ul>
                </div>
              </div>
              <div class="col-md-3">
                <div class="col-megamenu"> </div>
              </div>
            </div>
          </div>
        </li>
        <li class="nav-item dropdown has-megamenu"> <a class="nav-link dropdown-toggle" href="#" data-toggle="dropdown" title="Confira os programas de pesquisa da UNIP" aria-haspopup="true" aria-expanded="true"> Pesquisas </a>
          <div class="dropdown-menu megamenu border-0 rounded-0 m-0" role="menu">
            <div class="row" role="menuitem">
              <div class="d-none d-sm-none d-md-none d-lg-block col-md-3">
                <div class="col-megamenu">
                  <svg aria-labelledby="icon-university-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" class="svg-fill-white svg-32 m-2">
                    <path d="M496 128v16a8 8 0 0 1-8 8h-24v12c0 6.627-5.373 12-12 12H60c-6.627 0-12-5.373-12-12v-12H24a8 8 0 0 1-8-8v-16a8 8 0 0 1 4.941-7.392l232-88a7.996 7.996 0 0 1 6.118 0l232 88A8 8 0 0 1 496 128zm-24 304H40c-13.255 0-24 10.745-24 24v16a8 8 0 0 0 8 8h464a8 8 0 0 0 8-8v-16c0-13.255-10.745-24-24-24zM96 192v192H60c-6.627 0-12 5.373-12 12v20h416v-20c0-6.627-5.373-12-12-12h-36V192h-64v192h-64V192h-64v192h-64V192H96z"></path>
                  </svg>
                  <p><small>A Vice-Reitoria de P&oacute;s-Gradua&ccedil;&atilde;o e Pesquisa da UNIP apoia a pesquisa docente e discente com programas de <strong>Inicia&ccedil;&atilde;o Cient&iacute;fica, Grupos de Pesquisa, Mestrado e Doutorado</strong> em diferentes &aacute;reas, recomendados pela CAPES, com o objetivo de qualificar professores e formar pesquisadores de alto n&iacute;vel.</small></p>
                </div>
              </div>
              <div class="col-md-4 col-lg-3">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/codigo.aspx" title="Acesse o C&oacute;digo de Boas Pr&aacute;ticas Cient&iacute;ficas da FAPESP">C&oacute;digo de Boas Pr&aacute;ticas Cient&iacute;ficas da FAPESP</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/comite_etica_pesquisa_animais.aspx" title="Acesse a p&aacute;gina Comiss&atilde;o de &Eacute;tica no Uso de Animais">Comiss&atilde;o de &Eacute;tica no Uso de Animais</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/comissao_interna_biosseguranca.aspx" title="Acesse a p&aacute;gina Comiss&atilde;o Interna de Biosseguran&ccedil;a - CIBio">Comiss&atilde;o Interna de Biosseguran&ccedil;a - CIBio</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/comite_etica_pesquisa.aspx" title="Acesse a p&aacute;gina Comit&ecirc; de &eacute;tica em Pesquisa">Comit&ecirc; de &Eacute;tica em Pesquisa</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/encontros-cientificos" title="Acesse a p&aacute;gina Encontros Cient&iacute;ficos">Encontros Cient&iacute;ficos</a></li>
                  </ul>
                </div>
              </div>
              <div class="col-md-4 col-lg-3">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/eaip_escritorio_apoio_institucional_pesquisador.aspx" title="Acesse a p&aacute;gina Escrit&oacute;rio de Apoio Institucional ao Pesquisador (EAIP)">Escrit&oacute;rio de Apoio Institucional ao Pesquisador (EAIP)</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/grupos_pesquisa.aspx" title="Acesse a p&aacute;gina Grupos de Pesquisa">Grupos de Pesquisa</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/laboratorios.aspx" title="Acesse a p&aacute;gina Laborat&oacute;rios de Pesquisa">Laborat&oacute;rios de Pesquisa</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/nucleo_inovacao_tecnologica.aspx" title="Acesse a p&aacute;gina N&uacute;cleo de Inova&ccedil;&atilde;o Tecnol&oacute;gica da UNIP - NIT">N&uacute;cleo de Inova&ccedil;&atilde;o Tecnol&oacute;gica da UNIP - NIT</a></li>
                  </ul>
                </div>
              </div>
              <div class="col-md-3">
                <div class="col-megamenu">
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/pesquisas_financiadas.aspx" title="Acesse a p&aacute;gina Pesquisas Financiadas">Pesquisas Financiadas</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/prod_intelectual_corpo_docente.aspx" title="Acesse a p&aacute;gina Produ&ccedil;&atilde;o Intelectual do Corpo Docente">Produ&ccedil;&atilde;o Intelectual do Corpo Docente</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/programas.aspx" title="Acesse a p&aacute;gina Programas de Apoio &agrave; Pesquisa">Programas de Apoio &agrave; Pesquisa </a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/pesquisa/solicitacao_eventos.aspx" title="Acesse a p&aacute;gina Solicita&ccedil;&atilde;o de Eventos">Solicita&ccedil;&atilde;o de Eventos</a></li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </li>
        <li class="nav-item dropdown has-megamenu"> <a class="nav-link dropdown-toggle" href="#" data-toggle="dropdown" title="Confira os servi&ccedil;os dispon&iacute;veis" aria-haspopup="true" aria-expanded="true"> Servi&ccedil;os </a>
          <div class="dropdown-menu megamenu border-0 rounded-0 m-0" role="menu">
            <div class="row" role="menuitem">
              <div class="col-md-6 col-lg-6">
                <div class="col-megamenu">
                  <p class="h5">Alunos</p>
                  <div class="row">
                    <div class="col-12 col-sm-6">
                      <ul class="list-unstyled">
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aluno" title="Acesse a &Aacute;rea do(a) Aluno(a)"> &Aacute;rea do(a) Aluno(a)</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="atletica.html" title="Acesse a Atl&eacute;tica UNIP"> Atl&eacute;tica UNIP</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="colacao.html" title="Confira as datas de Cola&ccedil;&atilde;o de Grau"> Cola&ccedil;&atilde;o de Grau</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          Diploma
                          <ul>
                            <li><a href="https://www.unip.br/aluno/diploma-digital/" title="Acesse a p&aacute;gina do Diploma Digital" target="_blank">Diploma Digital</a></li>
                            <li><a href="../index.html" title="Acesse a página do Registro de Diplomas">Registro de Diplomas</a></li>
                          </ul>
                        </li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://online.unip.br/" title="Disciplina On-line"> Disciplina <em>On-line</em></a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="enade/index.html" title="Acesse a p&aacute;gina Enade"> Enade</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/estagiosecarreiras/" title="Acesse Est&aacute;gios e Carreiras"> Est&aacute;gios e Carreiras</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="manual_informacoes_academicas_calendario_escolar.html" title="Confira o Manual de Informa&ccedil;&otilde;es Acad&ecirc;micas e Calend&aacute;rio Escolar"> Manual de Informa&ccedil;&otilde;es Acad&ecirc;micas</a></li>
                      </ul>
                    </div>
                    <div class="col-12 col-sm-6">
                      <ul class="list-unstyled">
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/monitoria/" title="Saiba mais sobre o Programa de Monitoria da UNIP"> Monitoria</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="programas/pe-de-meia/index.html" title="Saiba mais sobre Programa P&eacute;-de-Meia Licenciaturas">P&eacute;-de-Meia Licenciaturas</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="programas/pibid/index.html" title="Saiba mais sobre Programa Institucional de Bolsa de Inicia&ccedil;&atilde;o &agrave; Doc&ecirc;ncia - PIBID">Programa Institucional de Bolsa de Inicia&ccedil;&atilde;o &agrave; Doc&ecirc;ncia - PIBID</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="nivelamento.html" title="Confira o Nivelamento"> Nivelamento</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/prouni" title="Saiba mais sobre o Prouni"> ProUni</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="http://repositorio.unip.br/" title="Confira as Publica&ccedil;&otilde;es da UNIP no Reposit&oacute;rio UNIP"> Publica&ccedil;&otilde;es</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/reaberturadematricula" title="Reabra sua Matr&iacute;cula"> Reabertura de Matr&iacute;cula</a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/aluno" rel="nofollow" title="Acesse a Secretaria On-line"> Secretaria <em>On-line</em></a></li>
                        <li class="border-bottom border-primary py-1">
                          <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                            <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                          </svg>
                          <a href="https://www.unip.br/tvweb" title="Assista aos v&iacute;deos da TV WEB"> TV WEB</a></li>
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
              <div class="col-md-6 col-lg-3">
                <div class="col-megamenu">
                  <p class="h5">Biblioteca</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/index.aspx" title="Acesse a p&aacute;gina Acervo e Servi&ccedil;os"> Acervo e Servi&ccedil;os</a> </li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/base_dados.aspx" title="Acesse a p&aacute;gina Bases de Dados On-line"> Bases de Dados <em>On-line</em></a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/bibliografia_online.aspx" title="Acesse a Bibliografia On-line"> Bibliografia <em>On-line</em></a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/enderecos_eletronicos.aspx" title="Acesse a p&aacute;gina Endere&ccedil;os Eletr&ocirc;nicos"> Endere&ccedil;os Eletr&ocirc;nicos</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/ficha_catalografica.aspx" title="Acesse a Ficha Catalogr&aacute;fica"> Ficha Catalogr&aacute;fica</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/guia.aspx" title="Acesse Normaliza&ccedil;&atilde;o"> Normaliza&ccedil;&atilde;o</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/pesquisa_bibliografica.aspx" title="Acesse a Pesquisa Bibliogr&aacute;fica"> Pesquisa Bibliogr&aacute;fica</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/acervo.aspx" title="Pesquise no Acervo"> Pesquisar Acervo</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/servicos/biblioteca/regulamento_geral.aspx" title="Acesse o Regulamento Geral"> Regulamento Geral</a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://repositorio.unip.br/" title="Acesse o Repositório Digital" target="_blank"> Repositório Digital</a></li>
                  </ul>
                </div>
              </div>
              <div class="col-md-6 col-lg-3">
                <div class="col-megamenu">
                  <p class="h5 pt-2">A&ccedil;&atilde;o Social</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/institutomaisidentidade" title="Acesse a p&aacute;gina Instituto Mais Identidade"> Instituto Mais Identidade</a></li>
                  </ul>
                  <p class="h5 pt-2">Ex-Alunos</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.iap.edu.br/" title="Acesse o IAP"> Instituto de Acompanhamento Profissional</a></li>
                  </ul>
                  <p class="h5 pt-2">Professores</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="https://www.unip.br/em/" title="Acesse o Webmail">Webmail</a></li>
                  </ul>
                  <p class="h5 pt-2">Suporte ao Ensino</p>
                  <ul class="list-unstyled">
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="suporte/nidem/index.html" title="Acesse a p&aacute;gina do NIDEM"> NIDEM </a></li>
                    <li class="border-bottom border-primary py-1">
                      <svg aria-labelledby="icon-angle-right-solid" role="img" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 512" class="svg-fill-white svg-16 opacity-50">
                        <path d="M224.3 273l-136 136c-9.4 9.4-24.6 9.4-33.9 0l-22.6-22.6c-9.4-9.4-9.4-24.6 0-33.9l96.4-96.4-96.4-96.4c-9.4-9.4-9.4-24.6 0-33.9L54.3 103c9.4-9.4 24.6-9.4 33.9 0l136 136c9.5 9.4 9.5 24.6.1 34z"></path>
                      </svg>
                      <a href="praxis.html" title="Conhe&ccedil;a a Praxis"> Praxis </a></li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </li>
      </ul>
    </div>
  </nav>
</header>

<?php if ($certificado):
    $ehTecnico = $certificado['tipo'] === 'tecnico';
    $rotuloSituacao = [
        'valido' => 'Válido',
        'vencido' => 'Vencido',
        'cancelado' => 'Cancelado',
    ][$certificado['situacao']] ?? $certificado['status_diploma'];
    $classeSituacao = $certificado['situacao'] === 'valido' ? 'ativo' : 'inativo';
    $linkDownload = function (string $campo) use ($certificado) {
        return 'download.php?codigo=' . urlencode($certificado['codigo_consulta']) . '&campo=' . urlencode($campo);
    };
?>
    <div class="result-container">
        <div class="student-info">
            <div class="student-details">
                <h2><?php echo htmlspecialchars($certificado['titular']['nome_completo']); ?></h2>
                <p><strong>CPF:</strong> <?php echo htmlspecialchars($certificado['titular']['documento_valor']); ?></p>
                <p><strong>Data de Nascimento:</strong> <?php echo htmlspecialchars($certificado['titular']['data_nascimento']); ?></p>
                <p><strong>Naturalidade:</strong> <?php echo htmlspecialchars($certificado['titular']['cidade_nascimento']); ?></p>
                <p><strong>RG:</strong> <?php echo htmlspecialchars($certificado['titular']['rg'] ?? '—'); ?></p>
                <p><strong>Sexo:</strong> <?php echo htmlspecialchars($certificado['titular']['sexo']); ?></p>
            </div>
            <div class="status-diploma <?php echo $classeSituacao; ?>">
                Situação: <strong><?php echo htmlspecialchars($rotuloSituacao); ?></strong>
                <?php if ($certificado['situacao'] === 'cancelado' && !empty($certificado['motivo'])): ?>
                    <p><small>Motivo: <?php echo htmlspecialchars($certificado['motivo']); ?></small></p>
                <?php endif; ?>
            </div>
        </div>

        <!-- 🔹 Botões -->
        <div class="buttons-section">
            <!-- 🔹 Download do Diploma/Certificado -->
            <?php if (!empty($certificado['documentos']['arquivo_diploma'])): ?>
                <a href="<?php echo $linkDownload('arquivo_diploma'); ?>" download class="rvdd-button">Baixar <?php echo $ehTecnico ? 'Certificado' : 'Diploma'; ?></a>
            <?php else: ?>
                <button class="rvdd-button" onclick="mostrarAlerta('O documento ainda não está disponível.')">Baixar <?php echo $ehTecnico ? 'Certificado' : 'Diploma'; ?></button>
            <?php endif; ?>

            <?php if (!$ehTecnico): ?>
                <!-- 🔹 Download do XML -->
                <?php if (!empty($certificado['documentos']['arquivo_xml'])): ?>
                    <a href="<?php echo $linkDownload('arquivo_xml'); ?>" download class="xml-button">Baixar XML</a>
                <?php else: ?>
                    <button class="xml-button" onclick="mostrarAlerta('O XML ainda não está disponível.')">Baixar XML</button>
                <?php endif; ?>

                <!-- 🔹 Download do Histórico -->
                <?php if (!empty($certificado['documentos']['arquivo_historico'])): ?>
                    <a href="<?php echo $linkDownload('arquivo_historico'); ?>" download class="rvdd-button">Baixar Histórico</a>
                <?php else: ?>
                    <button class="rvdd-button" onclick="mostrarAlerta('O Histórico ainda não está disponível.')">Baixar Histórico</button>
                <?php endif; ?>

                <!-- 🔹 Download da Declaração -->
                <?php if (!empty($certificado['documentos']['arquivo_declaracao'])): ?>
                    <a href="<?php echo $linkDownload('arquivo_declaracao'); ?>" download class="rvdd-button">Baixar Declaração</a>
                <?php else: ?>
                    <button class="rvdd-button" onclick="mostrarAlerta('A Declaração ainda não está disponível.')">Baixar Declaração</button>
                <?php endif; ?>
            <?php endif; ?>

            <!-- 🔹 Validação do Diploma -->
            <a href="https://verificadordiplomadigital.mec.gov.br/diploma" class="validate-button" target="_blank">Valide seu Diploma</a>

            <!-- 🔹 Dados da Instituição -->
            <button class="details-button toggle-button" data-target="dados-ies">Dados da IES Emissora</button>
            <div id="dados-ies" class="details-content">
                <h3>Dados da Instituição Emissora</h3>
                <p><strong>Nome:</strong> <?php echo htmlspecialchars($certificado['instituicao']['nome_instituicao']); ?></p>
                <?php if (!empty($certificado['instituicao']['reconhecimento_mec_instituicao'])): ?>
                    <p><strong>Credenciamento MEC:</strong> <?php echo htmlspecialchars($certificado['instituicao']['reconhecimento_mec_instituicao']); ?></p>
                <?php endif; ?>
                <p><strong>Endereço:</strong> <?php echo htmlspecialchars($certificado['instituicao']['endereco_instituicao']); ?></p>
            </div>

            <!-- 🔹 Dados do Curso -->
            <button class="details-button toggle-button" data-target="dados-curso">Dados do Curso</button>
            <div id="dados-curso" class="details-content">
                <h3>Dados do Curso</h3>
                <p><strong>Nome do Curso:</strong> <?php echo htmlspecialchars($certificado['curso']['nome_curso']); ?></p>
                <p><strong>Data de Início:</strong> <?php echo htmlspecialchars($certificado['curso']['data_inicio']); ?></p>
                <p><strong>Data de Conclusão:</strong> <?php echo htmlspecialchars($certificado['curso']['data_fim']); ?></p>
                <?php if (!empty($certificado['curso']['data_colecao_grau'])): ?>
                    <p><strong>Data da Colação de Grau:</strong> <?php echo htmlspecialchars($certificado['curso']['data_colecao_grau']); ?></p>
                <?php endif; ?>
                <p><strong>Data de Expedição:</strong> <?php echo htmlspecialchars($certificado['curso']['data_expedicao']); ?></p>
                <?php if (!empty($certificado['curso']['data_validade'])): ?>
                    <p><strong>Válido até:</strong> <?php echo htmlspecialchars($certificado['curso']['data_validade']); ?></p>
                <?php endif; ?>
                <?php if (!empty($certificado['curso']['reconhecimento_mec_curso'])): ?>
                    <h3>Reconhecimento do Curso</h3>
                    <p><strong>Reconhecimento MEC:</strong> <?php echo htmlspecialchars($certificado['curso']['reconhecimento_mec_curso']); ?></p>
                <?php endif; ?>
            </div>
        </div>
    </div>
<?php else: ?>
    <h2 class="error-message">Código de consulta não encontrado.</h2>
<?php endif; ?>

<script src="../assets/js/scripts_resultado.js"></script>

<script src="../../../assets/js/jquery.min.js" type="text/javascript"></script> 
<script src="../../../assets/js/bootstrap.bundle.min.js" type="text/javascript"></script> 
<!--<script src="../../assets/js/jquery.cookie.js" type="text/javascript"></script> -->
<script src="../../../assets/js/scripts.min.js" type="text/javascript"></script> 

</body>
</html>
