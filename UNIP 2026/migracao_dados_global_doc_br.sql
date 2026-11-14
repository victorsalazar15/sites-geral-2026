-- Migração: normaliza `unip_alunos` em `dados_global` (dados principais)
-- e `doc_br` (dados complementares específicos do Brasil, ex.: RG).
--
-- Banco: comprardiploma_registros (ver config/db.php)
--
-- Revise e rode manualmente em produção. As instruções que removem a
-- tabela antiga ficam comentadas de propósito, para rodar só depois
-- de validar os dados migrados.

START TRANSACTION;

CREATE TABLE `dados_global` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `codigo_consulta` varchar(50) NOT NULL,
  `nome_completo` varchar(255) NOT NULL,
  `documento_valor` varchar(20) NOT NULL,
  `data_nascimento` date NOT NULL,
  `cidade_nascimento` varchar(100) NOT NULL,
  `sexo` enum('Masculino','Feminino','Outro') NOT NULL,
  `status_diploma` varchar(30) NOT NULL DEFAULT 'Inativo',
  `motivo_cancelamento` varchar(255) DEFAULT NULL,
  `nome_instituicao` varchar(255) NOT NULL,
  `endereco_instituicao` varchar(255) NOT NULL,
  `reconhecimento_mec_instituicao` varchar(255) DEFAULT NULL,
  `nome_curso` varchar(255) NOT NULL,
  `data_inicio` date NOT NULL,
  `data_fim_curso_superior` date NOT NULL,
  `data_colecao_grau` date DEFAULT NULL,
  `data_expedicao` date DEFAULT NULL,
  `data_validade` date DEFAULT NULL,
  `reconhecimento_mec_curso` varchar(255) DEFAULT NULL,
  `arquivo_diploma` varchar(255) DEFAULT NULL,
  `arquivo_historico` varchar(255) DEFAULT NULL,
  `arquivo_declaracao` varchar(255) DEFAULT NULL,
  `arquivo_xml` varchar(255) DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  UNIQUE KEY `codigo_consulta` (`codigo_consulta`),
  UNIQUE KEY `documento_valor` (`documento_valor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `doc_br` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `dados_id` int(11) NOT NULL,
  `rg` varchar(20) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `dados_id` (`dados_id`),
  CONSTRAINT `doc_br_dados_id_fk` FOREIGN KEY (`dados_id`) REFERENCES `dados_global` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- Migra os dados existentes preservando o `id` original de `unip_alunos`
-- (assim `codigo_consulta` já emitido continua resolvendo para a mesma linha).
-- `data_validade` e `motivo_cancelamento` não existiam antes: ficam NULL na migração.
-- `documento_valor` é normalizado para conter só dígitos (novo padrão do CPF).
INSERT INTO `dados_global`
  (`id`, `codigo_consulta`, `nome_completo`, `documento_valor`, `data_nascimento`,
   `cidade_nascimento`, `sexo`, `status_diploma`, `nome_instituicao`, `endereco_instituicao`,
   `reconhecimento_mec_instituicao`, `nome_curso`, `data_inicio`, `data_fim_curso_superior`,
   `data_colecao_grau`, `data_expedicao`, `reconhecimento_mec_curso`,
   `arquivo_diploma`, `arquivo_historico`, `arquivo_declaracao`, `arquivo_xml`, `created_at`)
SELECT
  `id`, `codigo_consulta`, `nome`,
  REPLACE(REPLACE(REPLACE(`cpf`, '.', ''), '-', ''), ' ', ''),
  `data_nascimento`,
  `naturalidade`, `sexo`, `status_registro`, `nome_instituicao`, `endereco_instituicao`,
  `reconhecimento_mec_instituicao`, `nome_curso`, `data_inicio`, `data_conclusao`,
  `data_colecao_grau`, `data_expedicao`, `reconhecimento_mec`,
  `arquivo_diploma`, `arquivo_historico`, `arquivo_declaracao`, `arquivo_xml`, `created_at`
FROM `unip_alunos`;

INSERT INTO `doc_br` (`dados_id`, `rg`)
SELECT `id`, `rg` FROM `unip_alunos`;

COMMIT;

-- Mantém o AUTO_INCREMENT de dados_global à frente do maior id migrado
-- (ALTER TABLE não aceita subquery direto, por isso os 3 passos abaixo).
SET @proximo_id = (SELECT MAX(`id`) + 1 FROM `dados_global`);
SET @sql_auto_increment = CONCAT('ALTER TABLE `dados_global` AUTO_INCREMENT = ', @proximo_id);
PREPARE stmt FROM @sql_auto_increment;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Só rode depois de validar os dados em dados_global/doc_br:
-- DROP TABLE `unip_alunos`;
