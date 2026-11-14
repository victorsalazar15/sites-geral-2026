<?php
include 'config/db.php';

// Verifica se o código foi passado
if (!isset($_GET['codigo_consulta']) || empty($_GET['codigo_consulta'])) {
    echo "<div id='popup' style='display: none;'>
            <div style='position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); 
                        width: 300px; background: white; border: 1px solid #ccc; box-shadow: 0 0 10px rgba(0, 0, 0, 0.2); 
                        text-align: center; padding: 20px; z-index: 1000;'>
                <h4 style='color: red;'>Erro: Nenhum código de consulta foi informado!</h4>
                <div style='width: 100%; height: 20px; background: #f3f3f3; border-radius: 10px; margin: 10px 0; position: relative;'>
                    <div id='progress' style='width: 100%; height: 100%; background: #ff0000; border-radius: 10px;'></div>
                </div>
                <p>Voltando à página anterior em <span id='countdown'>5</span> segundos...</p>
            </div>
          </div>
          <script>
            document.getElementById('popup').style.display = 'block';
            let countdown = 5;
            const progress = document.getElementById('progress');
            const countdownText = document.getElementById('countdown');
            
            const interval = setInterval(() => {
                countdown--;
                progress.style.width = (countdown * 20) + '%';
                countdownText.textContent = countdown;
                if (countdown <= 0) {
                    clearInterval(interval);
                    history.back();
                }
            }, 1000);
          </script>";
    exit;
}

// Busca os dados no banco de dados
$codigo_consulta = $_GET['codigo_consulta'];
$stmt = $conn->prepare("SELECT * FROM senai_alunos WHERE codigo_consulta = ?");
$stmt->bind_param("s", $codigo_consulta);
$stmt->execute();
$result = $stmt->get_result();

if ($result->num_rows === 0) {
    echo "<div id='popup' style='display: none;'>
            <div style='position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); 
                        width: 300px; background: white; border: 1px solid #ccc; box-shadow: 0 0 10px rgba(0, 0, 0, 0.2); 
                        text-align: center; padding: 20px; z-index: 1000;'>
                <h4 style='color: red;'>Certificado não encontrado!</h4>
                <div style='width: 100%; height: 20px; background: #f3f3f3; border-radius: 10px; margin: 10px 0; position: relative;'>
                    <div id='progress' style='width: 100%; height: 100%; background: #ff0000; border-radius: 10px;'></div>
                </div>
                <p>Voltando à página anterior em <span id='countdown'>5</span> segundos...</p>
            </div>
          </div>
          <script>
            document.getElementById('popup').style.display = 'block';
            let countdown = 5;
            const progress = document.getElementById('progress');
            const countdownText = document.getElementById('countdown');
            
            const interval = setInterval(() => {
                countdown--;
                progress.style.width = (countdown * 20) + '%';
                countdownText.textContent = countdown;
                if (countdown <= 0) {
                    clearInterval(interval);
                    history.back();
                }
            }, 1000);
          </script>";
    exit;
}

$dados = $result->fetch_assoc();
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Certificado Autêntico</title>
    <link rel="icon" type="image/png" href="img/favicon.png">
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/5.15.4/css/all.min.css">
    <link rel="stylesheet" href="styles.css">
</head>
<body>
<!-- Faixa Vermelha Superior com Ícones e Nomes -->
<div class="top-bar" style="background-color: #ff0000; color: white; font-size: 0.9em;">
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

    <!-- Cabeçalho com Menu Hamburguer -->
    <nav class="navbar navbar-expand-lg navbar-light navbar-custom">
        <a class="navbar-brand" href="https://www.sp.senai.br">
        <img src="img/senai.svg" alt="SENAI" height="40">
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

    <!-- Conteúdo -->
    <div class="container content">
        <div class="title">Certificado</div>
        <div class="certificado">Certificado Autêntico</div>

        <!-- Dados do Certificado -->
        <div class="section-box">
            <p><strong>Nome:</strong> <?php echo htmlspecialchars($dados['nome_completo']); ?></p>
        </div>
        <div class="section-box">
            <p><strong>Nome da Unidade:</strong> <?php echo htmlspecialchars($dados['nome_unidade']); ?></p>
        </div>
        <div class="section-box">
            <p><strong>Tipo de Curso:</strong> <?php echo htmlspecialchars($dados['tipo_curso']); ?></p>
        </div>
        <div class="section-box">
            <p><strong>Curso:</strong> <?php echo htmlspecialchars($dados['nome_curso']); ?></p>
        </div>
        <div class="section-box">
            <p><strong>Carga Horária:</strong> <?php echo htmlspecialchars($dados['carga_horaria']); ?> horas</p>
        </div>
        <div class="section-box">
            <p><strong>Data de Conclusão:</strong> <?php echo date('d/m/Y', strtotime($dados['data_conclusao'])); ?></p>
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

<?php
$stmt->close();
$conn->close();
?>
