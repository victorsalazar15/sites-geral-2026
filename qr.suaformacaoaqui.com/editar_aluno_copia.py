# routes/diplomas.py
from __future__ import annotations

import os, io, shutil, subprocess, time, base64
from urllib.parse import urlencode
from flask import (
    Blueprint, render_template, request, jsonify, url_for,
    send_from_directory, send_file
)
from db import conectar

# ======================== Configs ============================================
# (mantida) domínio público do app do aluno (não usado no QR agora)
ALUNO_PUBLIC = os.environ.get("ALUNO_PUBLIC", "https://aluno.suaformacao.com")

# Base padrão de fallback (caso BD não tenha)
RESULT_BASE_DEFAULT = os.environ.get(
    "RESULT_BASE_DEFAULT",
    "https://estacio.br.consultadiploma.digital/registro/public/views/resultado.php?codigo_consulta="
)

# Cache HTTP leve pro PNG do QR
QR_IMG_CACHE_SECONDS = int(os.environ.get("QR_IMG_CACHE_SECONDS", "0"))

# ======================== Paths e constantes =================================
_THIS_DIR   = os.path.dirname(os.path.abspath(__file__))       # .../routes
APP_ROOT    = os.path.dirname(_THIS_DIR)                        # .../editar_aluno
STATIC_DIR  = os.path.join(APP_ROOT, "static")                  # .../static
PDF_DIR     = os.path.join(STATIC_DIR, "pdf", "diplomas")       # .../static/pdf/diplomas
os.makedirs(PDF_DIR, exist_ok=True)

# Diretório/URL pública para PNGs do QR
QR_DISK_DIR   = os.environ.get("QR_DISK_DIR")   or os.path.join(STATIC_DIR, "qrs")
QR_URL_PREFIX = os.environ.get("QR_URL_PREFIX") or "/aluno/static/qrs"
os.makedirs(QR_DISK_DIR, exist_ok=True)

def _safe_name(s: str) -> str:
    import re
    s = (s or "").strip()
    s = re.sub(r"[^A-Za-z0-9_.-]+", "_", s)
    return (s or "qr")[:120]

# Porta local para render do HTML → PDF
APP_PORT = int(os.environ.get("ALUNO_PORT", "5252"))

# ======================== BLUEPRINTS =========================================
diplomas_bp       = Blueprint("diplomas",       __name__, url_prefix="/diplomas")
historicos_bp     = Blueprint("historicos",     __name__, url_prefix="/historicos")
declaracoes_bp    = Blueprint("declaracoes",    __name__, url_prefix="/declaracoes")
diplomas_alias_bp = Blueprint("diplomas_alias", __name__, url_prefix="/aluno/diplomas")
aluno_static_bp   = Blueprint("aluno_static",   __name__, url_prefix="/aluno")

@aluno_static_bp.route("/static/<path:filename>")
def aluno_static(filename: str):
    return send_from_directory(STATIC_DIR, filename)


# Assinaturas (dentro do /static para o Flask servir pelo /aluno/static/…)
SIGN_DIR = os.path.join(STATIC_DIR, "signatures")
os.makedirs(SIGN_DIR, exist_ok=True)

# ======================== Helpers gerais =====================================
def _build_local_view_url(user_id: int, dd_token: str | None) -> str:
    """
    Constrói URL absoluta para a rota pública usando loopback (ignora Apache) e força ?pdf=1.
    Sem token ou autenticação.
    """
    path = url_for("diplomas.public_pdf_view", _external=False)
    qs = {"user_id": user_id, "pdf": "1"}
    if dd_token:
        qs["dd_token"] = dd_token
    return f"http://127.0.0.1:{APP_PORT}{path}?{urlencode(qs)}"

def _public_pdf_abs(filename: str) -> str:
    base = request.url_root.rstrip("/")
    return f"{base}/aluno/static/pdf/diplomas/{filename}"

def _resolve_upload_dir() -> str:
    candidates = [
        os.path.abspath(os.path.join(APP_ROOT, '..', '..', 'public_html', 'public', 'documentos')),
        os.path.abspath(os.path.join(APP_ROOT, 'public', 'documentos')),
        os.path.abspath(os.path.join(os.getcwd(), 'public', 'documentos')),
    ]
    for p in candidates:
        if os.path.isdir(p):
            return p
    os.makedirs(candidates[0], exist_ok=True)
    return candidates[0]

UPLOAD_DIR = _resolve_upload_dir()

def _detect_poppler() -> str | None:
    if os.name == "nt":
        p = os.path.abspath("poppler/24.08.0-0/bin/pdftoppm.exe")
        return p if os.path.isfile(p) else None
    for p in ("/usr/bin/pdftoppm", "/bin/pdftoppm"):
        if os.path.isfile(p):
            return p
    return None

POPPLER_PATH = _detect_poppler()

def _convert_pdf_to_webp_like_upload(filepath: str, numero_registro: str, doc: str):
    """
    Replica a conversão do upload: PDF → PNG(s) (pdftoppm) → WEBP (Pillow) e remove PNGs.
    """
    if not POPPLER_PATH or not os.path.isfile(POPPLER_PATH):
        raise RuntimeError(f"Poppler não encontrado: {POPPLER_PATH or 'None'}")
    from PIL import Image
    output_base = os.path.join(UPLOAD_DIR, f"{numero_registro}_{doc}")
    cmd = f"\"{POPPLER_PATH}\" -png \"{filepath}\" \"{output_base}\""
    proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Erro na conversão PDF → PNG ({doc}): {out.decode(errors='ignore')}\n{err.decode(errors='ignore')}")
    page = 1
    any_image = False
    while True:
        png_path = f"{output_base}-{page}.png"
        webp_path = f"{output_base}_{page}.webp"
        if not os.path.exists(png_path): break
        any_image = True
        with Image.open(png_path) as img:
            img.save(webp_path, "webp", quality=80)
        os.remove(png_path)
        page += 1
    if not any_image:
        raise RuntimeError(f"Nenhuma imagem gerada ({doc})")

def _pos_processar_pdf_like_upload(user_id: int, numero_registro: str, src_pdf: str):
    """
    Pós-processa o PDF gerado: move/copia para UPLOAD_DIR, gera WEBPs e atualiza users.diploma_inativa.
    """
    doc = "diploma"
    ext = "pdf"
    filename = f"{numero_registro}_{doc}.{ext}"
    destino = os.path.join(UPLOAD_DIR, filename)

    # remove versões anteriores
    try:
        for f in os.listdir(UPLOAD_DIR):
            if f.startswith(f"{numero_registro}_{doc}."):
                try: os.remove(os.path.join(UPLOAD_DIR, f))
                except Exception: pass
    except Exception:
        pass

    # move/copia
    if os.path.abspath(src_pdf) != os.path.abspath(destino):
        try:
            shutil.copy2(src_pdf, destino)
        except Exception:
            shutil.move(src_pdf, destino)

    # WEBP
    try:
        if POPPLER_PATH:
            _convert_pdf_to_webp_like_upload(destino, numero_registro, doc)
        else:
            raise RuntimeError("Poppler não detectado")
    except Exception as e:
        print(f"[PDF→WEBP][warn] {e}", flush=True)

    # atualiza banco
    try:
        conn = conectar(); cur = conn.cursor()
        cur.execute("UPDATE users SET diploma = NULL WHERE id = %s", (user_id,))
        cur.execute("UPDATE users SET diploma_inativa = %s WHERE id = %s", (filename, user_id))
        conn.commit(); cur.close(); conn.close()
        print(f"[UPLOAD][ok] Atualizado diploma_inativa = {filename}", flush=True)
    except Exception as e:
        print(f"[UPLOAD][db][erro] {e}", flush=True)

# ======================== HTML → PDF =========================================
from shutil import which as _which_bin

def _which(candidates) -> str | None:
    if "CHROME_BIN" in os.environ:
        p = os.environ.get("CHROME_BIN")
        if p and os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    for c in candidates:
        p = _which_bin(c)
        if p:
            return p
    return None

def _run(cmd: list[str]) -> tuple[int, str, str]:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()

def _render_html_to_pdf(url: str, out_pdf: str):
    os.makedirs(os.path.dirname(out_pdf), exist_ok=True)

    def _valid_exe(p: str | None) -> bool:
        return bool(p) and os.path.isfile(p) and os.access(p, os.X_OK)

    # 1) Chrome/Chromium headless
    chrome_candidates = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"]
    chrome = _which(chrome_candidates)
    if not chrome:
        for p in ("/bin/chromium-browser", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/opt/google/chrome/google-chrome"):
            if _valid_exe(p):
                chrome = p
                break
    if chrome:
        stamp = f"{int(time.time())}-{os.getpid()}"
        user_data = f"/tmp/chrome-aluno-{stamp}"
        crash_dir  = f"/tmp/chrome-crash-{stamp}"
        os.makedirs(user_data, exist_ok=True)
        os.makedirs(crash_dir,  exist_ok=True)
        cmd = [
            chrome,
            "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage",
            "--no-first-run", "--hide-scrollbars", "--print-to-pdf-no-header",
            f"--user-data-dir={user_data}", f"--crash-dumps-dir={crash_dir}",
            "--virtual-time-budget=20000",
            f"--print-to-pdf={out_pdf}",
            url,
        ]
        print(f"[PDF] chrome_bin={chrome}\n[PDF] {url} -> {out_pdf}", flush=True)
        try:
            rc, so, se = _run(cmd)
        except FileNotFoundError as e:
            rc, so, se = (127, "", str(e))
        print(f"[PDF][chrome] rc={rc}\nstdout:\n{so}\nstderr:\n{se}", flush=True)
        try:
            if os.path.isfile(out_pdf) and os.path.getsize(out_pdf) > 0:
                return
            tmp = out_pdf + ".tmp"
            if os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
                os.replace(tmp, out_pdf)
                return
        finally:
            shutil.rmtree(user_data, ignore_errors=True)
            shutil.rmtree(crash_dir,  ignore_errors=True)

    # 2) wkhtmltopdf
    wk = _which(["wkhtmltopdf"])
    if not wk:
        for p in ("/usr/bin/wkhtmltopdf", "/bin/wkhtmltopdf"):
            if _valid_exe(p):
                wk = p
                break
    if wk:
        cmd = [
            wk, "--enable-local-file-access", "--print-media-type", "--dpi", "300",
            "--page-size", "A4", "--orientation", "Landscape",
            "--margin-top", "0", "--margin-right", "0", "--margin-bottom", "0", "--margin-left", "0",
            "--javascript-delay", "4000",
            url, out_pdf,
        ]
        print(f"[PDF][wkhtml] {cmd}", flush=True)
        rc, so, se = _run(cmd)
        print(f"[PDF][wkhtml] rc={rc}\nstdout:\n{so}\nstderr:\n{se}", flush=True)
        if rc == 0 and os.path.isfile(out_pdf) and os.path.getsize(out_pdf) > 0:
            return

    raise RuntimeError("Não encontrei motor HTML→PDF (chromium/chrome ou wkhtmltopdf) ou a renderização falhou.")

# ======================== SQL / HELPERS (BD) =================================
DDL_DIPLOMAS = """
CREATE TABLE IF NOT EXISTS diplomas (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  front_html MEDIUMTEXT NULL,
  back_html  MEDIUMTEXT NULL,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_cert_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# Tabela com a URL base padrão (uma linha, id=1)
DDL_ESTACIO_DEFAULTS = """
CREATE TABLE IF NOT EXISTS estacio_url_defaults (
  id TINYINT NOT NULL PRIMARY KEY,
  url_base VARCHAR(512) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

def _ensure_table():
    conn = conectar(); cur = conn.cursor()
    cur.execute(DDL_DIPLOMAS)
    conn.commit(); cur.close(); conn.close()

def _ensure_estacio_defaults_table():
    conn = conectar(); cur = conn.cursor()
    cur.execute(DDL_ESTACIO_DEFAULTS)
    cur.execute("INSERT IGNORE INTO estacio_url_defaults (id, url_base) VALUES (1, %s)", (RESULT_BASE_DEFAULT,))
    conn.commit(); cur.close(); conn.close()

def _ensure_qr_columns():
    """
    Garante colunas necessárias no users (inclui site_estacio).
    """
    conn = conectar(); cur = conn.cursor()

    def has_col(cname: str) -> bool:
        cur.execute("SHOW COLUMNS FROM users LIKE %s", (cname,))
        return cur.fetchone() is not None

    try:
        if not has_col("qr_validation_url"):
            cur.execute("ALTER TABLE users ADD COLUMN qr_validation_url TEXT NULL")
    except Exception: pass
    try:
        if not has_col("qr_png"):
            cur.execute("ALTER TABLE users ADD COLUMN qr_png LONGBLOB NULL")
    except Exception: pass
    try:
        if not has_col("qr_png_mime"):
            cur.execute("ALTER TABLE users ADD COLUMN qr_png_mime VARCHAR(32) NULL DEFAULT 'image/png'")
    except Exception: pass
    try:
        if not has_col("qr_png_updated_at"):
            cur.execute("ALTER TABLE users ADD COLUMN qr_png_updated_at DATETIME NULL")
    except Exception: pass
    try:
        if not has_col("site_estacio"):
            cur.execute("ALTER TABLE users ADD COLUMN site_estacio VARCHAR(512) NULL")
    except Exception: pass

    try:
        if not has_col("assinatura_formando"):
            cur.execute("ALTER TABLE users ADD COLUMN assinatura_formando VARCHAR(255) NULL")
    except Exception: pass

    conn.commit(); cur.close(); conn.close()
    _ensure_estacio_defaults_table()

def _get_default_estacio_url() -> str:
    try:
        _ensure_estacio_defaults_table()
        conn = conectar(); cur = conn.cursor()
        cur.execute("SELECT url_base FROM estacio_url_defaults WHERE id=1")
        row = cur.fetchone(); cur.close(); conn.close()
        if row and row[0]:
            return row[0].strip()
    except Exception as e:
        print(f"[ESTACIO][default][warn] {e}", flush=True)
    return RESULT_BASE_DEFAULT

def _set_default_estacio_url(new_url: str):
    _ensure_estacio_defaults_table()
    conn = conectar(); cur = conn.cursor()
    cur.execute("""
        INSERT INTO estacio_url_defaults (id, url_base)
        VALUES (1, %s)
        ON DUPLICATE KEY UPDATE url_base=VALUES(url_base)
    """, (new_url.strip(),))
    conn.commit(); cur.close(); conn.close()

def _fetch_user_bundle(user_id: int):
    """
    Carrega users + user_details e monta ctx usado pelas views/API.
    """
    conn = conectar(); cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM users WHERE id = %s LIMIT 1", (user_id,))
    u = cur.fetchone()

    cur.execute("SELECT * FROM user_details WHERE user_id = %s LIMIT 1", (user_id,))
    d = cur.fetchone() or {}

    sigla_uf = ""
    if d.get("estado"):
        cur.execute("SELECT sigla FROM estados_brasil WHERE id = %s LIMIT 1", (d["estado"],))
        e = cur.fetchone()
        sigla_uf = (e or {}).get("sigla", "") or ""

    cur.close(); conn.close()

    if not u:
        return None

    def s(v): return "" if v is None else str(v)

    ctx = {
        "id":                       u.get("id"),
        "nome":                     s(u.get("nome")),
        "cpf":                      s(u.get("cpf")),
        "rg":                       s(u.get("rg")),
        "sexo":                     s(u.get("sexo")),
        "data_nascimento":          s(u.get("data_nascimento")),

        "curso_superior":           s(u.get("curso_superior")),
        "modalidade_curso":         s(u.get("modalidade_curso")),
        "grau_conferido":           s(u.get("grau_conferido")),
        "tipo_curso":               s(u.get("tipo_curso")),
        "carga_horaria":            s(u.get("carga_horaria") or "—"),
        "instituicao":              s(u.get("instituicao")),
        "endereco_universidade":    s(u.get("endereco_universidade")),
        "reconhecimento_mec":       s(u.get("reconhecimento_mec")),
        "ies_codigo_mec":           s(u.get("ies_codigo_mec")),
        "ies_cnpj":                 s(u.get("ies_cnpj")),
        "reitor":                   s(u.get("reitor")),

        "data_colacao":             s(u.get("data_colacao")),
        "data_registro_diploma":    s(u.get("data_registro_diploma")),
        "data_aprovacao":           s(u.get("data_aprovacao")),
        "data_pagamento":           s(u.get("data_pagamento")),
        "data_criacao":             s(u.get("data_criacao")),
        "status_diploma":           s(u.get("status_diploma")),

        "livro_registro":           s(u.get("livro_registro")),
        "folha_diploma":            s(u.get("folha_diploma")),
        "sequencia_diploma":        s(u.get("sequencia_diploma")),
        "processo_diploma":         s(u.get("processo_diploma")),
        "numero_registro":          s(u.get("numero_registro")),
        "numero_registro_inativo":  s(u.get("numero_registro_inativo")),

        "diploma_id":               s(u.get("diploma_id")),
        "codigo_consulta":          s(u.get("codigo_consulta")),
        "codigo_consulta_inativo":  s(u.get("codigo_consulta_inativo")),
        "codigo_curso_emec":        s(u.get("codigo_curso_emec")),
        "codigo_municipio":         s(u.get("codigo_municipio")),

        "responsavel_nome":         s(u.get("responsavel_nome")),
        "responsavel_cpf":          s(u.get("responsavel_cpf")),

        "nacionalidade":            s(u.get("nacionalidade")),
        "naturalidade":             s(u.get("naturalidade")),

        "diploma":                  s(u.get("diploma")),
        "diploma_inativa":          s(u.get("diploma_inativa")),
        "historico":                s(u.get("historico")),
        "historico_inativa":        s(u.get("historico_inativa")),
        "declaracao_conclusao":     s(u.get("declaracao_conclusao")),
        "declaracao_conclusao_inativa": s(u.get("declaracao_conclusao_inativa")),
        "certidao_colacao":         s(u.get("certidao_colacao")),
        "certidao_colacao_inativa": s(u.get("certidao_colacao_inativa")),
        "diploma_xml":              s(u.get("diploma_xml")),

        "cidade_conclusao_superior": s(d.get("cidade_conclusao_superior")),
        "estado_sigla":              sigla_uf,
        "orgao_expedidor":          s(d.get("orgao_expedidor")),
        "data_conclusao_superior":      s(d.get("data_conclusao_superior")),

        # override da base Estácio
        "site_estacio":             s(u.get("site_estacio")),
    }
    
    # ===== Assinatura do formando =====
    ctx["assinatura_formando"] = s(u.get("assinatura_formando"))
    try:
        sig = (ctx["assinatura_formando"] or "").strip()
        if sig:
            # Se já for URL absoluta ou caminho absoluto, usa direto
            if sig.startswith("http://") or sig.startswith("https://") or sig.startswith("/"):
                ctx["assin_diplomado_img"] = sig
            else:
                # É um filename salvo em /static/signatures
                fpath = os.path.join(SIGN_DIR, sig)
                if os.path.isfile(fpath):
                    mtime = int(os.path.getmtime(fpath))
                    ctx["assin_diplomado_img"] = f"/aluno/static/signatures/{sig}?v={mtime}"
                else:
                    ctx["assin_diplomado_img"] = ""
        else:
            ctx["assin_diplomado_img"] = ""
    except Exception:
        ctx["assin_diplomado_img"] = ""

    # flags/bytes do QR (se existirem)
    try:
        conn = conectar(); cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT qr_validation_url, qr_png, qr_png_mime, qr_png_updated_at
              FROM users WHERE id=%s
        """, (u["id"],))
        row = cur.fetchone() or {}
        cur.close(); conn.close()
        ctx["qr_validation_url"] = (row.get("qr_validation_url") or "").strip()
        ctx["_qr_png_present"]   = 1 if row.get("qr_png") else 0
        ctx["_qr_png_mime"]      = row.get("qr_png_mime") or "image/png"
        ctx["_qr_png_updated_at"]= str(row.get("qr_png_updated_at") or "")
    except Exception:
        ctx["qr_validation_url"] = ""
        ctx["_qr_png_present"]   = 0
        ctx["_qr_png_mime"]      = "image/png"
        ctx["_qr_png_updated_at"]= ""

    return {"user": u, "details": d, "ctx": ctx}

# ======================== QR helpers =========================================
def _compose_result_url(base: str, codigo: str) -> str:
    """
    Monta URL final de resultado respeitando:
      - base com placeholder {codigo}
      - base já contendo 'codigo_consulta=' (substitui/concatena)
      - caso não tenha o param, adiciona ?codigo_consulta=
    """
    b = (base or "").strip() or RESULT_BASE_DEFAULT
    if not codigo:
        return b
    # placeholder {codigo}
    if "{codigo}" in b:
        return b.replace("{codigo}", codigo)

    import re
    # já contém o parâmetro
    if "codigo_consulta=" in b:
        # termina com '='? -> concatena
        if re.search(r"codigo_consulta=$", b):
            return b + codigo
        # substitui valor existente
        return re.sub(r"(codigo_consulta=)[^&#]*", r"\1" + codigo, b)

    sep = "&" if "?" in b else "?"
    return f"{b}{sep}codigo_consulta={codigo}"

def _qr_target_from_ctx(ctx: dict) -> str | None:
    """
    Usa codigo_consulta (ou inativo como fallback) + base (users.site_estacio ou padrão).
    """
    codigo = (ctx.get("codigo_consulta") or ctx.get("codigo_consulta_inativo") or "").strip()
    if not codigo:
        return None
    base_user = (ctx.get("site_estacio") or "").strip() or _get_default_estacio_url()
    return _compose_result_url(base_user, codigo)

def _gen_qr_png_locally(target: str) -> bytes | None:
    try:
        import qrcode
        from qrcode.image.pil import PilImage
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=2,
        )
        qr.add_data(target)
        qr.make(fit=True)
        img: PilImage = qr.make_image(fill_color="black", back_color="white")
        bio = io.BytesIO()
        img.save(bio, format="PNG", optimize=True)
        return bio.getvalue()
    except Exception as e:
        print(f"[QR][local][erro] {e}", flush=True)
        return None

def _local_qr_filename(numero_registro: str, codigo: str, user_id: int) -> str:
    if numero_registro:
        return f"qr_{_safe_name(numero_registro)}.png"
    if codigo:
        return f"qr_{_safe_name(codigo)}.png"
    return f"qr_user_{user_id}.png"

def _persist_qr_to_db(user_id: int, target: str, png_bytes: bytes):
    conn = conectar(); cur = conn.cursor()
    cur.execute("""
        UPDATE users
           SET qr_validation_url=%s,
               qr_png=%s,
               qr_png_mime='image/png',
               qr_png_updated_at=NOW()
         WHERE id=%s
    """, (target, png_bytes, user_id))
    conn.commit(); cur.close(); conn.close()

def _save_png_to_disk(fname: str, png_bytes: bytes) -> str:
    path = os.path.join(QR_DISK_DIR, fname)
    with open(path, "wb") as f:
        f.write(png_bytes)
    mtime = int(os.path.getmtime(path))
    return f"{QR_URL_PREFIX}/{fname}?v={mtime}"

def _load_qr_from_db(user_id: int) -> tuple[bytes | None, str]:
    conn = conectar(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT qr_png, COALESCE(qr_png_mime,'image/png') AS mime FROM users WHERE id=%s", (user_id,))
    row = cur.fetchone() or {}
    cur.close(); conn.close()
    return (row.get("qr_png"), row.get("mime") or "image/png")

def _ensure_user_estacio_base(user_id: int, ctx: dict) -> str:
    """
    Se users.site_estacio estiver vazio, grava o padrão da tabela e devolve-o.
    """
    base = (ctx.get("site_estacio") or "").strip()
    if base:
        return base
    base_default = _get_default_estacio_url()
    try:
        conn = conectar(); cur = conn.cursor()
        cur.execute("UPDATE users SET site_estacio=%s WHERE id=%s", (base_default, user_id))
        conn.commit(); cur.close(); conn.close()
        ctx["site_estacio"] = base_default
    except Exception as e:
        print(f"[QR][site_estacio][warn] {e}", flush=True)
    return ctx.get("site_estacio") or base_default


# Atualizar QR code =========================================================
def _ensure_qr_persisted(ctx: dict) -> tuple[str | None, str | None]:
    """
    Garante que o QR esteja consistente com a URL alvo atual.
    Se a URL alvo mudou (em relação a users.qr_validation_url) REGENERA o PNG,
    atualiza DB e salva em disco. Retorna (url_png_local, target_url).
    """
    _ensure_qr_columns()

    user_id = int(ctx.get("id") or 0)
    if not user_id:
        return (None, None)

    # Carrega dados necessários do usuário
    try:
        conn = conectar(); cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT
                COALESCE(qr_enabled,1) AS qr_enabled,
                TRIM(COALESCE(numero_registro,''))                         AS numero_registro,
                TRIM(COALESCE(codigo_consulta, codigo_consulta_inativo,'')) AS codigo,
                TRIM(COALESCE(site_estacio,''))                            AS site_estacio,
                TRIM(COALESCE(qr_validation_url,''))                       AS qr_validation_url,
                qr_png                                                     AS qr_png
            FROM users WHERE id=%s
        """, (user_id,))
        row = cur.fetchone() or {}
        cur.close(); conn.close()
    except Exception as e:
        print(f"[QR][db] erro ao buscar usuário: {e}", flush=True)
        return (None, None)

    if int(row.get("qr_enabled") or 1) != 1:
        return (None, None)

    # Código a ser usado (ativo ou inativo)
    codigo = (row.get("codigo") or
              (ctx.get("codigo_consulta") or ctx.get("codigo_consulta_inativo") or "")).strip()
    if not codigo:
        return (None, None)

    # Base por usuário > ctx > padrão da tabela
    base = (row.get("site_estacio") or ctx.get("site_estacio") or _get_default_estacio_url()).strip()
    target = _compose_result_url(base, codigo)

    numero_registro = (row.get("numero_registro") or ctx.get("numero_registro") or "").strip()
    fname = _local_qr_filename(numero_registro, codigo, user_id)
    disk_path = os.path.join(QR_DISK_DIR, fname)

    # Se a URL alvo mudou, precisamos regerar a imagem
    stored_target = (row.get("qr_validation_url") or "").strip()
    need_regen = (stored_target != target)

    def _save_png_bytes(png_bytes: bytes) -> str | None:
        try:
            url_local = _save_png_to_disk(fname, png_bytes)
        except Exception as e:
            print(f"[QR][disk][erro] falha ao salvar png em disco: {e}", flush=True)
            url_local = None
        return url_local

    if need_regen:
        # Remove cache antigo em disco (se houver)
        try:
            if os.path.isfile(disk_path):
                os.remove(disk_path)
        except Exception:
            pass

        # Gera novo PNG com a URL correta
        png = _gen_qr_png_locally(target)
        if not png:
            return (None, None)

        # Persiste no DB (inclui nova qr_validation_url) e salva em disco
        try:
            conn = conectar(); cur = conn.cursor()
            cur.execute("""
                UPDATE users
                   SET qr_validation_url=%s,
                       qr_png=%s,
                       qr_png_mime='image/png',
                       qr_png_updated_at=NOW()
                 WHERE id=%s
            """, (target, png, user_id))
            conn.commit(); cur.close(); conn.close()
        except Exception as e:
            print(f"[QR][db][warn] falha ao atualizar png/url no DB: {e}", flush=True)

        url_local = _save_png_bytes(png)
        return (url_local, target)

    # Se não precisa regerar: garante que temos o arquivo servido
    if os.path.isfile(disk_path) and os.path.getsize(disk_path) > 0:
        # Sincroniza DB se estiver sem bytes
        if row.get("qr_png") is None:
            try:
                with open(disk_path, "rb") as fh:
                    _persist_qr_to_db(user_id, target, fh.read())
            except Exception as e:
                print(f"[QR][sync][warn] falha ao sincronizar DB a partir do disco: {e}", flush=True)
        mtime = int(os.path.getmtime(disk_path))
        return (f"{QR_URL_PREFIX}/{fname}?v={mtime}", target)

    # Não há arquivo em disco; tenta DB → repõe disco
    png_db, _ = _load_qr_from_db(user_id)
    if png_db:
        url_local = _save_png_bytes(png_db)
        # Se por algum motivo qr_validation_url estiver vazio, grava o target atual
        try:
            conn = conectar(); cur = conn.cursor()
            cur.execute("""
                UPDATE users
                   SET qr_validation_url=%s
                 WHERE id=%s AND (qr_validation_url IS NULL OR qr_validation_url='')
            """, (target, user_id))
            conn.commit(); cur.close(); conn.close()
        except Exception:
            pass
        return (url_local, target)

    # Nem disco, nem DB → gerar do zero
    png = _gen_qr_png_locally(target)
    if not png:
        return (None, None)
    try:
        _persist_qr_to_db(user_id, target, png)
    except Exception as e:
        print(f"[QR][db][warn] falha ao salvar png/url no DB: {e}", flush=True)
    url_local = _save_png_bytes(png)
    return (url_local, target)

# ======================== VIEWS ==============================================
@diplomas_bp.get("/view")
def diplomas_view():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return "user_id não informado", 400
    _ensure_table()
    _ensure_qr_columns()
    return render_template("diplomas.html")

# Rota para geração de PDF sem login (totalmente livre)
@diplomas_bp.get("/public_pdf")
def public_pdf_view():
    """
    Rota EXCLUSIVA para geração de PDF sem login.
    """

    # garante que colunas QR existem
    _ensure_qr_columns()

    user_id = request.args.get("user_id", type=int)

    if not user_id:
        return "Parâmetro inválido (user_id obrigatório)", 400

    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        return "Registro não encontrado", 404

    ctx = bundle["ctx"]

    # garante QR antes do render
    try:
        _ensure_qr_persisted(ctx)
    except Exception as e:
        print(f"[QR][warn] {e}", flush=True)

    safe_ctx = {k: v for k, v in ctx.items() if v is not None}

    return render_template(
        "diplomas.html",
        **safe_ctx,
        pdf_mode=True,
        ctx=safe_ctx
    )

@diplomas_bp.get("/api/data")
def diplomas_api_data():
    """
    Devolve ctx + URLs do QR e já garante:
      - users.site_estacio (herda padrão se vazio)
      - png do QR (DB+disco) e url alvo final
    """
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        return jsonify(success=False, message="Usuário/detalhes não encontrados"), 404

    ctx = bundle["ctx"]

    # herda/grava base padrão se necessário
    default_base = _get_default_estacio_url()
    ctx["site_estacio_default"] = default_base
    _ensure_user_estacio_base(user_id, ctx)

    # garante QR e injeta
    local_img_url, target_url = _ensure_qr_persisted(ctx)
    if local_img_url:
        ctx["url_validacao_qr_img_local"] = local_img_url
    if target_url:
        ctx["url_validacao_qr_target"] = target_url

    # data-URI (útil para render headless/PDF)
    try:
        numero_registro = (ctx.get("numero_registro") or "").strip()
        codigo = (ctx.get("codigo_consulta") or ctx.get("codigo_consulta_inativo") or "").strip()
        fname = _local_qr_filename(numero_registro, codigo, int(ctx.get("id") or 0))
        fpath = os.path.join(QR_DISK_DIR, fname)

        png_bytes = None
        if os.path.isfile(fpath) and os.path.getsize(fpath) > 0:
            with open(fpath, "rb") as fh:
                png_bytes = fh.read()
        else:
            png_bytes, _mime = _load_qr_from_db(int(ctx.get("id") or 0))

        if png_bytes:
            ctx["url_validacao_qr_data_uri"] = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
    except Exception as e:
        print(f"[QR][data-uri][warn] {e}", flush=True)

    # Proxy sempre disponível como fallback
    ctx["url_validacao_qr_proxy"] = f"/aluno/diplomas/qr_img/{ctx['id']}.png"

    return jsonify(success=True, data=ctx)

@diplomas_bp.get("/api/html")
def diplomas_api_html_get():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400
    _ensure_table()
    conn = conectar(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT front_html, back_html FROM diplomas WHERE user_id = %s", (user_id,))
    row = cur.fetchone()
    cur.close(); conn.close()
    if not row:
        return jsonify(success=True, front_html="", back_html="")
    return jsonify(success=True, **row)

@diplomas_bp.post("/api/html")
def diplomas_api_html_save():
    """
    Salva HTML (frente/verso). A base Estácio por-usuário é salva por outra rota (set_user_url)
    ou herdada automaticamente em /api/data.
    """
    _ensure_table()
    payload = request.get_json(silent=True) or {}
    user_id   = request.form.get("user_id", type=int) or payload.get("user_id")
    front_html = (request.form.get("front_html") if request.form else None) or payload.get("front_html") or ""
    back_html  = (request.form.get("back_html")  if request.form  else None) or payload.get("back_html")  or ""
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    conn = conectar(); cur = conn.cursor()
    cur.execute("SELECT id FROM diplomas WHERE user_id = %s", (user_id,))
    exists = cur.fetchone()
    if exists:
        cur.execute(
            "UPDATE diplomas SET front_html=%s, back_html=%s, updated_at=NOW() WHERE user_id=%s",
            (front_html, back_html, user_id),
        )
    else:
        cur.execute(
            "INSERT INTO diplomas (user_id, front_html, back_html) VALUES (%s, %s, %s)",
            (user_id, front_html, back_html),
        )
    conn.commit(); cur.close(); conn.close()
    return jsonify(success=True, message="HTML salvo.")

# ======================== Historicos / Declaracoes ===========================
@historicos_bp.get("/view")
def historicos_view():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return "user_id não informado", 400
    return render_template("historicos.html")

@historicos_bp.get("/api/data")
def historicos_api_data():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400
    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        return jsonify(success=False, message="Usuário/detalhes não encontrados"), 404
    return jsonify(success=True, data=bundle["ctx"])

@declaracoes_bp.get("/view")
def declaracoes_view():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return "user_id não informado", 400
    return render_template("declaracoes.html")

@declaracoes_bp.get("/api/data")
def declaracoes_api_data():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400
    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        return jsonify(success=False, message="Usuário/detalhes não encontrados"), 404
    return jsonify(success=True, data=bundle["ctx"])

# ======================== PDF: gerar em static/pdf/diplomas ===================
@diplomas_bp.post("/api/pdf_static")
def diplomas_api_pdf_static():
    """
    Gera PDF completo e pós-processa como no upload. Aceita numero_registro ativo/inativo,
    e cai para 'user_<id>' se não houver.
    """
    payload = request.get_json(silent=True) or {}
    user_id = request.form.get("user_id", type=int) or payload.get("user_id")
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    conn = conectar(); cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT
            COALESCE(TRIM(numero_registro), '')          AS nr_ativo,
            COALESCE(TRIM(numero_registro_inativo), '')  AS nr_inativo
        FROM users WHERE id = %s
    """, (user_id,))
    u = cur.fetchone() or {}
    cur.close(); conn.close()

    numero_registro = (u.get("nr_ativo") or u.get("nr_inativo") or "").strip()
    if not numero_registro:
        numero_registro = f"user_{user_id}"

    filename = f"{numero_registro}_diploma.pdf"
    out_pdf  = os.path.join(PDF_DIR, filename)

    # Garante QR antes do render (para embutir imagem/URL)
    try:
        bundle = _fetch_user_bundle(user_id)
        if bundle:
            _ensure_qr_persisted(bundle["ctx"])
    except Exception as e:
        print(f"[PDF][QR][warn] {e}", flush=True)

    dd_token = (
        request.cookies.get("dd_token")
        or request.form.get("dd_token")
        or request.args.get("dd_token")
        or payload.get("dd_token")
    )
    view_url = _build_local_view_url(user_id, dd_token)

    try:
        print(f"[PDF] Rendering URL → {view_url}\n→ {out_pdf}", flush=True)
        _render_html_to_pdf(view_url, out_pdf)
    except Exception as e:
        msg = f"Falha ao gerar PDF: {e}"
        print(f"[PDF][ERRO] {msg}", flush=True)
        return jsonify(success=False, message=msg), 500

    # Pós-processamento (copia + WEBPs + atualiza users.diploma_inativa)
    try:
        _pos_processar_pdf_like_upload(user_id=int(user_id), numero_registro=numero_registro, src_pdf=out_pdf)
    except Exception as e:
        print(f"[UPLOAD][warn] Pós-processamento falhou: {e}", flush=True)

    pdf_abs = _public_pdf_abs(filename)
    return jsonify(success=True, pdf=pdf_abs, pdf_alt=pdf_abs)

# ======================== QR: proxy ==========================================
@diplomas_bp.get("/qr_img/<int:user_id>.png")
def qr_img(user_id: int):
    """
    Proxy do QR: serve do disco; se faltar, repõe a partir do DB; garante/persiste se preciso.
    """
    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        return jsonify(success=False, message="Usuário não encontrado"), 404

    ctx = bundle["ctx"]

    # garante/persiste (repõe disco se faltar)
    local_img_url, _ = _ensure_qr_persisted(ctx)
    if not local_img_url:
        return jsonify(success=False, message="QR não disponível"), 404

    try:
        numero_registro = (ctx.get("numero_registro") or "").strip()
        codigo = (ctx.get("codigo_consulta") or ctx.get("codigo_consulta_inativo") or "").strip()
        fname = _local_qr_filename(numero_registro, codigo, user_id)
        path = os.path.join(QR_DISK_DIR, fname)

        if not (os.path.isfile(path) and os.path.getsize(path) > 0):
            png_db, mime = _load_qr_from_db(user_id)
            if not png_db:
                return jsonify(success=False, message="QR não disponível"), 404
            with open(path, "wb") as f:
                f.write(png_db)

        bio = io.BytesIO(open(path, "rb").read())
        resp = send_file(bio, mimetype="image/png", as_attachment=False, download_name=fname)
        resp.headers["Cache-Control"] = f"public, max-age={QR_IMG_CACHE_SECONDS}"
        return resp
    except Exception as e:
        print(f"[QR][proxy][erro] {e}", flush=True)
        png_db, mime = _load_qr_from_db(user_id)
        if png_db:
            bio = io.BytesIO(png_db)
            resp = send_file(bio, mimetype=mime or "image/png", as_attachment=False, download_name=f"qr_{user_id}.png")
            resp.headers["Cache-Control"] = f"public, max-age={QR_IMG_CACHE_SECONDS}"
            return resp
        return jsonify(success=False, message="QR não disponível"), 404

@diplomas_alias_bp.get("/qr_img/<int:user_id>.png")
def qr_img_alias(user_id: int):
    return qr_img(user_id)


# ======================== Assinatura do formando =============================
@diplomas_bp.post("/api/signature/upload")
def signature_upload():
    """
    multipart/form-data:
      - user_id
      - file (imagem da assinatura)
    Converte para WEBP (mantém transparência), salva em static/signatures
    e grava users.assinatura_formando com o filename.
    """
    from PIL import Image

    user_id = request.form.get("user_id", type=int)
    file = request.files.get("file")
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400
    if not file:
        return jsonify(success=False, message="file obrigatório"), 400

    # Pegar um identificador estável pro nome do arquivo
    try:
        conn = conectar(); cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT TRIM(COALESCE(numero_registro, numero_registro_inativo)) AS nr,
                   assinatura_formando
              FROM users WHERE id=%s
        """, (user_id,))
        row = cur.fetchone() or {}
        cur.close(); conn.close()
    except Exception as e:
        return jsonify(success=False, message=f"Falha ao ler usuário: {e}"), 500

    numero_registro = (row.get("nr") or "").strip()
    base = _safe_name(numero_registro) if numero_registro else f"user_{user_id}"
    filename = f"{base}_assinatura_formando.webp"
    out_path = os.path.join(SIGN_DIR, filename)

    # Apagar arquivo antigo se era local (filename)
    old = (row.get("assinatura_formando") or "").strip()
    if old and not (old.startswith("http://") or old.startswith("https://") or old.startswith("/")):
        try: os.remove(os.path.join(SIGN_DIR, old))
        except Exception: pass

    # Converter para WEBP mantendo alfa
    try:
        img = Image.open(file.stream)
        if img.mode not in ("RGBA", "LA"):
            img = img.convert("RGBA")
        max_w = 1600
        if img.width > max_w:
            ratio = max_w / float(img.width)
            img = img.resize((max_w, int(img.height * ratio)), Image.LANCZOS)
        img.save(out_path, "WEBP", lossless=True)
    except Exception as e:
        return jsonify(success=False, message=f"Falha ao processar imagem: {e}"), 400

    # Gravar filename no banco
    try:
        conn = conectar(); cur = conn.cursor()
        cur.execute("UPDATE users SET assinatura_formando=%s WHERE id=%s", (filename, user_id))
        conn.commit(); cur.close(); conn.close()
    except Exception as e:
        return jsonify(success=False, message=f"Falha ao salvar no banco: {e}"), 500

    mtime = int(os.path.getmtime(out_path))
    url = f"/aluno/static/signatures/{filename}?v={mtime}"
    return jsonify(success=True, url=url, filename=filename)


@diplomas_bp.post("/api/signature/clear")
def signature_clear():
    """
    Zera a assinatura do formando (apaga arquivo local se for filename).
    """
    payload = request.get_json(silent=True) or {}
    user_id = request.form.get("user_id", type=int) or payload.get("user_id")
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    try:
        conn = conectar(); cur = conn.cursor(dictionary=True)
        cur.execute("SELECT assinatura_formando FROM users WHERE id=%s", (user_id,))
        row = cur.fetchone() or {}
        cur.close(); conn.close()
    except Exception as e:
        return jsonify(success=False, message=f"Falha ao ler usuário: {e}"), 500

    old = (row.get("assinatura_formando") or "").strip()
    if old and not (old.startswith("http://") or old.startswith("https://") or old.startswith("/")):
        try: os.remove(os.path.join(SIGN_DIR, old))
        except Exception: pass

    try:
        conn = conectar(); cur = conn.cursor()
        cur.execute("UPDATE users SET assinatura_formando=NULL WHERE id=%s", (user_id,))
        conn.commit(); cur.close(); conn.close()
    except Exception as e:
        return jsonify(success=False, message=f"Falha ao salvar no banco: {e}"), 500

    return jsonify(success=True, message="Assinatura removida.")


# ======================== API: URL padrão & por-usuário ======================
@diplomas_bp.get("/api/qr/url_info")
def qr_url_info():
    """
    Retorna base padrão, base do usuário (override) e URL final efetiva do QR.
    Garante/persiste o QR atual.
    """
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        return jsonify(success=False, message="Usuário não encontrado"), 404

    ctx = bundle["ctx"]
    default_base = _get_default_estacio_url()
    user_base = (ctx.get("site_estacio") or "").strip() or default_base
    codigo = (ctx.get("codigo_consulta") or ctx.get("codigo_consulta_inativo") or "").strip()
    effective_target = _compose_result_url(user_base, codigo) if codigo else ""

    img_url, qr_target = _ensure_qr_persisted({**ctx, "site_estacio": user_base})

    return jsonify(success=True, data={
        "user_id": user_id,
        "default_base": default_base,
        "user_base": user_base if (ctx.get("site_estacio") or "").strip() else "",
        "effective_target": qr_target or effective_target,
        "qr_img": img_url or "",
    })

@diplomas_bp.post("/api/qr/set_user_url")
def qr_set_user_url():
    """
    Atualiza a base Estácio APENAS para este usuário (override).
    Envie: user_id, site_estacio
    """
    payload = request.get_json(silent=True) or {}
    user_id = request.form.get("user_id", type=int) or payload.get("user_id")
    site_estacio = (request.form.get("site_estacio") or payload.get("site_estacio") or "").strip()
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    _ensure_qr_columns()

    conn = conectar(); cur = conn.cursor()
    # se vazio -> grava NULL para herdar o padrão
    cur.execute("UPDATE users SET site_estacio = %s WHERE id = %s", (site_estacio if site_estacio else None, user_id))
    conn.commit(); cur.close(); conn.close()

    # regera o QR com a nova base
    bundle = _fetch_user_bundle(int(user_id))
    if bundle:
        ctx = bundle["ctx"]
        ctx["site_estacio"] = site_estacio or _get_default_estacio_url()
        img_url, qr_target = _ensure_qr_persisted(ctx)
    else:
        img_url, qr_target = (None, None)

    return jsonify(success=True, message="URL por usuário atualizada.",
                   qr_img=img_url or "", qr_target=qr_target or "")

@diplomas_bp.post("/api/qr/set_default_url")
def qr_set_default_url():
    """
    Atualiza a URL base padrão (tabela). NÃO mexe nos overrides já salvos nos usuários.
    Envie: url_base
    """
    payload = request.get_json(silent=True) or {}
    url_base = (request.form.get("url_base") or payload.get("url_base") or "").strip()
    if not url_base:
        return jsonify(success=False, message="url_base obrigatório"), 400
    _set_default_estacio_url(url_base)
    return jsonify(success=True, message="URL padrão atualizada.", default_base=_get_default_estacio_url())

# ======================== Aliases /aluno/diplomas/... ========================
@diplomas_alias_bp.get("/view")
def diplomas_view_alias(): return diplomas_view()

@diplomas_alias_bp.get("/api/data")
def diplomas_api_data_alias(): return diplomas_api_data()

@diplomas_alias_bp.get("/api/html")
def diplomas_api_html_get_alias(): return diplomas_api_html_get()

@diplomas_alias_bp.post("/api/html")
def diplomas_api_html_save_alias(): return diplomas_api_html_save()

@diplomas_alias_bp.post("/api/pdf_static")
def diplomas_api_pdf_static_alias(): return diplomas_api_pdf_static()

@diplomas_alias_bp.get("/api/qr/url_info")
def qr_url_info_alias(): return qr_url_info()

@diplomas_alias_bp.post("/api/qr/set_user_url")
def qr_set_user_url_alias(): return qr_set_user_url()

@diplomas_alias_bp.post("/api/qr/set_default_url")
def qr_set_default_url_alias(): return qr_set_default_url()

@diplomas_alias_bp.post("/api/signature/upload")
def signature_upload_alias(): return signature_upload()

@diplomas_alias_bp.post("/api/signature/clear")
def signature_clear_alias(): return signature_clear()

__all__ = [
    "diplomas_bp", "historicos_bp", "declaracoes_bp",
    "diplomas_alias_bp", "aluno_static_bp"
]