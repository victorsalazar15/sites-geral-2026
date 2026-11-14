-- Esquema das tabelas de diploma (MySQL/MariaDB).
-- Referência apenas — não é executado automaticamente pelo código (inc/db.php
-- só conecta e consulta; quem cria/mantém essas tabelas é o banco já
-- existente na VPS).
--
-- Mesmas tabelas e colunas do projeto de consulta de diploma original:
-- dados_global (registro principal) e doc_br (documentos complementares,
-- como o RG). inc/certificados.php consulta as duas via LEFT JOIN por
-- codigo_consulta e converte o resultado para o formato dos painéis em
-- mapear_linha_dados_global() — ver inc/certificados.php.

CREATE DATABASE IF NOT EXISTS cruzeiroforte
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE cruzeiroforte;

CREATE TABLE IF NOT EXISTS dados_global (
  id                             INT UNSIGNED NOT NULL AUTO_INCREMENT,
  codigo_consulta                VARCHAR(20)  NOT NULL,
  nome_completo                  VARCHAR(150) NOT NULL,
  documento_valor                VARCHAR(20)  NOT NULL,
  data_nascimento                DATE         NULL,
  cidade_nascimento              VARCHAR(150) NULL,
  nome_curso                     VARCHAR(150) NOT NULL,
  data_inicio                    DATE         NULL,
  data_fim_curso_superior        DATE         NULL,
  data_colecao_grau              DATE         NULL,
  data_expedicao                 DATE         NULL,
  reconhecimento_mec_curso       VARCHAR(255) NULL,
  arquivo_diploma                VARCHAR(255) NULL,
  arquivo_historico              VARCHAR(255) NULL,
  arquivo_declaracao             VARCHAR(255) NULL,
  arquivo_xml                    VARCHAR(255) NULL,
  status_diploma                 VARCHAR(40)  NULL,
  sexo                           VARCHAR(20)  NULL,
  nome_instituicao               VARCHAR(150) NULL,
  endereco_instituicao           VARCHAR(255) NULL,
  reconhecimento_mec_instituicao VARCHAR(255) NULL,

  PRIMARY KEY (id),
  UNIQUE KEY uq_codigo_consulta (codigo_consulta),
  KEY idx_documento_valor (documento_valor)
) ENGINE = InnoDB;

CREATE TABLE IF NOT EXISTS doc_br (
  id        INT UNSIGNED NOT NULL AUTO_INCREMENT,
  dados_id  INT UNSIGNED NOT NULL,
  rg        VARCHAR(20) NULL,

  PRIMARY KEY (id),
  KEY idx_dados_id (dados_id),
  CONSTRAINT fk_doc_br_dados FOREIGN KEY (dados_id) REFERENCES dados_global (id)
) ENGINE = InnoDB;
