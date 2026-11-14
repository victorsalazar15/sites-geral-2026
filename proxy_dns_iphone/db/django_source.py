"""Le as regras direto da fonte de dados do backend Django (Controle Parental)
-- o MESMO dado que o app Android usa (tabelas core_childdevice / core_siterule).
So leitura (exceto touch_device_last_seen) -- cadastro de dispositivo e regra
acontece no painel Django (core/iphone_views.py), nao neste projeto.

Dois motores possiveis, escolhidos por _DB_ENGINE (ver config.py):
  "sqlite" -- le um arquivo .sqlite3 direto, em modo read-only de proposito
      (garante que um bug aqui nunca poderia corromper o banco real). Usado
      localmente/dev e na VPS3, que le uma COPIA sincronizada por SSH a
      cada poucos segundos (nao tem acesso de rede ao banco de verdade).
  "mysql" -- conecta direto no MySQL/MariaDB do backend (usado na VPS1, que
      roda o banco localmente). Sem essa opcao aqui nao teria como saber
      de novas regras/aparelhos depois que o backend migrou de SQLite pra
      MySQL -- fica so vendo a "foto" congelada de antes da migracao.
"""
import time
from pathlib import Path

import aiosqlite

import config

# Nem todo config.py (cada VPS pode ter uma copia um pouco defasada da
# outra) define DJANGO_DB_ENGINE -- so foi adicionado quando o modo "mysql"
# passou a existir. getattr com fallback "sqlite" evita derrubar o processo
# com AttributeError numa VPS que ainda nao tem essa variavel; "sqlite" e o
# comportamento que sempre existiu antes dessa opcao ser criada.
_DB_ENGINE = getattr(config, "DJANGO_DB_ENGINE", "sqlite")

# token -> timestamp (time.monotonic) da ultima escrita de last_seen. Evita
# martelar o banco a cada consulta DNS -- so grava de novo depois de um
# tempo minimo (é so pro painel saber "esta online", nao precisa ser exato
# ao segundo).
_LAST_SEEN_MIN_INTERVAL = 30.0
_last_seen_written_at: dict[str, float] = {}


def _ro_uri(db_path: str) -> str:
    return f"file:{Path(db_path).as_posix()}?mode=ro"


async def _mysql_connect():
    import aiomysql  # importado so aqui -- quem so usa sqlite (ex: VPS3) nem precisa ter isso instalado.

    return await aiomysql.connect(
        host=config.DJANGO_MYSQL_HOST,
        port=config.DJANGO_MYSQL_PORT,
        user=config.DJANGO_MYSQL_USER,
        password=config.DJANGO_MYSQL_PASSWORD,
        db=config.DJANGO_MYSQL_DATABASE,
        cursorclass=aiomysql.cursors.DictCursor,
        autocommit=True,
    )


async def fetch_iphone_rules(db_path: str = None) -> list[dict]:
    """Todas as SiteRule ativas de dispositivos iPhone (device_identifier
    comecando com o prefixo iphone-), já com o identificador do dispositivo
    (token) junto -- e o que o RuleStore precisa pra montar o indice."""
    query = """
        SELECT sr.id, sr.domain, sr.path, sr.rule_type, sr.redirect_to,
               sr.redirect_to_path, sr.capture_body, sr.replace_response_find, sr.replace_response_with,
               sr.mock_response_enabled, sr.mock_response_status, sr.mock_response_headers, sr.mock_response_body,
               cd.device_identifier, cd.name AS device_name
        FROM core_siterule sr
        JOIN core_childdevice cd ON cd.id = sr.device_id
        WHERE sr.is_active = 1 AND cd.device_identifier LIKE %s
    """
    prefix_like = f"{config.DJANGO_IPHONE_PREFIX}%"

    if _DB_ENGINE == "mysql":
        conn = await _mysql_connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(query, (prefix_like,))
                return list(await cur.fetchall())
        finally:
            conn.close()

    db_path = db_path or config.DJANGO_DB_PATH
    async with aiosqlite.connect(_ro_uri(db_path), uri=True) as conn:
        conn.row_factory = aiosqlite.Row
        cur = await conn.execute(query.replace("%s", "?"), (prefix_like,))
        return [dict(r) for r in await cur.fetchall()]


async def fetch_global_rules(db_path: str = None) -> list[dict]:
    """Todas as GlobalSiteRule ativas -- regras "modelo" que valem pra
    QUALQUER aparelho da familia inteira (nao tem coluna de dono, sao
    globais no sistema todo, por isso sao seguras de aplicar mesmo sem saber
    de qual iPhone especifico veio a conexao -- ver resolver.py, usado como
    fallback quando o dispositivo nao pode ser identificado por IPv6)."""
    query = """
        SELECT id, domain, path, rule_type, redirect_to, redirect_to_path, capture_body,
               replace_response_find, replace_response_with,
               mock_response_enabled, mock_response_status, mock_response_headers, mock_response_body
        FROM core_globalsiterule
        WHERE is_active = 1
    """

    if _DB_ENGINE == "mysql":
        conn = await _mysql_connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(query)
                return list(await cur.fetchall())
        finally:
            conn.close()

    db_path = db_path or config.DJANGO_DB_PATH
    async with aiosqlite.connect(_ro_uri(db_path), uri=True) as conn:
        conn.row_factory = aiosqlite.Row
        cur = await conn.execute(query)
        return [dict(r) for r in await cur.fetchall()]


async def touch_device_last_seen(token: str, db_path: str = None) -> None:
    """Atualiza ChildDevice.last_seen -- e o que faz o painel mostrar o
    dispositivo como "ativo" depois que o perfil e instalado de verdade.

    Prefere HTTP POST pro endpoint publico do backend (/iphone/heartbeat/<token>/)
    quando config.BACKEND_HEARTBEAT_URL estiver definido -- e o unico jeito
    que funciona em producao, onde o proxy le um SNAPSHOT local sincronizado
    do backend: escrever no snapshot nao propaga, porque a proxima sync
    sobrescreve. No modo mysql, fallback antigo pra UPDATE direto, caso o
    proxy esteja rodando na mesma maquina do MySQL do backend.
    """
    now = time.monotonic()
    last = _last_seen_written_at.get(token, 0.0)
    if now - last < _LAST_SEEN_MIN_INTERVAL:
        return
    _last_seen_written_at[token] = now

    heartbeat_url = getattr(config, "BACKEND_HEARTBEAT_URL", None)
    if heartbeat_url:
        import aiohttp
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=5)
            ) as session:
                await session.post(heartbeat_url.rstrip("/") + f"/{token}/")
        except Exception:
            # Nao deixa falha de heartbeat derrubar a resolucao da query DNS
            # -- se o backend estiver fora do ar, o DNS continua respondendo.
            pass
        return

    if _DB_ENGINE == "mysql":
        conn = await _mysql_connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE core_childdevice SET last_seen = UTC_TIMESTAMP(6) WHERE device_identifier = %s",
                    (token,),
                )
        finally:
            conn.close()
        return

    db_path = db_path or config.DJANGO_DB_PATH
    async with aiosqlite.connect(db_path) as conn:
        await conn.execute(
            "UPDATE core_childdevice SET last_seen = datetime('now') WHERE device_identifier = ?",
            (token,),
        )
        await conn.commit()


async def fetch_device_by_token(token: str, db_path: str = None) -> dict | None:
    query = "SELECT id, name, device_identifier FROM core_childdevice WHERE device_identifier = %s"

    if _DB_ENGINE == "mysql":
        conn = await _mysql_connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(query, (token,))
                row = await cur.fetchone()
                return dict(row) if row else None
        finally:
            conn.close()

    db_path = db_path or config.DJANGO_DB_PATH
    async with aiosqlite.connect(_ro_uri(db_path), uri=True) as conn:
        conn.row_factory = aiosqlite.Row
        cur = await conn.execute(query.replace("%s", "?"), (token,))
        row = await cur.fetchone()
        return dict(row) if row else None
