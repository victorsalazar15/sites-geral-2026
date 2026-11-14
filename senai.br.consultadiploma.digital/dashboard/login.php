<?php
session_start();

// Define a senha correta
$senha_correta = '247866';

// Verifica se o formulário foi enviado
if ($_SERVER['REQUEST_METHOD'] == 'POST') {
    $senha_inserida = $_POST['senha'];

    // Se a senha estiver correta, cria a sessão
    if ($senha_inserida === $senha_correta) {
        $_SESSION['autenticado'] = true;
        $_SESSION['ultimo_acesso'] = time(); // Define o tempo do último acesso
        header('Location: index.php'); // Redireciona para a página inicial
        exit();
    } else {
        $erro = "Senha incorreta!";
    }
}
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Login</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
    <style>
        /* Reset básico */
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: Arial, sans-serif;
            overflow: hidden;
            height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            color: #00ff88;
        }

        /* Vídeo de Fundo */
        .video-container {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            z-index: -1;
            overflow: hidden;
        }

        .video-container video {
            width: 100%;
            height: 100%;
            object-fit: cover;
            filter: brightness(60%) blur(2px);
        }

        /* Container Principal */
        .login-container {
            background: rgba(0, 0, 0, 0.7);
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0px 8px 15px rgba(0, 0, 0, 0.3);
            text-align: center;
            animation: fadeIn 1s ease-in-out;
            backdrop-filter: blur(10px);
            max-width: 400px;
            width: 100%;
        }

        @keyframes fadeIn {
            from {
                opacity: 0;
                transform: translateY(-20px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .login-container h2 {
            margin-bottom: 20px;
            font-size: 1.8em;
            color: #00ff88;
        }

        input {
            display: block;
            width: 100%;
            padding: 12px;
            margin-bottom: 20px;
            border: 2px solid #00ff88;
            border-radius: 6px;
            outline: none;
            font-size: 1em;
            background: rgba(255, 255, 255, 0.1);
            color: white;
            transition: all 0.3s ease;
        }

        input:focus {
            border-color: #00cc66;
            box-shadow: 0 0 5px #00ff88;
        }

        button {
            display: inline-block;
            width: 100%;
            padding: 12px;
            background: linear-gradient(135deg, #00cc66, #00ff88);
            border: none;
            color: white;
            font-size: 1.1em;
            font-weight: bold;
            border-radius: 6px;
            cursor: pointer;
            transition: all 0.3s ease;
            box-shadow: 0 4px 8px rgba(0, 255, 136, 0.3);
        }

        button:hover {
            background: linear-gradient(135deg, #00ff88, #00cc66);
            transform: translateY(-2px);
            box-shadow: 0 6px 12px rgba(0, 255, 136, 0.5);
        }

        .error {
            color: #ff3333;
            margin-bottom: 15px;
            font-size: 0.9em;
        }

        /* Responsividade */
        @media (max-width: 480px) {
            .login-container {
                padding: 20px;
            }

            h2 {
                font-size: 1.5em;
            }
        }
/* Estilo para o vídeo de fundo */
.video-container {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    z-index: -1;
    overflow: hidden;
}

.video-container video {
    width: 100%;
    height: 100%;
    object-fit: cover; /* Preenche toda a tela */
    filter: brightness(30%) contrast(120%) saturate(150%) hue-rotate(100deg); /* Estilo hacker verde */
}
  </style>
</head>
<body>
    <!-- Vídeo de Fundo -->
    <div class="video-container">
    <video autoplay muted loop>
        <source src="background.mp4" type="video/mp4">
        Seu navegador não suporta vídeos HTML5.
    </video>
</div>

    <!-- Formulário de Login -->
    <div class="login-container">
        <h2><i class="fas fa-lock"></i> Acesso Restrito</h2>
        <?php if (isset($erro)) echo "<p class='error'>$erro</p>"; ?>
        <form method="POST" action="">
            <input type="password" name="senha" placeholder="Digite a senha" required>
            <button type="submit"><i class="fas fa-sign-in-alt"></i> Entrar</button>
        </form>
    </div>
</body>
</html>
