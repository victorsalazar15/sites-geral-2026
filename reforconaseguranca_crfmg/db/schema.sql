PRAGMA foreign_keys = ON;

-- Uma inscricao "rascunho" e criada no Passo 0 (CPF + tipo) e vai sendo
-- completada a cada passo do wizard. O rascunho e identificado por um UUID
-- opaco (draft_uid), nunca pelo id sequencial, para nao ser adivinhavel.
CREATE TABLE IF NOT EXISTS inscricoes (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_uid           TEXT NOT NULL UNIQUE,
    cpf                 TEXT NOT NULL,
    tipo_inscricao      TEXT NOT NULL CHECK (tipo_inscricao IN ('farmaceutico', 'tecnico')),

    -- Passo 1 - Dados Pessoais
    nome                TEXT,
    data_nascimento     TEXT,
    sexo                TEXT CHECK (sexo IN ('F', 'M', 'O') OR sexo IS NULL),
    nacionalidade       TEXT CHECK (nacionalidade IN ('brasileira', 'naturalizado', 'estrangeira') OR nacionalidade IS NULL),
    uf_naturalidade     TEXT,
    naturalidade        TEXT,
    passaporte          TEXT,
    pais_origem         TEXT,
    naturalidade_estrangeira TEXT,
    identidade_rg       TEXT,
    identidade_data_emissao TEXT,
    uf_identidade       TEXT,
    orgao_emissor       TEXT,
    estado_civil        TEXT,
    tipo_sanguineo      TEXT,
    certificado_militar TEXT,
    titulo_eleitoral    TEXT,
    titulo_eleitoral_zona TEXT,
    titulo_eleitoral_secao TEXT,
    uf_titulo_eleitoral TEXT,
    nome_mae            TEXT,
    nome_pai            TEXT,
    email               TEXT,
    celular             TEXT,
    telefone            TEXT,
    senha_hash          TEXT,

    -- Controle de fluxo do wizard
    passo_atual         INTEGER NOT NULL DEFAULT 1,
    concluida           INTEGER NOT NULL DEFAULT 0,

    -- Situacao do cadastro apos a conclusao, definida pelo painel administrativo
    situacao            TEXT NOT NULL DEFAULT 'pendente' CHECK (situacao IN ('pendente', 'deferido', 'indeferido', 'regular')),

    -- Protocolo (gerado automaticamente na conclusao, mas o painel
    -- administrativo pode sobrescrever manualmente -- inscricoes concluidas
    -- antes dessa coluna existir ficam com protocolo NULL ate o admin
    -- preencher a mao) e prazo estimado de analise, exibidos na tela de
    -- acompanhamento do candidato.
    protocolo            TEXT,
    prazo_estimado_dias  INTEGER NOT NULL DEFAULT 5,

    -- Numero de inscricao definitivo no CRF/MG (ex.: registro profissional),
    -- distinto do protocolo acima -- preenchido manualmente pelo painel
    -- administrativo e exibido na Area Restrita do profissional.
    inscricao_crfmg      TEXT,

    criada_em           TEXT NOT NULL DEFAULT (datetime('now')),
    atualizada_em       TEXT NOT NULL DEFAULT (datetime('now')),
    concluida_em        TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_inscricoes_cpf ON inscricoes (cpf);

-- Passo 2 - Endereco
CREATE TABLE IF NOT EXISTS enderecos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id    INTEGER NOT NULL UNIQUE REFERENCES inscricoes (id) ON DELETE CASCADE,
    cep             TEXT NOT NULL,
    logradouro      TEXT NOT NULL,
    numero          TEXT NOT NULL,
    complemento     TEXT,
    bairro          TEXT NOT NULL,
    cidade          TEXT NOT NULL,
    uf              TEXT NOT NULL
);

-- Passo 3 - Forma de ingresso
CREATE TABLE IF NOT EXISTS dados_inscricao (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id        INTEGER NOT NULL UNIQUE REFERENCES inscricoes (id) ON DELETE CASCADE,
    forma_ingresso      TEXT NOT NULL CHECK (forma_ingresso IN ('primaria', 'secundaria', 'transferencia'))
);

-- Passo 4 - Escolaridade
CREATE TABLE IF NOT EXISTS escolaridade (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id        INTEGER NOT NULL UNIQUE REFERENCES inscricoes (id) ON DELETE CASCADE,
    instituicao          TEXT NOT NULL,
    data_colacao_grau    TEXT NOT NULL,
    uf_instituicao        TEXT NOT NULL,
    cidade_instituicao    TEXT NOT NULL
);

-- Passo 5 - Termos (duas declaracoes, ambas obrigatorias)
CREATE TABLE IF NOT EXISTS termos_aceite (
    id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id                INTEGER NOT NULL UNIQUE REFERENCES inscricoes (id) ON DELETE CASCADE,
    aceite_veracidade           INTEGER NOT NULL DEFAULT 0,
    aceite_responsabilidade     INTEGER NOT NULL DEFAULT 0,
    aceito_em                   TEXT NOT NULL DEFAULT (datetime('now')),
    ip_origem                   TEXT
);

-- Pagina final "Anexos" (fora do stepper de 5 passos) -- documentos exigidos
-- pra analise da inscricao. Nunca servidos direto de static/, so por rota
-- que confere o dono do rascunho.
CREATE TABLE IF NOT EXISTS uploads (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id    INTEGER NOT NULL REFERENCES inscricoes (id) ON DELETE CASCADE,
    tipo_documento  TEXT NOT NULL CHECK (
        tipo_documento IN ('rg_frente', 'rg_verso', 'cpf', 'titulo_eleitor', 'diploma', 'historico', 'outros')
    ),
    nome_original   TEXT NOT NULL,
    nome_armazenado TEXT NOT NULL UNIQUE,
    content_type    TEXT NOT NULL,
    tamanho_bytes   INTEGER NOT NULL,
    criado_em       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Linha do tempo de andamento exibida ao candidato apos a conclusao da
-- inscricao. So pode existir uma linha com concluido = 0 por inscricao (a
-- etapa "atual") -- essa regra e garantida pelo codigo (admin/routes.py),
-- nao pelo schema.
CREATE TABLE IF NOT EXISTS andamentos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id    INTEGER NOT NULL REFERENCES inscricoes (id) ON DELETE CASCADE,
    texto           TEXT NOT NULL,
    concluido       INTEGER NOT NULL DEFAULT 0,
    criado_em       TEXT NOT NULL DEFAULT (datetime('now')),
    concluido_em    TEXT
);

-- Agendamento presencial (pagina /agendamento). O status "tem vaga / lotado"
-- de cada dia no calendario e simulado (pseudo-aleatorio, estavel por
-- local+data -- ver agendamento/disponibilidade.py); mas o horario em si,
-- uma vez reservado aqui, fica realmente indisponivel pra outra pessoa.
CREATE TABLE IF NOT EXISTS agendamentos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id    INTEGER NOT NULL REFERENCES inscricoes (id) ON DELETE CASCADE,
    protocolo       TEXT NOT NULL UNIQUE,
    nome            TEXT NOT NULL,
    email           TEXT NOT NULL,
    telefone        TEXT,
    numero_inscricao TEXT,
    local_codigo    TEXT NOT NULL,
    servico_codigo  TEXT NOT NULL,
    data_agendamento TEXT NOT NULL,
    horario         TEXT NOT NULL,
    guiche          TEXT NOT NULL,
    criado_em       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_agendamentos_slot
    ON agendamentos (local_codigo, data_agendamento, horario, guiche);
