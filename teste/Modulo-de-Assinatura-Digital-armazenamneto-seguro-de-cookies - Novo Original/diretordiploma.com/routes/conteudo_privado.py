from flask import (
    Blueprint, request, render_template, abort,
    send_file, session, redirect, jsonify, Response
)

import os
import secrets
import time

TOKENS_MEDIA = {}

# ---------------------------------------------------------
# CONFIG
# ---------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MEDIA_IMG_DIR = os.path.join(BASE_DIR, "media_protegida", "imagens")
MEDIA_VIDEO_DIR = os.path.join(BASE_DIR, "media_protegida", "videos")

ALLOWED_IMG = (".jpg", ".jpeg", ".png", ".webp")
ALLOWED_VIDEO = (".mp4", ".webm", ".mov")

TOKEN_TTL = 300

# ---------------------------------------------------------
# BLUEPRINT
# ---------------------------------------------------------

conteudo_privado_bp = Blueprint(
    "conteudo_privado",
    __name__,
    url_prefix="/privado"
)


# GARANTIR FUNÇÃO DE IP =================================
def get_real_ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr)

# ---------------------------------------------------------
# GERAR TOKENS PARA CLIENTE
# ---------------------------------------------------------

@conteudo_privado_bp.route("/tokens")
def gerar_tokens():

    from app_server import get_db

    agora = time.time()
    ip_cliente = get_real_ip()

    resultado = {}

    # -------------------------------------------------
    # LIMPAR TOKENS EXPIRADOS
    # -------------------------------------------------

    expirados = [
        t for t, info in TOKENS_MEDIA.items()
        if info["expira"] < agora
    ]

    for t in expirados:
        TOKENS_MEDIA.pop(t, None)

    # -------------------------------------------------
    # BUSCAR ARQUIVOS DO BANCO
    # -------------------------------------------------

    db = get_db()

    with db.cursor() as c:

        c.execute("""
        SELECT arquivo, tipo, titulo
        FROM provas_sociais
        ORDER BY id DESC
        """)

        arquivos = c.fetchall()

    db.close()

    # -------------------------------------------------
    # GERAR TOKENS AGRUPADOS POR TITULO
    # -------------------------------------------------

    for item in arquivos:
    
        arquivo = (item.get("arquivo") or "").strip()
        tipo = (item.get("tipo") or "").strip().lower()
        titulo = (item.get("titulo") or "geral").strip()
    
        if not arquivo:
            continue
    
        # -------------------------------------------------
        # DEFINIR CAMINHO E VALIDAR EXTENSÃO
        # -------------------------------------------------
    
        if tipo == "img":
    
            if not arquivo.lower().endswith(ALLOWED_IMG):
                continue
    
            caminho = os.path.join(MEDIA_IMG_DIR, arquivo)
            tipo_final = "img"
    
        elif tipo in ("video", "vid"):
    
            if not arquivo.lower().endswith(ALLOWED_VIDEO):
                continue
    
            caminho = os.path.join(MEDIA_VIDEO_DIR, arquivo)
            tipo_final = "video"
    
        else:
            continue
    
        # -------------------------------------------------
        # VALIDAR ARQUIVO FÍSICO
        # -------------------------------------------------
    
        if not os.path.isfile(caminho):
            continue
    
        # -------------------------------------------------
        # GERAR TOKEN
        # -------------------------------------------------
    
        token = secrets.token_hex(16)
    
        token_info = {
            "arquivo": arquivo,
            "tipo": tipo_final,
            "expira": agora + TOKEN_TTL,
            "ip": ip_cliente
        }
    
        # vídeo recebe controle de uso
        if tipo_final == "video":
            token_info["usos"] = 0
            token_info["max_usos"] = 200
    
        TOKENS_MEDIA[token] = token_info
    
        # -------------------------------------------------
        # AGRUPAR POR TÍTULO
        # -------------------------------------------------
    
        resultado.setdefault(titulo, []).append({
            "token": token,
            "tipo": tipo_final
        })
    
    return jsonify(resultado)

# ---------------------------------------------------------
# MEDIA PROTEGIDA (CLIENTE)
# ---------------------------------------------------------

@conteudo_privado_bp.route("/media/<token>")
def media(token):

    # -------------------------------------------------
    # BLOQUEAR CLIENTES NÃO NAVEGADOR
    # -------------------------------------------------

    ua = request.headers.get("User-Agent", "").lower()

    if "mozilla" not in ua:
        abort(403)

    # -------------------------------------------------
    # BLOQUEAR ACESSO DIRETO
    # -------------------------------------------------

    referer = request.headers.get("Referer", "")
    host = request.host_url.rstrip("/")
    
    if not referer.startswith(host):
        abort(403)

    # -------------------------------------------------
    # VALIDAR TOKEN
    # -------------------------------------------------

    info = TOKENS_MEDIA.get(token)

    if not info:
        abort(403)

    if info["ip"] != get_real_ip():
        abort(403)

    if time.time() > info["expira"]:
        TOKENS_MEDIA.pop(token, None)
        abort(403)

    # -------------------------------------------------
    # CONTROLE DE USO (ANTI DOWNLOAD)
    # -------------------------------------------------

    if info["tipo"] == "video":

        info["usos"] += 1

        if info["usos"] > info["max_usos"]:
            TOKENS_MEDIA.pop(token, None)
            abort(403)

    arquivo = info["arquivo"]
    tipo = info["tipo"]

    # -------------------------------------------------
    # IMAGEM
    # -------------------------------------------------

    if tipo == "img":
    
        caminho = os.path.join(MEDIA_IMG_DIR, arquivo)
    
        if not os.path.isfile(caminho):
            abort(404)
    
        resp = send_file(caminho)
    
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
    
        return resp

    # -------------------------------------------------
    # VIDEO STREAMING
    # -------------------------------------------------

    caminho = os.path.join(MEDIA_VIDEO_DIR, arquivo)

    if not os.path.isfile(caminho):
        abort(404)

    file_size = os.path.getsize(caminho)

    range_header = request.headers.get("Range")

    if not range_header:
        resp = send_file(
            caminho,
            mimetype="video/mp4",
            conditional=True
        )

        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Accept-Ranges"] = "bytes"

        return resp

    # -------------------------------------------------
    # PROCESSAR RANGE
    # -------------------------------------------------

    byte1, byte2 = 0, None

    match = range_header.replace("bytes=", "").split("-")

    if match[0]:
        byte1 = int(match[0])

    if len(match) > 1 and match[1]:
        byte2 = int(match[1])

    length = file_size - byte1

    if byte2 is not None:
        length = byte2 - byte1 + 1

    with open(caminho, "rb") as f:
        f.seek(byte1)
        data = f.read(length)

    resp = Response(
        data,
        206,
        mimetype="video/mp4",
        direct_passthrough=True
    )

    resp.headers["Content-Range"] = f"bytes {byte1}-{byte1+length-1}/{file_size}"
    resp.headers["Accept-Ranges"] = "bytes"
    resp.headers["Content-Length"] = str(length)

    # -------------------------------------------------
    # HEADERS DE PROTEÇÃO
    # -------------------------------------------------

    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Disposition"] = "inline"

    return resp

# ---------------------------------------------------------
# ADMIN SERVE IMAGEM DIRETO
# ---------------------------------------------------------

@conteudo_privado_bp.route("/img/<path:nome>")
def admin_img(nome):

    if not session.get("acesso_autorizado"):
        abort(403)

    caminho = os.path.join(MEDIA_IMG_DIR, nome)

    if not os.path.isfile(caminho):
        abort(404)

    return send_file(caminho)

# ---------------------------------------------------------
# ADMIN SERVE VIDEO DIRETO
# ---------------------------------------------------------

@conteudo_privado_bp.route("/video/<path:nome>")
def admin_video(nome):

    if not session.get("acesso_autorizado"):
        abort(403)

    caminho = os.path.join(MEDIA_VIDEO_DIR, nome)

    if not os.path.isfile(caminho):
        abort(404)

    return send_file(caminho)

# ---------------------------------------------------------
# PÁGINA CLIENTE
# ---------------------------------------------------------

@conteudo_privado_bp.route("/")
def area():

    from app_server import get_db

    vendedor_id = request.args.get("id")

    if not vendedor_id:
        abort(403)

    db = get_db()

    with db.cursor() as c:

        c.execute("""
        SELECT nome, whatsapp, telegram
        FROM diretor_contatos
        WHERE id=%s
        """, (vendedor_id,))

        vendedor = c.fetchone()

    db.close()

    if not vendedor:
        abort(404)

    return render_template(
        "conteudo_privado.html",
        vendedor=vendedor
    )

# ---------------------------------------------------------
# ADMIN
# ---------------------------------------------------------

@conteudo_privado_bp.route("/admin")
def admin():

    if not session.get("acesso_autorizado"):
        return redirect("/login")

    return render_template("admin_provas.html")

# ---------------------------------------------------------
# UPLOAD
# ---------------------------------------------------------

@conteudo_privado_bp.route("/upload", methods=["POST"])
def upload():

    if not session.get("acesso_autorizado"):
        abort(403)

    from app_server import get_db
    from werkzeug.utils import secure_filename

    arquivo = request.files.get("arquivo")
    titulo = (request.form.get("titulo") or "geral").strip()

    if not arquivo or arquivo.filename == "":
        return jsonify({"erro": "arquivo não enviado"}), 400

    # sanitiza nome do arquivo
    nome = secure_filename(arquivo.filename.lower())

    # -------------------------------------------------
    # DEFINIR TIPO
    # -------------------------------------------------

    ext = os.path.splitext(nome)[1].lower()
    
    if ext in ALLOWED_IMG:
        pasta = MEDIA_IMG_DIR
        tipo = "img"
    
    elif ext in ALLOWED_VIDEO:
        pasta = MEDIA_VIDEO_DIR
        tipo = "video"
    
    else:
        return jsonify({"erro": "tipo de arquivo não permitido"}), 400

    # -------------------------------------------------
    # EVITAR SOBRESCREVER ARQUIVOS
    # -------------------------------------------------

    caminho = os.path.join(pasta, nome)

    if os.path.exists(caminho):

        base, ext = os.path.splitext(nome)
        contador = 1

        while True:
            novo_nome = f"{base}_{contador}{ext}"
            novo_caminho = os.path.join(pasta, novo_nome)

            if not os.path.exists(novo_caminho):
                nome = novo_nome
                caminho = novo_caminho
                break

            contador += 1

    # -------------------------------------------------
    # SALVAR ARQUIVO
    # -------------------------------------------------

    arquivo.save(caminho)

    # -------------------------------------------------
    # SALVAR NO BANCO
    # -------------------------------------------------

    db = get_db()

    with db.cursor() as c:

        tipo_db = "img" if tipo == "img" else "video"
        
        c.execute("""
        INSERT INTO provas_sociais (arquivo,tipo,titulo)
        VALUES (%s,%s,%s)
        """, (nome, tipo_db, titulo))

    db.commit()
    db.close()

    return jsonify({"sucesso": True})

# ---------------------------------------------------------
# LISTAR ARQUIVOS ADMIN
# ---------------------------------------------------------

@conteudo_privado_bp.route("/listar")
def listar():

    if not session.get("acesso_autorizado"):
        abort(403)

    from app_server import get_db

    db = get_db()

    with db.cursor() as c:

        c.execute("""
        SELECT arquivo, tipo, titulo
        FROM provas_sociais
        ORDER BY titulo, id DESC
        """)

        rows = c.fetchall()

    db.close()

    return jsonify(rows)


# ---------------------------------------------------------
# LISTAR VENDEDORES
# ---------------------------------------------------------

@conteudo_privado_bp.route("/vendedores")
def listar_vendedores():

    if not session.get("acesso_autorizado"):
        abort(403)

    from app_server import get_db

    db = get_db()

    with db.cursor() as c:

        c.execute("""
        SELECT id, nome
        FROM diretor_contatos
        ORDER BY nome
        """)

        rows = c.fetchall()

    db.close()

    vendedores = []

    for v in rows:

        vendedores.append({
            "id": v["id"],
            "nome": v["nome"],
            "link": f"{request.host_url}privado/?id={v['id']}"
        })

    return jsonify(vendedores)


# ---------------------------------------------------------
# APAGAR ARQUIVO
# ---------------------------------------------------------

@conteudo_privado_bp.route("/apagar", methods=["POST"])
def apagar():

    if not session.get("acesso_autorizado"):
        abort(403)

    from app_server import get_db

    data = request.get_json()
    arquivo = (data.get("arquivo") or "").strip()
    tipo = (data.get("tipo") or "").strip()

    if not arquivo:
        return jsonify({"erro": "arquivo inválido"}), 400

    # -------------------------------------------------
    # DEFINIR CAMINHO
    # -------------------------------------------------

    if tipo == "img":
        caminho = os.path.join(MEDIA_IMG_DIR, arquivo)

    elif tipo == "video":
        caminho = os.path.join(MEDIA_VIDEO_DIR, arquivo)

    else:
        return jsonify({"erro": "tipo inválido"}), 400

    # -------------------------------------------------
    # REMOVER ARQUIVO
    # -------------------------------------------------

    if os.path.isfile(caminho):
        os.remove(caminho)

    # -------------------------------------------------
    # REMOVER DO BANCO
    # -------------------------------------------------

    db = get_db()

    with db.cursor() as c:

        c.execute("""
        DELETE FROM provas_sociais
        WHERE arquivo=%s
        """, (arquivo,))

    db.commit()
    db.close()

    return jsonify({"sucesso": True})
