'use strict';

// Gerenciador de banco SQLite via sql.js
// Persistência: IndexedDB (sem limite de 5MB do chrome.storage)
class DatabaseManager {
  constructor() {
    this.db = null;
    this.SQL = null;
    this._initPromise = null;
    this._saveTimer = null;
    this.SAVE_DEBOUNCE_MS = 800;
    this.IDB_NAME = 'NavigacaoSeguraDB';
    this.IDB_VERSION = 1;
  }

  // Inicializa uma única vez — chamadas repetidas retornam a mesma Promise
  initialize() {
    if (!this._initPromise) {
      this._initPromise = this._doInit();
    }
    return this._initPromise;
  }

  async _doInit() {
    // initSqlJs é exposto globalmente após importScripts('./lib/sql-wasm.js')
    this.SQL = await initSqlJs({
      locateFile: file => chrome.runtime.getURL(`lib/${file}`)
    });

    const saved = await this._loadFromIDB();
    if (saved) {
      this.db = new this.SQL.Database(saved);
      console.log('[DB] Banco carregado do storage existente');
    } else {
      this.db = new this.SQL.Database();
      console.log('[DB] Novo banco criado');
    }

    this._applySchema();
    console.log('[DB] Schema aplicado — banco pronto');
  }

  _applySchema() {
    this.db.run(`
      CREATE TABLE IF NOT EXISTS cookies (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT    NOT NULL,
        value       TEXT    DEFAULT '',
        domain      TEXT    NOT NULL,
        path        TEXT    DEFAULT '/',
        secure      INTEGER DEFAULT 0,
        http_only   INTEGER DEFAULT 0,
        same_site   TEXT    DEFAULT 'unspecified',
        expires     INTEGER,
        url         TEXT,
        session     INTEGER DEFAULT 0,
        captured_at INTEGER DEFAULT (strftime('%s','now')),
        updated_at  INTEGER DEFAULT (strftime('%s','now')),
        UNIQUE(name, domain, path)
      )
    `);

    this.db.run(`
      CREATE TABLE IF NOT EXISTS cache (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        url              TEXT    UNIQUE NOT NULL,
        response_body    TEXT,
        response_headers TEXT,
        status_code      INTEGER DEFAULT 200,
        content_type     TEXT,
        cached_at        INTEGER DEFAULT (strftime('%s','now')),
        expires_at       INTEGER,
        hit_count        INTEGER DEFAULT 0,
        size_bytes       INTEGER DEFAULT 0
      )
    `);

    this.db.run(`
      CREATE TABLE IF NOT EXISTS rules_cache (
        id                    INTEGER PRIMARY KEY AUTOINCREMENT,
        rule_id               INTEGER UNIQUE NOT NULL,
        source                TEXT    NOT NULL,
        destination           TEXT    NOT NULL,
        enabled               INTEGER DEFAULT 1,
        preserve_path         INTEGER DEFAULT 0,
        allow_external_domain INTEGER DEFAULT 0,
        description           TEXT,
        cached_at             INTEGER DEFAULT (strftime('%s','now'))
      )
    `);

    // Índices para consultas frequentes
    this.db.run('CREATE INDEX IF NOT EXISTS idx_cookies_domain  ON cookies(domain)');
    this.db.run('CREATE INDEX IF NOT EXISTS idx_cache_url       ON cache(url)');
    this.db.run('CREATE INDEX IF NOT EXISTS idx_cache_expires   ON cache(expires_at)');
    this.db.run('CREATE INDEX IF NOT EXISTS idx_rules_enabled   ON rules_cache(enabled)');
  }

  // ─── Persistência via IndexedDB ──────────────────────────────────────────

  _openIDB() {
    return new Promise((resolve, reject) => {
      const req = indexedDB.open(this.IDB_NAME, this.IDB_VERSION);
      req.onupgradeneeded = e => {
        const idb = e.target.result;
        if (!idb.objectStoreNames.contains('sqlite')) {
          idb.createObjectStore('sqlite');
        }
      };
      req.onsuccess = e => resolve(e.target.result);
      req.onerror  = ()  => reject(req.error);
    });
  }

  async _loadFromIDB() {
    let idb;
    try {
      idb = await this._openIDB();
      return await new Promise((resolve, reject) => {
        const tx  = idb.transaction('sqlite', 'readonly');
        const req = tx.objectStore('sqlite').get('database');
        req.onsuccess = e => resolve(e.target.result ? new Uint8Array(e.target.result) : null);
        req.onerror   = () => reject(req.error);
      });
    } catch (err) {
      console.warn('[DB] Falha ao carregar do IDB:', err);
      return null;
    } finally {
      if (idb) idb.close();
    }
  }

  async _saveToIDB() {
    if (!this.db) return;
    const data = this.db.export();
    let idb;
    try {
      idb = await this._openIDB();
      await new Promise((resolve, reject) => {
        const tx    = idb.transaction('sqlite', 'readwrite');
        const store = tx.objectStore('sqlite');
        store.put(data.buffer, 'database');
        tx.oncomplete = resolve;
        tx.onerror    = () => reject(tx.error);
      });
    } catch (err) {
      console.error('[DB] Falha ao salvar no IDB:', err);
    } finally {
      if (idb) idb.close();
    }
  }

  // Salva no máximo 1x por SAVE_DEBOUNCE_MS para evitar I/O excessivo
  _scheduleSave() {
    if (this._saveTimer) clearTimeout(this._saveTimer);
    this._saveTimer = setTimeout(
      () => this._saveToIDB().catch(err => console.error('[DB] Erro no save agendado:', err)),
      this.SAVE_DEBOUNCE_MS
    );
  }

  async _ensureReady() {
    await this.initialize();
  }

  // ─── Operações de Cookies ────────────────────────────────────────────────

  async saveCookie(cookie) {
    await this._ensureReady();
    this.db.run(
      `INSERT INTO cookies
         (name, value, domain, path, secure, http_only, same_site, expires, url, session, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, strftime('%s','now'))
       ON CONFLICT(name, domain, path) DO UPDATE SET
         value     = excluded.value,
         secure    = excluded.secure,
         http_only = excluded.http_only,
         same_site = excluded.same_site,
         expires   = excluded.expires,
         session   = excluded.session,
         updated_at = strftime('%s','now')`,
      [
        cookie.name,
        cookie.value        || '',
        cookie.domain,
        cookie.path         || '/',
        cookie.secure       ? 1 : 0,
        cookie.httpOnly     ? 1 : 0,
        cookie.sameSite     || 'unspecified',
        cookie.expirationDate ? Math.floor(cookie.expirationDate) : null,
        cookie.url          || null,
        cookie.session      ? 1 : 0
      ]
    );
    this._scheduleSave();
  }

  async deleteCookie(name, domain, path) {
    await this._ensureReady();
    this.db.run(
      'DELETE FROM cookies WHERE name = ? AND domain = ? AND path = ?',
      [name, domain, path || '/']
    );
    this._scheduleSave();
  }

  async getCookies(filter = {}) {
    await this._ensureReady();
    let sql = 'SELECT * FROM cookies WHERE 1=1';
    const params = [];

    if (filter.domain) {
      const d = filter.domain.replace(/^\./, '');
      sql += ' AND (domain = ? OR domain = ? OR domain LIKE ?)';
      params.push(filter.domain, d, `%.${d}`);
    }
    if (filter.name) {
      sql += ' AND name = ?';
      params.push(filter.name);
    }
    if (filter.secure !== undefined) {
      sql += ' AND secure = ?';
      params.push(filter.secure ? 1 : 0);
    }

    sql += ' ORDER BY domain, name';
    return this._select(sql, params);
  }

  async getCookieCount() {
    await this._ensureReady();
    return this._select('SELECT COUNT(*) as total FROM cookies')[0].total;
  }

  // ─── Operações de Cache ──────────────────────────────────────────────────

  async saveCache(url, data = {}) {
    await this._ensureReady();
    const ttl       = data.ttlSeconds || 300;
    const expiresAt = Math.floor(Date.now() / 1000) + ttl;
    const body      = typeof data.body === 'string' ? data.body : JSON.stringify(data.body ?? null);
    const headers   = data.headers ? JSON.stringify(data.headers) : null;
    const sizeBytes = body ? body.length : 0;

    this.db.run(
      `INSERT INTO cache
         (url, response_body, response_headers, status_code, content_type, expires_at, size_bytes)
       VALUES (?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(url) DO UPDATE SET
         response_body    = excluded.response_body,
         response_headers = excluded.response_headers,
         status_code      = excluded.status_code,
         content_type     = excluded.content_type,
         cached_at        = strftime('%s','now'),
         expires_at       = excluded.expires_at,
         hit_count        = hit_count + 1,
         size_bytes       = excluded.size_bytes`,
      [url, body, headers, data.status || 200, data.contentType || null, expiresAt, sizeBytes]
    );
    this._scheduleSave();
  }

  async getCache(url) {
    await this._ensureReady();
    const now  = Math.floor(Date.now() / 1000);
    const rows = this._select(
      'SELECT * FROM cache WHERE url = ? AND (expires_at IS NULL OR expires_at > ?)',
      [url, now]
    );
    if (rows.length === 0) return null;

    // Incrementa contador de hits
    this.db.run('UPDATE cache SET hit_count = hit_count + 1 WHERE url = ?', [url]);
    this._scheduleSave();

    const row = rows[0];
    return {
      ...row,
      response_body: (() => {
        try { return JSON.parse(row.response_body); } catch { return row.response_body; }
      })(),
      response_headers: (() => {
        try { return JSON.parse(row.response_headers); } catch { return {}; }
      })()
    };
  }

  async invalidateCache(url) {
    await this._ensureReady();
    this.db.run('DELETE FROM cache WHERE url = ?', [url]);
    this._scheduleSave();
  }

  async cleanExpiredCache() {
    await this._ensureReady();
    const now = Math.floor(Date.now() / 1000);
    this.db.run(
      'DELETE FROM cache WHERE expires_at IS NOT NULL AND expires_at < ?',
      [now]
    );
    this._scheduleSave();
    console.log('[DB] Entradas de cache expiradas removidas');
  }

  // ─── Operações de Regras (cache das regras da API) ────────────────────────

  async saveRules(rules) {
    await this._ensureReady();
    this.db.run('BEGIN TRANSACTION');
    try {
      this.db.run('DELETE FROM rules_cache');
      for (const rule of rules) {
        this.db.run(
          `INSERT INTO rules_cache
             (rule_id, source, destination, enabled, preserve_path, allow_external_domain, description)
           VALUES (?, ?, ?, ?, ?, ?, ?)`,
          [
            rule.id,
            rule.source,
            rule.destination,
            rule.enabled              ? 1 : 0,
            rule.preservePath         ? 1 : 0,
            rule.allowExternalDomain  ? 1 : 0,
            rule.description || null
          ]
        );
      }
      this.db.run('COMMIT');
      this._scheduleSave();
      console.log(`[DB] ${rules.length} regras salvas no cache SQL`);
    } catch (err) {
      this.db.run('ROLLBACK');
      throw err;
    }
  }

  async getRules(apenasAtivas = true) {
    await this._ensureReady();
    const sql = apenasAtivas
      ? 'SELECT * FROM rules_cache WHERE enabled = 1 ORDER BY rule_id'
      : 'SELECT * FROM rules_cache ORDER BY rule_id';
    return this._select(sql);
  }

  // ─── Interface SQL genérica ──────────────────────────────────────────────

  // SELECT — retorna array de objetos
  _select(sql, params = []) {
    const stmt = this.db.prepare(sql);
    if (params.length > 0) stmt.bind(params);
    const rows = [];
    while (stmt.step()) rows.push(stmt.getAsObject());
    stmt.free();
    return rows;
  }

  // SELECT público (garante init)
  async query(sql, params = []) {
    await this._ensureReady();
    return this._select(sql, params);
  }

  // INSERT/UPDATE/DELETE público (garante init + agenda save)
  async execute(sql, params = []) {
    await this._ensureReady();
    this.db.run(sql, params);
    this._scheduleSave();
  }

  // ─── Estatísticas ────────────────────────────────────────────────────────

  async getStats() {
    await this._ensureReady();
    const now = Math.floor(Date.now() / 1000);

    const [cookieStat]  = this._select('SELECT COUNT(*) as total FROM cookies');
    const [cacheStat]   = this._select('SELECT COUNT(*) as total, SUM(size_bytes) as bytes FROM cache');
    const [expiredStat] = this._select(
      'SELECT COUNT(*) as total FROM cache WHERE expires_at IS NOT NULL AND expires_at < ?',
      [now]
    );
    const [rulesStat]   = this._select('SELECT COUNT(*) as total FROM rules_cache WHERE enabled = 1');

    return {
      cookies:       cookieStat.total,
      cache:         { entries: cacheStat.total, sizeBytes: cacheStat.bytes || 0 },
      expiredCache:  expiredStat.total,
      activeRules:   rulesStat.total
    };
  }
}

// Singleton — acessível em todo o service worker após importScripts
const dbManager = new DatabaseManager();
