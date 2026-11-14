-- phpMyAdmin SQL Dump
-- version 5.2.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Tempo de geração: 06/03/2025 às 19:25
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
-- Estrutura para tabela `senai_alunos`
--

CREATE TABLE `senai_alunos` (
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
  `tipo_curso` varchar(100) DEFAULT 'Aperfeiçoamento Profissional',
  `congelado` tinyint(1) DEFAULT 0,
  `codigo_backup` varchar(11) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Despejando dados para a tabela `senai_alunos`
--

INSERT INTO `senai_alunos` (`id`, `nome_completo`, `nascimento`, `cidade_nascimento`, `rg`, `cpf`, `orgao_expedidor`, `pai_mae`, `titulo_eleitor`, `nome_curso`, `data_conclusao`, `cidade_conclusao`, `escola_ensino_medio`, `data_conclusao_medio`, `foto_3x4`, `assinatura`, `created_at`, `codigo_consulta`, `carga_horaria`, `nome_unidade`, `tipo_curso`, `congelado`, `codigo_backup`) VALUES
(2, 'Victor Salazar Fonseca', '1997-06-04', 'Belo Horizonte', '2002774587', '053.465.407-10', 'SSP/SP', 'Chica e Chico', '8995829385938', 'Quimica', '2023-12-22', 'São Paulo', 'Colegio Gonçalo', '2009-03-12', 'uploads/31052024145428.png', 'uploads/assinatura.png', '2024-12-17 04:03:27', '09864836433', '1200', 'Escola Senai \"Italo Bologna de Tapajos\"', 'Aperfeiçoamento Profissional', 0, ''),
(3, 'Alice do Pais das Maravilhas', '0000-00-00', 'São Paulo', '200897812837', '053.465.407-09', 'SSP/SP', 'Chica e Chico', '8995829385938', 'Farmacia', '0000-00-00', 'São Paulo', 'Colegio Gonçalo', '8687-06-08', 'adm/uploads/Diretor_Diploma_Logo.png', 'adm/uploads/Foto3x4 2.png', '2024-12-17 21:22:09', '54307489451', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 0, ''),
(4, 'Alice do Pais das Maravilhas', '2020-12-22', 'São Paulo', '200897812837', '839.493.249-89', 'SSP/SP', 'Chica e Chico', '8995829385938', 'Farmacia', '2023-12-22', 'São Paulo', 'Colegio Gonçalo', '2006-03-21', '../adm/uploads/Diretor_Diploma_Logo.png', '../adm/uploads/Foto3x4 2.png', '2024-12-17 21:30:15', '39770443483', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 1, NULL),
(6, 'KALITA NOGUEIRA DE ALENCAR', '8374-07-28', 'SÃO BERNARDO DO CAMPO/SP', '6876876876876', '032.369.726-70', 'SSP/SP', 'JOAQUIM ALENCAR / MARIA DE LOURDES NOGUEIRA ', '8995829385938', 'Técnico em Química', '4233-03-24', 'SÃO BERNARDO DO CAMPO/SP', 'E.E. Herbert Baldus', '2323-04-23', '../adm/uploads/imagem_2024-12-17_201842651.png', '../adm/uploads/imagem_2024-12-17_201851640.png', '2024-12-17 23:20:06', '18535266721', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 0, NULL),
(10, 'Karla Zambele', '8374-07-28', 'SÃO BERNARDO DO CAMPO/SP', '6876876876876', '112.357.417-02', 'SSP/SP', 'JOAQUIM ALENCAR / MARIA DE LOURDES NOGUEIRA ', '8995829385938', 'Técnico em Química', '4233-03-24', 'SÃO BERNARDO DO CAMPO/SP', 'E.E. Herbert Baldus', '2323-04-23', '../adm/uploads/imagem_2024-12-17_201842651.png', '../adm/uploads/imagem_2024-12-17_201851640.png', '2024-12-17 23:23:38', '78506158195', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 0, NULL),
(12, 'Baraquiobama', '8374-07-28', 'SÃO BERNARDO DO CAMPO/SP', '6876876876876', '171.188.374-33', 'SSP/SP', 'JOAQUIM ALENCAR / MARIA DE LOURDES NOGUEIRA ', '8995829385938', 'Técnico em Química', '4233-03-24', 'SÃO BERNARDO DO CAMPO/SP', 'E.E. Herbert Baldus', '2323-04-23', '../adm/uploads/imagem_2024-12-17_201842651.png', '../adm/uploads/imagem_2024-12-17_201851640.png', '2024-12-17 23:30:03', '41854085496', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 0, NULL),
(15, 'Baraquiobama', '8374-07-28', 'SÃO BERNARDO DO CAMPO/SP', '6876876876876', '159.667.318-45', 'SSP/SP', 'JOAQUIM ALENCAR / MARIA DE LOURDES NOGUEIRA ', '8995829385938', 'Técnico em Química', '4233-03-24', 'SÃO BERNARDO DO CAMPO/SP', 'E.E. Herbert Baldus', '2323-04-23', '../adm/uploads/imagem_2024-12-17_201842651.png', '../adm/uploads/imagem_2024-12-17_201851640.png', '2024-12-17 23:30:50', '55718210950', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 0, NULL),
(19, 'Chaves', '0000-00-00', 'São Paulo', '6876876876876', '159.667.318-45', 'SSP/SP', 'JOAQUIM ALENCAR / MARIA DE LOURDES NOGUEIRA ', '3550 2121 0183', 'Técnico em Química', '8932-03-09', 'São Paulo', 'E.E. Herbert Baldus', '0000-00-00', '../adm/uploads/Foto3x4.png', '../adm/uploads/Bruna Souza - Baixar.jpg', '2024-12-17 23:37:11', '96074508329', '20', 'Escola Senai \"Italo Bologna\"', 'Aperfeiçoamento Profissional', 0, NULL);

--
-- Índices para tabelas despejadas
--

--
-- Índices de tabela `senai_alunos`
--
ALTER TABLE `senai_alunos`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `codigo_consulta` (`codigo_consulta`),
  ADD UNIQUE KEY `codigo_consulta_2` (`codigo_consulta`);

--
-- AUTO_INCREMENT para tabelas despejadas
--

--
-- AUTO_INCREMENT de tabela `senai_alunos`
--
ALTER TABLE `senai_alunos`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=20;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
