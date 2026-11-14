"""Camada de acesso ao banco de dados (SQLite via aiosqlite)."""
import asyncio
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

import config

_SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

# asyncio.create_task() so guarda referencia FRACA pra task -- sem uma
# referencia forte em algum lugar, o coletor de lixo do Python pode destruir
# a task NO MEIO da execucao, mesmo ela ainda estando pendente (aviso
# "Task was destroyed but it is pending!" no log). Isso e mais provavel de
# acontecer quanto mais tempo a task leva pra terminar -- e foi exatamente
# o que fazia log_query/save_captured_content sumirem silenciosamente em
# conexoes mais longas (capture), mesmo com a conexao de rede funcionando
# normalmente. fire_and_forget mantem a referencia ate a task terminar.
_background_tasks: set = set()


def fire_and_forget(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task


async def init_db(db_path: str = None) -> None:
    """Cria o arquivo de banco e aplica o schema, se necessario."""
    db_path = db_path or config.DB_PATH
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
    async with aiosqlite.connect(db_path) as conn:
        # WAL deixa leitor (ex: script de trim/backup rodando por fora) e
        # escritor conviverem sem "database is locked" -- sem isso, sob
        # trafego pesado (query_log escrevendo varias vezes por segundo),
        # qualquer conexao externa concorrente falhava na hora, mesmo com
        # busy_timeout alto (nao sobra brecha livre pra pegar o lock).
        await conn.execute("PRAGMA journal_mode=WAL;")
        await conn.execute("PRAGMA busy_timeout=5000;")
        await conn.executescript(schema_sql)
        await conn.commit()


@asynccontextmanager
async def get_conn(db_path: str = None):
    db_path = db_path or config.DB_PATH
    conn = await aiosqlite.connect(db_path)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA busy_timeout=5000;")
    try:
        yield conn
    finally:
        await conn.close()


def normalize_domain(domain: str) -> str:
    return domain.strip().lower().rstrip(".")


def normalize_path(path: str | None) -> str | None:
    if not path:
        return None
    path = path.strip()
    if not path:
        return None
    if not path.startswith("/"):
        path = "/" + path
    # remove barra final redundante, exceto se for so "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return path


# --------------------------------------------------------------------------
# Devices
# --------------------------------------------------------------------------

async def add_device(name: str, owner: str = None, db_path: str = None) -> dict:
    token = secrets.token_hex(8)
    async with get_conn(db_path) as conn:
        cur = await conn.execute(
            "INSERT INTO devices (name, token, owner) VALUES (?, ?, ?)",
            (name, token, owner),
        )
        await conn.commit()
        device_id = cur.lastrowid
    return {"id": device_id, "name": name, "token": token, "owner": owner}


async def list_devices(db_path: str = None) -> list[dict]:
    async with get_conn(db_path) as conn:
        cur = await conn.execute("SELECT * FROM devices ORDER BY id")
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def get_device_by_token(token: str, db_path: str = None) -> dict | None:
    async with get_conn(db_path) as conn:
        cur = await conn.execute("SELECT * FROM devices WHERE token = ? AND active = 1", (token,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def set_device_active(device_id: int, active: bool, db_path: str = None) -> None:
    async with get_conn(db_path) as conn:
        await conn.execute("UPDATE devices SET active = ? WHERE id = ?", (int(active), device_id))
        await conn.commit()


# --------------------------------------------------------------------------
# Categories
# --------------------------------------------------------------------------

async def add_category(name: str, db_path: str = None) -> int:
    async with get_conn(db_path) as conn:
        cur = await conn.execute(
            "INSERT INTO categories (name) VALUES (?) ON CONFLICT(name) DO NOTHING",
            (name,),
        )
        await conn.commit()
        if cur.lastrowid:
            return cur.lastrowid
        cur2 = await conn.execute("SELECT id FROM categories WHERE name = ?", (name,))
        row = await cur2.fetchone()
        return row["id"]


async def toggle_category(category_id: int, enabled: bool, db_path: str = None) -> None:
    async with get_conn(db_path) as conn:
        await conn.execute(
            "UPDATE categories SET enabled = ? WHERE id = ?", (int(enabled), category_id)
        )
        await conn.commit()


async def add_domain_to_category(category_id: int, domain: str, db_path: str = None) -> None:
    domain = normalize_domain(domain)
    async with get_conn(db_path) as conn:
        await conn.execute(
            "INSERT OR IGNORE INTO category_domains (category_id, domain) VALUES (?, ?)",
            (category_id, domain),
        )
        await conn.commit()


async def list_categories(db_path: str = None) -> list[dict]:
    async with get_conn(db_path) as conn:
        cur = await conn.execute("SELECT * FROM categories ORDER BY id")
        return [dict(r) for r in await cur.fetchall()]


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------

async def add_rule(
    domain: str,
    action: str,
    device_id: int = None,
    path: str = None,
    redirect_target: str = None,
    category_id: int = None,
    notes: str = None,
    db_path: str = None,
) -> int:
    domain = normalize_domain(domain)
    path = normalize_path(path)
    if action not in ("block", "redirect", "allow"):
        raise ValueError(f"acao invalida: {action}")
    if action == "redirect" and not redirect_target:
        raise ValueError("redirect_target e obrigatorio quando action='redirect'")
    async with get_conn(db_path) as conn:
        cur = await conn.execute(
            """INSERT INTO rules (device_id, domain, path, action, redirect_target, category_id, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (device_id, domain, path, action, redirect_target, category_id, notes),
        )
        await conn.commit()
        return cur.lastrowid


async def list_rules(db_path: str = None) -> list[dict]:
    async with get_conn(db_path) as conn:
        cur = await conn.execute("SELECT * FROM rules ORDER BY id")
        return [dict(r) for r in await cur.fetchall()]


async def delete_rule(rule_id: int, db_path: str = None) -> None:
    async with get_conn(db_path) as conn:
        await conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
        await conn.commit()


async def set_rule_enabled(rule_id: int, enabled: bool, db_path: str = None) -> None:
    async with get_conn(db_path) as conn:
        await conn.execute("UPDATE rules SET enabled = ? WHERE id = ?", (int(enabled), rule_id))
        await conn.commit()


async def fetch_active_rules_expanded(db_path: str = None) -> list[dict]:
    """Retorna todas as regras ativas (habilitadas e cuja categoria, se houver, tambem esta habilitada),
    incluindo as regras derivadas de category_domains (uma linha 'virtual' por dominio da categoria)."""
    async with get_conn(db_path) as conn:
        cur = await conn.execute(
            """SELECT r.* FROM rules r
               LEFT JOIN categories c ON r.category_id = c.id
               WHERE r.enabled = 1 AND (r.category_id IS NULL OR c.enabled = 1)"""
        )
        direct_rules = [dict(r) for r in await cur.fetchall()]

        cur2 = await conn.execute(
            """SELECT cd.domain, cd.category_id, c.name as category_name
               FROM category_domains cd
               JOIN categories c ON cd.category_id = c.id
               WHERE c.enabled = 1"""
        )
        category_domain_rows = await cur2.fetchall()

    # Dominios de categoria viram regras "block" globais implicitas, a menos que ja exista
    # uma regra explicita (direct_rules) cobrindo o mesmo dominio -- nesse caso a explicita prevalece.
    explicit_domains = {r["domain"] for r in direct_rules if r["device_id"] is None}
    for row in category_domain_rows:
        if row["domain"] in explicit_domains:
            continue
        direct_rules.append(
            {
                "id": None,
                "device_id": None,
                "domain": row["domain"],
                "path": None,
                "action": "block",
                "redirect_target": None,
                "category_id": row["category_id"],
                "enabled": 1,
                "notes": f"categoria:{row['category_name']}",
            }
        )
    return direct_rules


# --------------------------------------------------------------------------
# Query log
# --------------------------------------------------------------------------

async def log_query(
    domain: str,
    decision: str,
    device_id: int = None,
    path: str = None,
    qtype: str = None,
    detail: str = None,
    response_ms: int = None,
    db_path: str = None,
) -> None:
    async with get_conn(db_path) as conn:
        await conn.execute(
            """INSERT INTO query_log (device_id, domain, path, qtype, decision, detail, response_ms)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (device_id, domain, path, qtype, decision, detail, response_ms),
        )
        await conn.commit()


async def query_logs(
    device_id: int = None,
    domain_like: str = None,
    limit: int = 200,
    db_path: str = None,
) -> list[dict]:
    sql = "SELECT * FROM query_log WHERE 1=1"
    params = []
    if device_id is not None:
        sql += " AND device_id = ?"
        params.append(device_id)
    if domain_like:
        sql += " AND domain LIKE ?"
        params.append(f"%{domain_like}%")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)
    async with get_conn(db_path) as conn:
        cur = await conn.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]


# --------------------------------------------------------------------------
# Captured content (request/response completos, so pra dominios com
# capture_body ligado -- ver dns_engine/resolver.py e proxy/tls_proxy.py)
# --------------------------------------------------------------------------

async def save_captured_content(
    domain: str,
    device_token: str = None,
    path: str = None,
    method: str = None,
    request_headers: str = None,
    request_body: str = None,
    request_truncated: bool = False,
    response_status: int = None,
    response_headers: str = None,
    response_body: str = None,
    response_truncated: bool = False,
    status: str = "ok",
    error_detail: str = None,
    db_path: str = None,
) -> None:
    async with get_conn(db_path) as conn:
        await conn.execute(
            """INSERT INTO captured_content (
                device_token, domain, path, method,
                request_headers, request_body, request_truncated,
                response_status, response_headers, response_body, response_truncated,
                status, error_detail
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                device_token, domain, path, method,
                request_headers, request_body, int(request_truncated),
                response_status, response_headers, response_body, int(response_truncated),
                status, error_detail,
            ),
        )
        await conn.commit()


async def list_captured_content(
    device_token: str = None,
    domain_like: str = None,
    limit: int = 200,
    db_path: str = None,
) -> list[dict]:
    sql = (
        "SELECT id, ts, device_token, domain, path, method, response_status, status, error_detail "
        "FROM captured_content WHERE 1=1"
    )
    params = []
    if device_token is not None:
        sql += " AND device_token = ?"
        params.append(device_token)
    if domain_like:
        sql += " AND domain LIKE ?"
        params.append(f"%{domain_like}%")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)
    async with get_conn(db_path) as conn:
        cur = await conn.execute(sql, params)
        return [dict(r) for r in await cur.fetchall()]


async def get_captured_content(entry_id: int, db_path: str = None) -> dict | None:
    async with get_conn(db_path) as conn:
        cur = await conn.execute("SELECT * FROM captured_content WHERE id = ?", (entry_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


if __name__ == "__main__":
    asyncio.run(init_db())
    print(f"Banco inicializado em {config.DB_PATH}")
