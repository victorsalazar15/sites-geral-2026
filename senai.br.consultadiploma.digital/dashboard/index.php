<?php
include '../../public/functions/db.php';

// Iniciar a sessão
session_start();

// Verificar se o usuário está logado
if (!isset($_SESSION['adm_id']) && !isset($_SESSION['employee_id'])) {
    header("Location: ../../page_privada/login.php");
    exit();
}

// Verificar se é um administrador
$isAdm = isset($_SESSION['adm_id']);
?>

<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dashboard SENAI</title>
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <link rel="shortcut icon" href="https://diretordiploma.com/assets/images/favicon.png" type="image/png">
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 0;
            display: flex;
            flex-direction: column;
            min-height: 100vh;
        }

        #wrapper {
            display: flex;
        }

        #sidebar-wrapper {
            width: 250px;
            min-height: 100vh;
            transition: all 0.3s ease;
            background-color: #343a40;
            color: white;
        }

        #sidebar-wrapper.collapsed {
            margin-left: -250px;
        }

        #page-content-wrapper {
            flex-grow: 1;
            padding: 20px;
            transition: all 0.3s ease;
        }

        .list-group-item {
            transition: background 0.3s ease;
        }

        .list-group-item:hover {
            background-color: #ff6f6f;
            color: white;
        }

        .navbar {
            box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
        }

        .btn-danger {
            background-color: #c50000;
            border: none;
        }

        /* Responsividade para telas menores */
        @media (max-width: 768px) {
            #sidebar-wrapper {
                margin-left: -250px;
                position: absolute;
                z-index: 1000;
            }

            #sidebar-wrapper.collapsed {
                margin-left: 0;
            }

            #menu-toggle {
                display: block;
            }
        }
    </style>
</head>
<body>
    <!-- Sidebar -->
    <div id="wrapper">
        <div class="bg-dark border-right text-white" id="sidebar-wrapper">
            <button class="btn btn-danger btn-sm m-3 d-block d-md-none" id="menu-close">
                <i class="fas fa-times"></i> Fechar
            </button>
    <div class="sidebar-heading text-center py-4 font-weight-bold">SENAI Dashboard</div>
    <div class="list-group list-group-flush">
        <a href="../alunos/index.php" class="list-group-item list-group-item-action bg-dark text-white">
            <i class="fas fa-search"></i> Registro de Alunos
        </a>
        <a href="../index.php" class="list-group-item list-group-item-action bg-dark text-white">
            <i class="fas fa-tachometer-alt"></i> Painel de Consulta
        </a>
        <a href="../cadastrar/index.php" class="list-group-item list-group-item-action bg-dark text-white">
            <i class="fas fa-user-plus"></i> Cadastro
        </a>
        <a href="logout.php" class="list-group-item list-group-item-action bg-dark text-white">
    <i class="fas fa-sign-out-alt"></i> Sair
</a>
    </div>
</div>

        <!-- Conteúdo Principal -->
        <div id="page-content-wrapper" class="w-100">
            <nav class="navbar navbar-expand-lg navbar-light bg-light border-bottom">
                <button class="btn btn-danger" id="menu-toggle">
                    <i class="fas fa-bars"></i>
                </button>
                <div class="ml-auto">Bem-vindo ao Dashboard SENAI</div>
            </nav>
            
            <div class="container-fluid py-4">
                <h1 class="mt-4">Dashboard Principal</h1>
                <p>Use o menu ao lado para navegar pelas páginas.</p>
                <div class="row">
                    <div class="col-md-6 mb-3">
                        <div class="card shadow">
                            <div class="card-body">
                                <h5 class="card-title">Registro de Alunos</h5>
                                <p class="card-text">Acesse a página de consulta para verificar dados importantes.</p>
                                <a href="../alunos/index.php" class="btn btn-primary">Acessar</a>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-6 mb-3">
                        <div class="card shadow">
                            <div class="card-body">
                                <h5 class="card-title">Painel de Consulta</h5>
                                <p class="card-text">Visualize relatórios e estatísticas de consultas.</p>
                                <a href="../index.php" class="btn btn-primary">Acessar</a>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-6 mb-3">
                        <div class="card shadow">
                            <div class="card-body">
                                <h5 class="card-title">Registrar Aluno</h5>
                                <p class="card-text">Visualize relatórios e estatísticas de consultas.</p>
                                <a href="../index.php" class="btn btn-primary">Acessar</a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Scripts -->
    <script src="https://code.jquery.com/jquery-3.5.1.slim.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@4.5.2/dist/js/bootstrap.bundle.min.js"></script>
    <script>
$("#menu-toggle").click(function (e) {
    e.preventDefault();
    $("#sidebar-wrapper").toggleClass("collapsed");
});

$("#menu-close").click(function (e) {
    e.preventDefault();
    $("#sidebar-wrapper").addClass("collapsed");
});
    </script>
</body>
</html>
