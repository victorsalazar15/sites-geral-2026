<?php
include 'config/db.php';
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Painel de Consulta</title>
    <link rel="icon" type="image/png" href="img/favicon.png">
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/5.15.4/css/all.min.css">
    <style>
        /* Estilos Gerais */
        body {
            background-color: #f9f9f9;
            font-family: Arial, sans-serif;
            display: flex;
            flex-direction: column;
            min-height: 100vh;
            margin: 0;
        }

        .content {
            flex: 1;
        }

        /* Faixa Superior */
        .top-bar {
            background-color: #ff0000;
            color: white;
            padding: 5px 0;
            font-size: 0.9em;
        }

        .top-bar a {
            color: white;
            text-decoration: none;
        }

        /* Navbar */
        .navbar-custom {
            background-color: #fff;
            border-bottom: 1px solid #ddd;
        }

        .navbar-brand img {
            height: 40px;
        }

        .navbar-nav .nav-link {
            color: #000;
            font-weight: bold;
        }

        .navbar-nav .nav-link:hover {
            color: #ff0000;
        }

        /* Breadcrumb */
        .breadcrumb {
            background-color: #eaeaea;
            padding: 10px 20px;
            font-size: 0.9em;
            font-weight: bold;
        }

        /* Formulário de Consulta */
        .form-container {
            background-color: #fff;
            border-radius: 8px;
            padding: 30px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            margin-top: 20px;
        }

        /* Botão */
        .btn-consultar {
            background-color: #ff0000;
            color: #fff;
            font-weight: bold;
            border: none;
        }

        .btn-consultar:hover {
            background-color: #c50000;
        }

        /* Rodapé */
/* Footer */
.footer-main {
    background-color: #c50000;
    color: white;
    padding: 20px 10px;
    text-align: center;
    font-size: 0.9em;
}

.footer-main a {
    color: white;
    text-decoration: none;
    transition: color 0.3s ease;
}

.footer-main a:hover {
    color: #ffddcc;
}

.footer-main .social-icons a {
    color: white;
    margin: 0 10px;
    font-size: 1.4em;
    transition: color 0.3s ease;
}

.footer-main .social-icons a:hover {
    color: #ffddcc;
}

.footer-bottom {
    background-color: #a00000;
    color: white;
    text-align: center;
    padding: 10px 0;
    font-size: 0.8em;
    font-weight: bold;
}
    </style>
</head>
<body>
    <!-- Faixa Superior -->
    <div class="top-bar">
        <div class="container">
            <div class="row justify-content-between align-items-center">
            <div class="col-md-auto col-sm-12 text-center text-md-left">
    <a href="https://www.fiesp.com.br" class="mr-2" target="_blank" style="text-decoration: none; color: inherit;">FIESP</a> |
    <a href="https://www.ciesp.com.br" class="mr-2" target="_blank" style="text-decoration: none; color: inherit;">CIESP</a> |
    <a href="https://www.sesisp.org.br" class="mr-2" target="_blank" style="text-decoration: none; color: inherit;">SESI</a> |
    <a href="https://www.sp.senai.br" class="mr-2" target="_blank" style="text-decoration: none; color: inherit;">SENAI</a> |
    <a href="https://www.fiesp.com.br/instituto-roberto-simonsen-irs/" class="mr-2" style="text-decoration: none; color: inherit;">IRS</a>
    </div>
                <div class="col-md-auto">
                    <a href="https://www.facebook.com/senaisaopaulo" class="mr-2"><i class="fab fa-facebook-f"></i></a>
                    <a href="https://twitter.com/senaisaopaulo" class="mr-2"><i class="fab fa-twitter"></i></a>
                    <a href="https://www.youtube.com/channel/UCaz1BMUVug86pd_uS598X1A" class="mr-2"><i class="fab fa-youtube"></i></a>
                    <a href="https://www.linkedin.com/school/senai-sp/" class="mr-2"><i class="fab fa-linkedin-in"></i></a>
                    <a href="https://www.instagram.com/senai.sp" class="mr-2"><i class="fab fa-instagram"></i></a>
                    <a href="https://api.whatsapp.com/send?phone=551133220050"><i class="fab fa-whatsapp"></i></a>
                </div>
            </div>
        </div>
    </div>

    <!-- Navbar -->
    <nav class="navbar navbar-expand-lg navbar-light navbar-custom">
        <a class="navbar-brand" href="https://www.sp.senai.br">
            <img src="img/senai.svg" alt="SENAI">
        </a>
        <button class="navbar-toggler" type="button" data-toggle="collapse" data-target="#navbarNav" aria-controls="navbarNav" aria-expanded="false" aria-label="Toggle navigation">
            <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="navbarNav">
            <ul class="navbar-nav ml-auto">
                <li class="nav-item"><a class="nav-link" href="https://www.sp.senai.br/cursos/">Cursos</a></li>
                <li class="nav-item"><a class="nav-link" href="https://www.sp.senai.br/processo-seletivo/superiores-de-tecnologia">Processo Seletivo</a></li>
                <li class="nav-item"><a class="nav-link" href="https://www.sp.senai.br/o-senai/o-sistema-senai">O SENAI</a></li>
                <li class="nav-item"><a class="nav-link" href="https://jornadadigital.sp.senai.br">Para a sua empresa</a></li>
                <li class="nav-item"><a class="nav-link" href="https://www.sp.senai.br/unidades">Unidades</a></li>
                <li class="nav-item"><a class="nav-link" href="https://transparencia.sp.senai.br">Transparência</a></li>
                <li class="nav-item"><a class="nav-link" href="https://transparencia.sp.senai.br/sac">Fale Conosco</a></li>
            </ul>
        </div>
    </nav>

    <!-- Breadcrumb -->
    <div class="breadcrumb">
        <span>🏠 > CONSULTA CERTIFICADO</span>
    </div>

    <!-- Painel de Consulta -->
    <div class="container content">
        <div class="form-container">
            <h2 class="text-center font-weight-bold text-uppercase">Consulta de Certificado</h2>
            <form method="GET" action="resultado_consulta.php" class="mt-4">
                <div class="form-group">
                    <label for="codigo_consulta">Informe o Código de Consulta:</label>
                    <input type="text" name="codigo_consulta" id="codigo_consulta" class="form-control" maxlength="11" required>
                </div>
                <button type="submit" class="btn btn-consultar btn-block">Consultar</button>
            </form>
        </div>
    </div>

    <!-- Rodapé -->
    <footer class="footer-main">
        <div class="container">
            <div class="row text-white">
                <div class="col-md-6">
                    <h5>EDIFÍCIO SEDE FIESP</h5>
                    <p>Av. Paulista, 1313, São Paulo/SP<br>CEP 01311-923</p>
                </div>
                <div class="col-md-6">
                    <h5>CENTRAL DE RELACIONAMENTO</h5>
                    <p>(11) 3322-0050 (Telefone/WhatsApp)<br>0800-055-1000 (Interior de SP, somente telefone fixo)</p>
                </div>
            </div>
            <div class="text-center mt-3">
                <a href="https://www.sp.senai.br/unidades" class="text-white mx-2">Unidades</a> |
                <a href="https://www.sp.senai.br/o-senai" class="text-white mx-2">O SENAI</a> |
                <a href="https://www.sp.senai.br/perguntas-frequentes" class="text-white mx-2">Perguntas Frequentes</a> |
                <a href="https://transparencia.sp.senai.br/sac" class="text-white mx-2">Fale Conosco</a> |
                <a href="https://transparencia.sp.senai.br/" class="text-white mx-2">Transparência</a> |
                <a href="https://www.sp.senai.br/para-empresa" class="text-white mx-2">Para a sua empresa</a>
            </div>
            <div class="text-center social-icons mt-3">
                <a href="https://www.facebook.com/senaisaopaulo"><i class="fab fa-facebook"></i></a>
                <a href="https://twitter.com/senaisaopaulo"><i class="fab fa-twitter"></i></a>
                <a href="https://www.youtube.com/channel/UCaz1BMUVug86pd_uS598X1A"><i class="fab fa-youtube"></i></a>
                <a href="https://www.instagram.com/senai.sp"><i class="fab fa-instagram"></i></a>
                <a href="https://www.linkedin.com/school/senai-sp/"><i class="fab fa-linkedin"></i></a>
            </div>
        </div>
    </footer>

    <div class="footer-bottom">
        Copyright 2024 © Todos os direitos reservados.
    </div>

    <!-- Scripts -->
    <script src="https://code.jquery.com/jquery-3.5.1.slim.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@4.5.2/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>