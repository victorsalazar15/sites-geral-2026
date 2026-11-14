-- Schema do sistema de controle parental via DNS.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS devices (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    token       TEXT NOT NULL UNIQUE,
    owner       TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    active      INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS categories (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    enabled INTEGER NOT NULL DEFAULT 1
);

-- Dominios agrupados por categoria (ex.: "adulto" -> pornhub.com, xvideos.com, ...)
CREATE TABLE IF NOT EXISTS category_domains (
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    domain      TEXT NOT NULL,
    PRIMARY KEY (category_id, domain)
);

-- Regra de filtragem. device_id NULL = regra global (vale para todos os dispositivos).
-- path NULL = regra vale para o dominio inteiro. path preenchido = so aplica aquele prefixo de URL
-- (exige inspecao via proxy, pois DNS puro nao ve o path em HTTPS).
CREATE TABLE IF NOT EXISTS rules (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id       INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    domain          TEXT NOT NULL,
    path            TEXT,
    action          TEXT NOT NULL CHECK (action IN ('block', 'redirect', 'allow')),
    redirect_target TEXT,
    category_id     INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    enabled         INTEGER NOT NULL DEFAULT 1,
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (action != 'redirect' OR redirect_target IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_rules_domain ON rules(domain);
CREATE INDEX IF NOT EXISTS idx_rules_device ON rules(device_id);

CREATE TABLE IF NOT EXISTS query_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT NOT NULL DEFAULT (datetime('now')),
    device_id    INTEGER REFERENCES devices(id),
    domain       TEXT NOT NULL,
    path         TEXT,
    qtype        TEXT,
    decision     TEXT NOT NULL,
    detail       TEXT,
    response_ms  INTEGER
);

CREATE INDEX IF NOT EXISTS idx_query_log_device_ts ON query_log(device_id, ts);
CREATE INDEX IF NOT EXISTS idx_query_log_domain ON query_log(domain);
CREATE INDEX IF NOT EXISTS idx_query_log_ts ON query_log(ts);

-- Captura completa de request/response, so preenchida quando uma regra do
-- backend Django (SiteRule/GlobalSiteRule) tem rule_type="monitor" e
-- capture_body=1 pra aquele dominio (ver dns_engine/resolver.py e
-- proxy/tls_proxy.py). Tabela separada do query_log porque o conteudo pode
-- ser grande -- so existe linha aqui quando a captura de verdade foi
-- tentada, nao para toda consulta DNS/HTTP comum.
CREATE TABLE IF NOT EXISTS captured_content (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ts                  TEXT NOT NULL DEFAULT (datetime('now')),
    device_token        TEXT,
    domain              TEXT NOT NULL,
    path                TEXT,
    method              TEXT,
    request_headers     TEXT,
    request_body        TEXT,
    request_truncated   INTEGER NOT NULL DEFAULT 0,
    response_status     INTEGER,
    response_headers    TEXT,
    response_body       TEXT,
    response_truncated  INTEGER NOT NULL DEFAULT 0,
    status              TEXT NOT NULL DEFAULT 'ok', -- 'ok' | 'pinning_suspected' | 'error'
    error_detail        TEXT
);

CREATE INDEX IF NOT EXISTS idx_captured_content_device_domain ON captured_content(device_token, domain);
CREATE INDEX IF NOT EXISTS idx_captured_content_ts ON captured_content(ts);
