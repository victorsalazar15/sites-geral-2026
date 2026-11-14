-- phpMyAdmin SQL Dump
-- version 5.2.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Tempo de geração: 19/03/2025 às 21:01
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
-- Banco de dados: `diploma_system`
--

-- --------------------------------------------------------

--
-- Estrutura para tabela `unip_alunos`
--

CREATE TABLE `unip_alunos` (
  `id` int(11) NOT NULL,
  `codigo_consulta` varchar(50) NOT NULL,
  `nome` varchar(255) NOT NULL,
  `cpf` varchar(20) NOT NULL,
  `data_nascimento` date NOT NULL,
  `naturalidade` varchar(100) NOT NULL,
  `rg` varchar(20) NOT NULL,
  `sexo` enum('Masculino','Feminino','Outro') NOT NULL,
  `status_registro` enum('Ativo','Inativo') NOT NULL DEFAULT 'Inativo',
  `nome_instituicao` varchar(255) NOT NULL,
  `endereco_instituicao` varchar(255) NOT NULL,
  `reconhecimento_mec_instituicao` varchar(255) NOT NULL,
  `nome_curso` varchar(255) NOT NULL,
  `data_inicio` date NOT NULL,
  `data_conclusao` date NOT NULL,
  `data_colecao_grau` date DEFAULT NULL,
  `data_expedicao` date DEFAULT NULL,
  `reconhecimento_mec` varchar(255) NOT NULL,
  `arquivo_diploma` varchar(255) DEFAULT NULL,
  `arquivo_historico` varchar(255) DEFAULT NULL,
  `arquivo_declaracao` varchar(255) DEFAULT NULL,
  `arquivo_xml` varchar(255) DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Despejando dados para a tabela `unip_alunos`
--

INSERT INTO `unip_alunos` (`id`, `codigo_consulta`, `nome`, `cpf`, `data_nascimento`, `naturalidade`, `rg`, `sexo`, `status_registro`, `nome_instituicao`, `endereco_instituicao`, `reconhecimento_mec_instituicao`, `nome_curso`, `data_inicio`, `data_conclusao`, `data_colecao_grau`, `data_expedicao`, `reconhecimento_mec`, `arquivo_diploma`, `arquivo_historico`, `arquivo_declaracao`, `arquivo_xml`, `created_at`) VALUES
(1, '1234567', 'Victor Salazar', '159.667.318-45', '1998-12-12', 'Ribeirão Preto', '2002774587', 'Masculino', 'Ativo', 'Pontifícia Universidade Católica de Campinas', 'Rua', 'Mec', 'Técnico em Química', '2021-01-12', '2025-03-14', '2025-03-15', '2025-03-27', 'Mec', NULL, NULL, NULL, NULL, '2025-03-19 05:09:15');

--
-- Índices para tabelas despejadas
--

--
-- Índices de tabela `unip_alunos`
--
ALTER TABLE `unip_alunos`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `codigo_consulta` (`codigo_consulta`),
  ADD UNIQUE KEY `cpf` (`cpf`);

--
-- AUTO_INCREMENT para tabelas despejadas
--

--
-- AUTO_INCREMENT de tabela `unip_alunos`
--
ALTER TABLE `unip_alunos`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=3;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
