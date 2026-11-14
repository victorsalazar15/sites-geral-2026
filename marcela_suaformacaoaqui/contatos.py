"""
Fonte de contato (especialista) do site marcela.suaformacaoaqui.com.

Duas fontes selecionaveis no painel administrativo:

  - "fixo"  -> nao mexe em nada. O contato continua sendo o que ja esta
               escrito no proprio template (comportamento original do site).

  - "banco" -> puxa os contatos da tabela `diretor_contatos`, o mesmo lugar
               de onde suaformacaoaqui.com puxa os especialistas, e faz
               rodizio (round-robin) entre os que estao ativos.

Regra do rodizio:
  cada visitante NOVO recebe o proximo especialista da fila, em ordem de id,
  dando a volta ao chegar no fim. O visitante fica vinculado ao especialista
  que recebeu (por sessao do navegador e por IP), entao quem volta ao site cai
  sempre no mesmo atendente ate o vinculo expirar - assim a mesma pessoa nao e
  jogada para dois atendentes diferentes e nao da confusao no atendimento.

O que e trocado na pagina quando a fonte e "banco":
  - links wa.me / api.whatsapp.com (phone=) / t.me
  - o telefone escrito como TEXTO visivel, ex: "(61) 98155-4475"
  - o "@usuario" do Telegram escrito como TEXTO visivel
  - o primeiro nome que aparece na pagina (ver NOME_FIXO_NA_PAGINA)
"""

import io
import os
import re
import sqlite3

import pymysql

# Mesmo banco/credenciais usados por suaformacaoaqui.com (app_server.py).
CONTATOS_DB_CONFIG = {
    "host": "localhost",
    "user": "victor",
    "password": "Scorpion@247866",
    "database": "comprardiploma_registros",
}

# Tabela de vinculo IP -> especialista exclusiva deste site.
# Fica separada de `diretor_ip_especialistas` de proposito, para o rodizio
# daqui nao mexer no rodizio do suaformacaoaqui.com. Se um dia voce quiser que
# os dois sites compartilhem a mesma fila e o mesmo vinculo por visitante,
# basta trocar o valor abaixo para "diretor_ip_especialistas".
IP_BIND_TABLE = "marcela_ip_especialistas"

# Ponteiro da fila: guarda qual foi o ultimo especialista entregue a um
# visitante NOVO. Fica separado da tabela de vinculos de proposito - assim
# quem volta ao site apenas revalida o proprio vinculo e nao empurra a fila.
RR_CURSOR_TABLE = "marcela_rr_cursor"

# Por quantos dias o vinculo IP -> especialista continua valendo.
BIND_TTL_DAYS = 30

# Nome que esta escrito fixo na pagina e deve virar o primeiro nome do
# especialista sorteado. So troca a palavra inteira: "Marceladiplomas" e
# "marcela.suaformacaoaqui.com" nao sao afetados.
NOME_FIXO_NA_PAGINA = "Marcela"

CONTATO_SOURCES = ("fixo", "banco")
DEFAULT_CONTATO_SOURCE = "fixo"

LOCK_NAME = "rr_especialista_marcela"

SETTINGS_KEY = "contato_source"


# ---------------------------------------------------------------------------
# Chave liga/desliga (guardada na tabela `settings` do logs.db, junto do modo)
# ---------------------------------------------------------------------------
def get_contato_source(db_path):
    try:
        conn = sqlite3.connect(db_path)
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (SETTINGS_KEY,)
        ).fetchone()
        conn.close()
    except Exception:
        return DEFAULT_CONTATO_SOURCE
    if row and row[0] in CONTATO_SOURCES:
        return row[0]
    return DEFAULT_CONTATO_SOURCE


def set_contato_source(db_path, source):
    if source not in CONTATO_SOURCES:
        return
    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (SETTINGS_KEY, source),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Banco de contatos
# ---------------------------------------------------------------------------
def _connect():
    return pymysql.connect(
        **CONTATOS_DB_CONFIG,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=3,
    )


def _ensure_bind_table(cur):
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {IP_BIND_TABLE} (
            id INT(11) NOT NULL AUTO_INCREMENT,
            ip VARCHAR(45) DEFAULT NULL,
            especialista_id INT(11) DEFAULT NULL,
            criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            UNIQUE KEY uniq_ip (ip),
            KEY idx_criado_em (criado_em)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """
    )
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {RR_CURSOR_TABLE} (
            id TINYINT NOT NULL,
            ultimo_id INT(11) DEFAULT NULL,
            atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """
    )


def _por_id(cur, esp_id):
    cur.execute(
        """
        SELECT id, nome, foto, whatsapp, telegram, email
        FROM diretor_contatos
        WHERE id = %s AND inativado = 0
        LIMIT 1
        """,
        (esp_id,),
    )
    return cur.fetchone()


def _vincular(cur, ip, esp_id):
    if not ip:
        return
    cur.execute(f"DELETE FROM {IP_BIND_TABLE} WHERE ip = %s", (ip,))
    cur.execute(
        f"INSERT INTO {IP_BIND_TABLE} (ip, especialista_id) VALUES (%s, %s)",
        (ip, esp_id),
    )


def listar_ativos():
    """Retorna os especialistas ativos (usado pelo painel, so para conferencia)."""
    try:
        db = _connect()
        try:
            with db.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, nome, whatsapp, telegram, email
                    FROM diretor_contatos
                    WHERE inativado = 0
                    ORDER BY id ASC
                    """
                )
                return cur.fetchall() or []
        finally:
            db.close()
    except Exception:
        return []


def escolher_especialista(ip, esp_id_sessao=None):
    """
    Devolve o especialista deste visitante (dict) ou None se nao der.

    Ordem de decisao:
      1. especialista ja guardado na sessao do navegador;
      2. especialista ja vinculado ao IP;
      3. proximo da fila (round-robin global) e grava o vinculo.
    """
    db = None
    try:
        db = _connect()
        with db.cursor() as cur:
            _ensure_bind_table(cur)

            # 1. Ja tem especialista na sessao deste navegador
            if esp_id_sessao:
                info = _por_id(cur, esp_id_sessao)
                if info:
                    _vincular(cur, ip, info["id"])
                    db.commit()
                    return info

            # 2. Ja tem especialista vinculado a este IP
            if ip:
                cur.execute(
                    f"""
                    SELECT c.id, c.nome, c.foto, c.whatsapp, c.telegram, c.email
                    FROM {IP_BIND_TABLE} e
                    JOIN diretor_contatos c ON c.id = e.especialista_id
                    WHERE e.ip = %s AND c.inativado = 0
                    LIMIT 1
                    """,
                    (ip,),
                )
                row = cur.fetchone()
                if row:
                    return row

            # Limpa vinculos antigos
            cur.execute(
                f"DELETE FROM {IP_BIND_TABLE} "
                f"WHERE criado_em < NOW() - INTERVAL {int(BIND_TTL_DAYS)} DAY"
            )

            # 3. Fila de ativos, em ordem de id
            cur.execute(
                "SELECT id FROM diretor_contatos WHERE inativado = 0 ORDER BY id ASC"
            )
            ativos = [r["id"] for r in cur.fetchall()]
            if not ativos:
                db.commit()
                return None

            cur.execute("SELECT GET_LOCK(%s, 5)", (LOCK_NAME,))
            got = cur.fetchone()
            tem_lock = bool(got and list(got.values())[0] == 1)

            try:
                # Ponteiro da fila: o proximo e sempre o seguinte ao ultimo que
                # foi entregue a um visitante novo. Da a volta no fim da lista.
                cur.execute(
                    f"SELECT ultimo_id FROM {RR_CURSOR_TABLE} WHERE id = 1"
                )
                row = cur.fetchone()
                ultimo = row.get("ultimo_id") if row else None

                if ultimo in ativos:
                    next_idx = (ativos.index(ultimo) + 1) % len(ativos)
                else:
                    next_idx = 0

                esp_id = ativos[next_idx]
                _vincular(cur, ip, esp_id)
                cur.execute(
                    f"""
                    INSERT INTO {RR_CURSOR_TABLE} (id, ultimo_id) VALUES (1, %s)
                    ON DUPLICATE KEY UPDATE ultimo_id = VALUES(ultimo_id)
                    """,
                    (esp_id,),
                )
                db.commit()
            finally:
                if tem_lock:
                    cur.execute("SELECT RELEASE_LOCK(%s)", (LOCK_NAME,))

            return _por_id(cur, esp_id)

    except Exception as e:
        if db:
            try:
                db.rollback()
            except Exception:
                pass
        print("ERRO AO ESCOLHER ESPECIALISTA:", e)
        return None
    finally:
        if db:
            try:
                db.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Aplicacao do contato na pagina
# ---------------------------------------------------------------------------
# Links
_RE_WA_ME = re.compile(r"(wa\.me/)\+?(\d{8,20})")
_RE_WA_PHONE = re.compile(r"(phone=)%2B?\+?(\d{8,20})", re.IGNORECASE)
_RE_TG = re.compile(r"(t\.me/)([A-Za-z0-9_]{4,64})")

# Texto visivel: "@usuario" de Telegram - nao regra CSS, nao parte de e-mail.
_RE_ARROBA = re.compile(r"(?<![\w.\-])@([A-Za-z0-9_]{4,64})\b")
_CSS_AT = {
    "media", "keyframes", "import", "font", "supports", "charset",
    "namespace", "page", "layer", "container", "property", "scope", "starting",
}

# Texto visivel: telefone escrito na tela, tipo "(61) 98155-4475".
_RE_TELEFONE = re.compile(r"\+?\s*\(?\d{2,3}\)?[\s\-\.]?\d{4,5}[\s\-\.]?\d{4}")

# Nome fixo, so como palavra inteira e nunca seguido de dominio.
_RE_NOME_FIXO = re.compile(
    r"\b" + re.escape(NOME_FIXO_NA_PAGINA) + r"\b(?!\s*\.\s*[A-Za-z])"
)

TEMPLATE_HUMANO = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "templates", "human.html"
)

_cache_fixos = {}


def so_digitos(valor):
    return re.sub(r"\D", "", valor or "")


def usuario_telegram(valor):
    """Aceita '@fulano', 'fulano' ou 'https://t.me/fulano' e devolve 'fulano'."""
    v = (valor or "").strip()
    if not v:
        return ""
    v = re.sub(r"^https?://(?:t\.me|telegram\.me)/", "", v, flags=re.IGNORECASE)
    return v.lstrip("@").strip("/")


def primeiro_nome(valor):
    v = (valor or "").strip()
    return v.split()[0] if v else ""


def contatos_fixos(caminho=TEMPLATE_HUMANO):
    """
    Descobre o que esta escrito fixo no template como TEXTO visivel: o telefone
    e o @usuario que aparecem na tela, fora dos links.

    Fica em cache e so e refeito se o arquivo do template mudar, entao nao pesa
    a cada visita.
    """
    vazio = {"telefones": [], "arrobas": []}
    try:
        mtime = os.path.getmtime(caminho)
    except OSError:
        return vazio

    if _cache_fixos.get("mtime") == mtime:
        return _cache_fixos["dados"]

    try:
        with io.open(caminho, encoding="utf-8") as f:
            html = f.read()
    except OSError:
        return vazio

    # O que esta dentro de link ja tem regex propria; aqui procuramos o resto.
    texto = _RE_WA_ME.sub("", html)
    texto = _RE_TG.sub("", texto)

    telefones = []
    for achado in _RE_TELEFONE.findall(texto):
        achado = achado.strip()
        if len(so_digitos(achado)) >= 10 and achado not in telefones:
            telefones.append(achado)

    arrobas = []
    for u in _RE_ARROBA.findall(texto):
        if u.lower() in _CSS_AT or u in arrobas:
            continue
        arrobas.append(u)

    dados = {"telefones": telefones, "arrobas": arrobas}
    _cache_fixos["mtime"] = mtime
    _cache_fixos["dados"] = dados
    return dados


def _encaixar_no_formato(molde, numero):
    """
    Escreve o numero novo com a mesma pontuacao do antigo:
      "(61) 98155-4475" + 5561981551385  ->  "(61) 98155-1385"
    Devolve None se os formatos nao baterem, para nao gerar numero torto.
    """
    novo = so_digitos(numero)
    antigo = so_digitos(molde)
    if not novo or not antigo:
        return None
    if len(novo) > len(antigo) and novo.startswith("55"):
        novo = novo[2:]
    if len(novo) != len(antigo):
        return None

    saida = []
    i = 0
    for ch in molde:
        if ch.isdigit():
            saida.append(novo[i])
            i += 1
        else:
            saida.append(ch)
    return "".join(saida)


def aplicar_contato(html, esp):
    """
    Troca os contatos da pagina pelos do especialista escolhido: nos links
    (wa.me, phone=, t.me), no texto visivel (telefone formatado e @usuario) e
    no nome que aparece escrito na pagina.

    Trabalha em cima do HTML ja renderizado, entao nao exige alteracao no
    template. Se o especialista nao tiver o dado, ou se nada casar, a pagina
    volta intacta.
    """
    if not esp:
        return html

    fixos = contatos_fixos()

    wa = so_digitos(esp.get("whatsapp"))
    if wa:
        html = _RE_WA_ME.sub(lambda m: m.group(1) + wa, html)
        html = _RE_WA_PHONE.sub(lambda m: m.group(1) + wa, html)
        for visivel in fixos["telefones"]:
            novo = _encaixar_no_formato(visivel, wa)
            if novo and novo != visivel:
                html = html.replace(visivel, novo)

    tg = usuario_telegram(esp.get("telegram"))
    if tg:
        html = _RE_TG.sub(lambda m: m.group(1) + tg, html)
        antigos = [a for a in fixos["arrobas"] if a != tg]
        if antigos:
            html = _RE_ARROBA.sub(
                lambda m: "@" + tg if m.group(1) in antigos else m.group(0),
                html,
            )

    nome = primeiro_nome(esp.get("nome"))
    if nome and nome != NOME_FIXO_NA_PAGINA:
        html = _RE_NOME_FIXO.sub(nome, html)

    return html
