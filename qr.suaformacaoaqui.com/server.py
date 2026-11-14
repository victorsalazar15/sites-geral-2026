from flask import Flask, render_template, request, redirect, session, send_from_directory, jsonify
from datetime import datetime
import sqlite3
import os
import secrets
import hashlib
import threading
import requests

from user_agents import parse

from utils.qr_generator import gerar_qr_code


# ================= CONFIG =================

ADMIN_PASSWORD = "Scorpion@247866"

app = Flask(__name__)
app.secret_key = "segredo_do_chico_pacoca"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(BASE_DIR, "qr_database.db")

QR_FOLDER = os.path.join(BASE_DIR, "static", "qrs")

QR_API_TOKEN = os.environ.get("QR_API_TOKEN", "qr_api_2026")

os.makedirs(QR_FOLDER, exist_ok=True)


# ================= DATABASE =================


def get_db():

    conn = sqlite3.connect(DB_PATH, timeout=5)

    conn.row_factory = sqlite3.Row

    return conn


def init_db():

    db = get_db()
    cursor = db.cursor()

    # =========================
    # TABELA QRCODES
    # =========================

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS qrcodes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT,
        link TEXT,
        cor TEXT,
        fundo TEXT,
        formato TEXT,
        imagem_central TEXT,
        caminho_arquivo TEXT,
        codigo TEXT,
        redirect_url TEXT,
        dinamico INTEGER DEFAULT 0,
        criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # =========================
    # GARANTIR COLUNA redirect_url
    # (caso banco antigo)
    # =========================

    cursor.execute("PRAGMA table_info(qrcodes)")
    colunas = [col[1] for col in cursor.fetchall()]

    if "redirect_url" not in colunas:

        print("[DB] adicionando coluna redirect_url")

        cursor.execute("""
        ALTER TABLE qrcodes
        ADD COLUMN redirect_url TEXT
        """)

    # =========================
    # TABELA ACESSOS
    # =========================

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS qr_acessos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        qr_id INTEGER,
        codigo TEXT,
        ip TEXT,
        cidade TEXT,
        regiao TEXT,
        pais TEXT,
        navegador TEXT,
        sistema TEXT,
        dispositivo TEXT,
        user_agent TEXT,
        criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    db.commit()
    db.close()


init_db()


# ================= API =================

def _base_url():
    return request.host_url.rstrip("/")


def _safe_str(value, default=""):
    return (value or default).strip()



# ================= AUTH API =================


def _auth_ok(req):

    hdr = req.headers.get("Authorization", "")

    if hdr.startswith("Bearer "):
        hdr = hdr.replace("Bearer ", "", 1)

    return secrets.compare_digest(hdr, QR_API_TOKEN)


# ================= LOGIN =================


@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        senha = request.form.get("senha")

        if senha == ADMIN_PASSWORD:

            session["logado"] = True

            return redirect("/painel")

        return render_template("login.html", erro="Senha incorreta")

    return render_template("login.html")


@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


def check_login():

    return session.get("logado")


# ================= PAINEL =================


@app.route("/painel")
def painel():

    if not check_login():
        return redirect("/")

    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT 
            q.*,
            COUNT(a.id) AS acessos
        FROM qrcodes q
        LEFT JOIN qr_acessos a
            ON a.qr_id = q.id
        GROUP BY q.id
        ORDER BY q.id DESC
    """)

    qrcodes = cursor.fetchall()

    db.close()

    return render_template(
        "index.html",
        qrcodes=qrcodes
    )


# ================= GERAR QR =================


@app.route("/gerar_qr", methods=["POST"])
def gerar_qr():

    if not check_login():
        return redirect("/")

    nome = request.form["nome"]
    link = request.form["link"]
    cor = request.form.get("cor", "black")

    dinamico = request.form.get("dinamico")

    codigo = None
    redirect_url = None
    link_final = link
    
    if dinamico:
    
        codigo = secrets.token_urlsafe(6)
    
        base_url = request.host_url.rstrip("/")
    
        redirect_url = f"{base_url}/r/{codigo}"
    
        link_final = redirect_url

    nome_arquivo = f"{datetime.now().timestamp()}.png"

    caminho = os.path.join(QR_FOLDER, nome_arquivo)

    gerar_qr_code(link_final, caminho)

    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
    INSERT INTO qrcodes
    (nome, link, cor, caminho_arquivo, codigo, redirect_url, dinamico)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        nome,
        link,
        cor,
        nome_arquivo,
        codigo,
        redirect_url,
        1 if dinamico else 0
    ))

    db.commit()
    db.close()

    return redirect("/painel")


# ================= EDITAR =================


@app.route("/editar/<int:qr_id>", methods=["GET", "POST"])
def editar_qr(qr_id):

    if not check_login():
        return redirect("/")

    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT * FROM qrcodes WHERE id=?", (qr_id,))
    qr = cursor.fetchone()

    if not qr:
        db.close()
        return redirect("/painel")

    # =========================
    # ABRIR TELA DE EDIÇÃO
    # =========================
    if request.method == "GET":
        db.close()
        return render_template("editar.html", qr=qr)

    # =========================
    # DADOS DO FORM
    # =========================
    novo_nome = (request.form.get("nome") or "").strip()
    novo_link = (request.form.get("link") or "").strip()

    nova_cor = request.form.get("cor", "black")
    novo_fundo = request.form.get("fundo", "white")
    novo_formato = request.form.get("formato", "padrao")

    imagem_central = qr["imagem_central"]

    # =========================
    # REMOVER LOGO
    # =========================
    if request.form.get("remover_imagem"):
        imagem_central = None

    # =========================
    # UPLOAD LOGO
    # =========================
    logo = request.files.get("logo")

    if logo and logo.filename:
        imagem_central = f"logo_{qr_id}.png"
        caminho_logo = os.path.join(QR_FOLDER, imagem_central)
        logo.save(caminho_logo)

    # =========================
    # DEFINIR CAMINHO DO QR
    # =========================
    caminho_qr = os.path.join(QR_FOLDER, qr["caminho_arquivo"])

    caminho_logo_final = None
    if imagem_central:
        caminho_logo_final = os.path.join(QR_FOLDER, imagem_central)

    # =========================
    # DEFINIR URL DO QR
    # =========================
    base_url = request.host_url.rstrip("/")

    if qr["codigo"]:
        # QR DINÂMICO
        url_qr = f"{base_url}/r/{qr['codigo']}"
        redirect_url = url_qr
    else:
        # QR ESTÁTICO
        url_qr = novo_link
        redirect_url = None

    # =========================
    # REGERAR QR
    # =========================
    gerar_qr_code(
        url_qr,
        caminho_qr,
        nova_cor,
        novo_fundo,
        caminho_logo_final,
        novo_formato
    )

    # =========================
    # ATUALIZAR BANCO
    # =========================
    cursor.execute("""
        UPDATE qrcodes
        SET nome=?,
            link=?,
            cor=?,
            fundo=?,
            formato=?,
            imagem_central=?,
            redirect_url=?
        WHERE id=?
    """, (
        novo_nome,
        novo_link,
        nova_cor,
        novo_fundo,
        novo_formato,
        imagem_central,
        redirect_url,
        qr_id
    ))

    db.commit()
    db.close()

    return redirect("/painel")


# ================= EXCLUIR =================


@app.route("/excluir/<int:qr_id>")
def excluir_qr(qr_id):

    if not check_login():
        return redirect("/")

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT caminho_arquivo FROM qrcodes WHERE id=?",
        (qr_id,)
    )

    qr = cursor.fetchone()

    if qr:

        path = os.path.join(QR_FOLDER, qr["caminho_arquivo"])

        if os.path.exists(path):
            os.remove(path)

    cursor.execute("DELETE FROM qrcodes WHERE id=?", (qr_id,))

    db.commit()
    db.close()

    return redirect("/painel")


# ================= ANALYTICS =================


def registrar_acesso(qr_id, codigo, user_agent, ip):

    try:

        ua_string = user_agent or ""
        ip = ip or ""

        ua = parse(ua_string)

        navegador = ua.browser.family
        sistema = ua.os.family
        dispositivo = ua.device.family

        cidade = ""
        regiao = ""
        pais = ""

        try:

            geo = requests.get(
                f"http://ip-api.com/json/{ip}",
                timeout=1
            ).json()

            cidade = geo.get("city")
            regiao = geo.get("regionName")
            pais = geo.get("country")

        except Exception as e:
            print("ERRO GEO:", e)

        db = get_db()
        cursor = db.cursor()

        cursor.execute("""
        INSERT INTO qr_acessos
        (qr_id,codigo,ip,cidade,regiao,pais,navegador,sistema,dispositivo,user_agent)
        VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            qr_id,
            codigo,
            ip,
            cidade,
            regiao,
            pais,
            navegador,
            sistema,
            dispositivo,
            ua_string
        ))

        db.commit()
        db.close()

    except Exception as e:
        print("ERRO analytics:", e)


# ================= REDIRECT =================


@app.route("/r/<codigo>")
def qr_redirect(codigo):

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT id, link FROM qrcodes WHERE codigo=?",
        (codigo,)
    )

    qr = cursor.fetchone()

    db.close()

    if not qr:
        return "QR inválido", 404

    threading.Thread(
        target=registrar_acesso,
        args=(
            qr["id"],
            codigo,
            request.headers.get("User-Agent"),
            (request.headers.get("X-Forwarded-For", request.remote_addr) or "").split(",")[0].strip()
        ),
        daemon=True
    ).start()

    return redirect(qr["link"])


# ================= SERVIR QR =================


@app.route("/qrfiles/<filename>")
def servir_qr(filename):

    return send_from_directory(QR_FOLDER, filename)


# ================= API =================


@app.post("/api/qrcode")
def api_qrcode_create():

    if not _auth_ok(request):
        return jsonify(success=False, message="unauthorized"), 401

    data = request.get_json(silent=True) or {}

    link = (data.get("link") or "").strip()
    nome = (data.get("nome") or "qr").strip()
    cor = (data.get("cor") or "black").strip()

    if not link:
        return jsonify(success=False, message="link obrigatório"), 400

    sha = hashlib.sha1(link.encode("utf-8")).hexdigest()

    fname = f"qr_{sha}.png"

    dest = os.path.join(QR_FOLDER, fname)

    base_url = request.host_url.rstrip("/")

    if os.path.exists(dest):

        return jsonify(
            success=True,
            filename=fname,
            url=f"/qrfiles/{fname}",
            absolute_url=f"{base_url}/qrfiles/{fname}"
        )

    gerar_qr_code(link, dest)

    return jsonify(
        success=True,
        filename=fname,
        url=f"/qrfiles/{fname}",
        absolute_url=f"{base_url}/qrfiles/{fname}"
    )


# ===================== API Aluno =====================================
@app.post("/api/qrcode/aluno")
def api_qrcode_aluno():

    if not _auth_ok(request):
        return jsonify(success=False, message="unauthorized"), 401

    data = request.get_json(silent=True) or {}

    nome = _safe_str(data.get("nome"), "Aluno")
    registro = _safe_str(data.get("registro"))
    codigo_consulta = _safe_str(data.get("codigo_consulta"))
    url_destino = _safe_str(data.get("url_destino"))
    cor = _safe_str(data.get("cor"), "black")

    # ================= VALIDAÇÃO =================

    if not registro:
        return jsonify(success=False, message="registro obrigatório"), 400

    if not codigo_consulta:
        return jsonify(success=False, message="codigo_consulta obrigatório"), 400

    if not url_destino:
        return jsonify(success=False, message="url_destino obrigatório"), 400

    # ================= DOMÍNIO DA API =================

    api_base = os.environ.get("QR_BASE_URL")

    if not api_base:
        api_base = request.host_url.rstrip("/")

    # URL dinâmica usada dentro do QR
    redirect_url = f"{api_base}/r/{codigo_consulta}"

    # ================= ARQUIVO QR =================

    # QR único por código
    fname = f"qr_{codigo_consulta}.png"

    dest = os.path.join(QR_FOLDER, fname)

    # ================= GERAR QR =================

    if not os.path.exists(dest):
        gerar_qr_code(
            link=redirect_url,
            caminho_destino=dest,
            cor=cor
        )

    # ================= BANCO =================

    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT id
        FROM qrcodes
        WHERE codigo = ?
        LIMIT 1
    """, (codigo_consulta,))

    qr_existente = cursor.fetchone()

    if qr_existente:

        qr_id = qr_existente["id"]

        cursor.execute("""
            UPDATE qrcodes
            SET nome = ?,
                link = ?,
                cor = ?,
                caminho_arquivo = ?,
                redirect_url = ?,
                dinamico = 1
            WHERE id = ?
        """, (
            nome,
            url_destino,
            cor,
            fname,
            redirect_url,
            qr_id
        ))

    else:

        cursor.execute("""
        INSERT INTO qrcodes
        (nome, link, cor, caminho_arquivo, codigo, redirect_url, dinamico)
        VALUES (?, ?, ?, ?, ?, ?, 1)
        """, (
            nome,
            url_destino,
            cor,
            fname,
            codigo_consulta,
            redirect_url
        ))

        qr_id = cursor.lastrowid

    db.commit()
    db.close()

    # ================= RESPOSTA =================

    qr_image_url = f"{api_base}/qrfiles/{fname}"
    redirect_public_url = f"{api_base}/r/{codigo_consulta}"

    return jsonify(
        success=True,
        qr_id=qr_id,
        registro=registro,
        codigo=codigo_consulta,
        qr_image=qr_image_url,
        redirect_url=redirect_public_url,
        destino_final=url_destino
    )


# ================= STATS PAGE =================


@app.route("/stats/<int:qr_id>")
def stats_qr(qr_id):

    if not check_login():
        return redirect("/")

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT * FROM qrcodes WHERE id=?",
        (qr_id,)
    )

    qr = cursor.fetchone()

    if not qr:
        db.close()
        return redirect("/painel")

    cursor.execute("""
        SELECT *
        FROM qr_acessos
        WHERE qr_id=?
        ORDER BY criado_em DESC
        LIMIT 500
    """, (qr_id,))

    acessos = cursor.fetchall()

    db.close()

    return render_template(
        "stats.html",
        qr=qr,
        acessos=acessos
    )


# ================= STATS API =================


@app.get("/api/stats/<int:qr_id>")
def api_stats(qr_id):

    if not check_login():
        return jsonify(error="unauthorized"), 401

    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT
        DATE(criado_em) as dia,
        COUNT(*) as total
        FROM qr_acessos
        WHERE qr_id=?
        GROUP BY DATE(criado_em)
        ORDER BY dia
    """, (qr_id,))

    dados = cursor.fetchall()

    db.close()

    return jsonify([
        {"dia": row["dia"], "total": row["total"]}
        for row in dados
    ])


# ================= PING =================


@app.get("/api/ping")
def api_ping():

    return jsonify(ok=True)


# ================= BOOT =================


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=8081,
        debug=True
    )