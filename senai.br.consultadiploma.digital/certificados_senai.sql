-- phpMyAdmin SQL Dump
-- version 5.2.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Tempo de geração: 17/12/2024 às 23:42
-- Versão do servidor: 10.4.32-MariaDB
-- Versão do PHP: 8.2.12

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Banco de dados: `certificados_senai`
--

-- --------------------------------------------------------

--
-- Estrutura para tabela `usuarios`
--

CREATE TABLE `usuarios` (
  `id` int(11) NOT NULL,
  `nome_completo` varchar(255) NOT NULL,
  `nascimento` date NOT NULL,
  `cidade_nascimento` varchar(100) NOT NULL,
  `rg` varchar(20) NOT NULL,
  `cpf` varchar(20) NOT NULL,
  `orgao_expedidor` varchar(50) DEFAULT NULL,
  `pai_mae` varchar(255) DEFAULT NULL,
  `titulo_eleitor` varchar(20) DEFAULT NULL,
  `nome_curso` varchar(255) NOT NULL,
  `data_conclusao` date NOT NULL,
  `cidade_conclusao` varchar(100) DEFAULT NULL,
  `escola_ensino_medio` varchar(255) DEFAULT NULL,
  `data_conclusao_medio` date DEFAULT NULL,
  `foto_3x4` varchar(255) DEFAULT NULL,
  `assinatura` varchar(255) DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `codigo_consulta` varchar(11) NOT NULL,
  `carga_horaria` varchar(10) DEFAULT '20',
  `nome_unidade` varchar(100) DEFAULT 'Escola Senai "Italo Bologna"',
  `tipo_curso` varchar(100) DEFAULT 'Aperfeiçoamento Profissional'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Despejando dados para a tabela `usuarios`
--

INSERT INTO `usuarios` (`id`, `nome_completo`, `nascimento`, `cidade_nascimento`, `rg`, `cpf`, `orgao_expedidor`, `pai_mae`, `titulo_eleitor`, `nome_curso`, `data_conclusao`, `cidade_conclusao`, `escola_ensino_medio`, `data_conclusao_medio`, `foto_3x4`, `assinatura`, `created_at`, `codigo_consulta`, `carga_horaria`, `nome_unidade`, `tipo_curso`) VALUES
(2, 'Victor Salazar Fonseca', '1997-06-04', 'Belo Horizonte', '2002774587', '053.465.407-10', 'SSP/SP', 'Chica e Chico', '8995829385938', 'Quimica', '2023-12-22', 'São Paulo', 'Colegio Gonçalo', '2009-03-12', 'uploads/31052024145428.png', 'uploads/assinatura.png', '2024-12-17 04:03:27', '09864836433', '1200', 'Escola Senai \"Italo Bologna de Tapajos\"', 'Aperfeiçoamento Profissional'),
(3, 'Alice do Pais das Maravilhas', '0000-00-00', 'São Paulo', '200897812837', '053.465.407-09', 'SSP/SP', 'Chica e Chico', '8995829385938', 'Farmacia', '0000-00-00', 'São Paulo', 'Colegio Gonçalo', '8687-06-08', 'adm/uploads/Diretor_Diploma_Logo.png', 'adm/uploads/Foto3x4 2.png', '2024-12-17 21:22:09', '54307489451', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional'),
(4, 'Alice do Pais das Maravilhas', '2020-12-22', 'São Paulo', '200897812837', '839.493.249-89', 'SSP/SP', 'Chica e Chico', '8995829385938', 'Farmacia', '2023-12-22', 'São Paulo', 'Colegio Gonçalo', '2006-03-21', '../adm/uploads/Diretor_Diploma_Logo.png', '../adm/uploads/Foto3x4 2.png', '2024-12-17 21:30:15', '39770443483', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional');

--
-- Índices para tabelas despejadas
--

--
-- Índices de tabela `usuarios`
--
ALTER TABLE `usuarios`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `cpf` (`cpf`),
  ADD UNIQUE KEY `codigo_consulta` (`codigo_consulta`);

--
-- AUTO_INCREMENT para tabelas despejadas
--

--
-- AUTO_INCREMENT de tabela `usuarios`
--
ALTER TABLE `usuarios`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=5;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
