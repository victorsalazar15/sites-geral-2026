"""Leitura (somente leitura) do log de consultas DNS/proxy do iPhone.

Esse log é gravado pelo projeto irmão proxy_dns_iphone (tabela query_log em
data/parental.db) -- não existe nenhuma sincronização automática desse dado
pra um model Django (diferente do BrowsingLog, que é alimentado pelo addon
do notebook). Esta tela lê o arquivo direto, no momento em que o pai abre a
página.

Mesmo princípio do CA_CERT_DER_PATH em mobileconfig.py: dois projetos
irmãos, ligados por um caminho de arquivo conhecido (ajustável por variável
de ambiente quando forem pra máquinas/pastas diferentes na VPS).

Cada consulta feita via DoH (o único jeito que o perfil do iPhone usa,
ver mobileconfig.py) já sabe de qual aparelho veio -- o token vai na própria
URL -- e isso fica gravado no campo `detail` como "device=<token>"
(ver dns_engine/server.py e doh/server.py no projeto proxy_dns_iphone). É
assim que dá pra filtrar o log por aparelho individualmente.
"""
import os
import sqlite3
from pathlib import Path

QUERY_LOG_DB_PATH = os.environ.get(
    "PARENTAL_PROXY_QUERY_LOG_DB_PATH",
    str(Path(r"C:\Users\Micro\Documents\Scorpion\proxy_dns_iphone\data\parental.db")),
)

# Log de DNS (acima) nunca tem o path -- resolucao de DNS nao carrega URL
# nenhuma, so o dominio. O path/query de verdade so existe quando a conexao
# chega a ser inspecionada pelo proxy (VPS2), que grava o proprio log local
# la -- esse arquivo aqui e so as linhas NOVAS dali, sincronizadas por
# scripts/push_query_log.sh (proxy_dns_iphone) porque a VPS1 nao alcanca a
# porta SSH da VPS2 pra puxar direto (mesma limitacao de rede que
# iphone_captured_content.py ja contorna do mesmo jeito).
HTTP_LOG_DB_PATH = os.environ.get(
    "PARENTAL_PROXY_HTTP_LOG_DB_PATH",
    str(Path(r"C:\Users\Micro\Documents\Scorpion\proxy_dns_iphone\data\query_log_vps2.db")),
)


def query_log_available() -> bool:
    return Path(QUERY_LOG_DB_PATH).exists()


def _fetch_http_log_rows(domain_like: str = None, limit: int = 500) -> list[dict]:
    """Linhas do log de trafego real (com path/query completo), sincronizadas
    da VPS2. Nao da pra saber de qual aparelho veio (identificacao por
    device_token so funciona de verdade no nivel de DNS -- ver limitacao de
    IPv6 ja conhecida), entao so entra na lista "todos os aparelhos" sem
    filtro de dono ativo -- ver fetch_all_query_log."""
    if not Path(HTTP_LOG_DB_PATH).exists():
        return []

    sql = "SELECT ts, domain, path, qtype, decision, response_ms FROM query_log"
    params = []
    if domain_like:
        sql += " WHERE domain LIKE ?"
        params.append(f"%{domain_like}%")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)

    uri = f"file:{Path(HTTP_LOG_DB_PATH).as_posix()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return []

    result = []
    for r in rows:
        row = dict(r)
        row["device_token"] = None
        result.append(row)
    return result


def fetch_query_log(token: str, domain_like: str = None, limit: int = 500) -> list[dict]:
    """Consultas DNS/HTTP feitas por este iPhone (identificado pelo token --
    o mesmo device_identifier do ChildDevice), mais recentes primeiro. Só
    enxerga domínio + caminho + decisão (liberado/bloqueado/inspecionado),
    nunca conteúdo de página -- ver dns_engine/server.py e proxy/tls_proxy.py
    no projeto proxy_dns_iphone."""
    if not query_log_available():
        return []

    sql = (
        "SELECT ts, domain, path, qtype, decision, response_ms "
        "FROM query_log WHERE (detail = ? OR detail LIKE ?)"
    )
    params = [f"device={token}", f"device={token} %"]
    if domain_like:
        sql += " AND domain LIKE ?"
        params.append(f"%{domain_like}%")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)

    uri = f"file:{Path(QUERY_LOG_DB_PATH).as_posix()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return []
    return [dict(r) for r in rows]


def fetch_all_query_log(domain_like: str = None, device_tokens: list[str] = None, limit: int = 500) -> list[dict]:
    """Igual a fetch_query_log, só que de TODOS os aparelhos juntos (ou só
    de alguns, se device_tokens for passado) -- consultas com
    "device=<token>" identificado no campo detail (a grande maioria via
    DoH). Cada linha já sai com o token extraído em "device_token" pra quem
    chamar resolver o nome do aparelho."""
    if not query_log_available():
        return []

    sql = "SELECT ts, domain, path, qtype, decision, response_ms, detail FROM query_log WHERE detail LIKE 'device=%'"
    params = []
    if domain_like:
        sql += " AND domain LIKE ?"
        params.append(f"%{domain_like}%")
    if device_tokens:
        placeholders = " OR ".join(["detail = ? OR detail LIKE ?"] * len(device_tokens))
        sql += f" AND ({placeholders})"
        for token in device_tokens:
            params.append(f"device={token}")
            params.append(f"device={token} %")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)

    uri = f"file:{Path(QUERY_LOG_DB_PATH).as_posix()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return []

    result = []
    for r in rows:
        row = dict(r)
        detail = row.pop("detail") or ""
        token = None
        for part in detail.split():
            if part.startswith("device="):
                token = part[len("device="):]
                break
        row["device_token"] = token
        result.append(row)

    # So mistura o log de trafego real (com path) quando ninguem pediu pra
    # filtrar por aparelho especifico -- essas linhas nao tem dono conhecido,
    # entao misturar num filtro "so o Antonio" mostraria trafego que pode nem
    # ser dele.
    if not device_tokens:
        result.extend(_fetch_http_log_rows(domain_like=domain_like, limit=limit))
        result.sort(key=lambda row: row["ts"], reverse=True)
        result = result[:limit]
    return result
