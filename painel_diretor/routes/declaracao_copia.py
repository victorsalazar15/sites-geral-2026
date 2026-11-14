from __future__ import annotations

from flask import Blueprint, render_template, request, jsonify
from utils.qr_generator import ensure_qr

# ======================== BLUEPRINT ========================
declaracao_bp = Blueprint("declaracao", __name__, url_prefix="/declaracao")

# ======================== REUTILIZAÇÃO =====================
from routes.diplomas import _fetch_user_bundle, _ensure_qr_columns


import os


# TENTA RESOLVER O DIRETÓRIO DE UPLOAD DE FORMA INTELIGENTE, COM BASE EM ESTRUTURAS COMUNS DE PROJETOS FLASK
def _resolve_upload_dir() -> str:
    candidates = [
        os.path.abspath(os.path.join(os.getcwd(), '..', '..', 'public_html', 'public', 'documentos')),
        os.path.abspath(os.path.join(os.getcwd(), 'public', 'documentos')),
        os.path.abspath(os.path.join(os.getcwd(), 'public_html', 'public', 'documentos')),
    ]
    for p in candidates:
        if os.path.isdir(p):
            return p
    os.makedirs(candidates[0], exist_ok=True)
    return candidates[0]

UPLOAD_DIR = _resolve_upload_dir()


# FORMATA DATA PARA EXTENSO (EX: 2024-06-30 -> 30 de junho de 2024)
def formatar_data_extenso(data_str):
    from datetime import datetime

    meses = [
        "janeiro", "fevereiro", "março", "abril",
        "maio", "junho", "julho", "agosto",
        "setembro", "outubro", "novembro", "dezembro"
    ]

    try:
        d = datetime.strptime(str(data_str), "%Y-%m-%d")
        return f"{d.day} de {meses[d.month - 1]} de {d.year}"
    except:
        return data_str
    

# ======================== VIEW =============================
@declaracao_bp.get("/view")
def declaracao_view():

    user_id = request.args.get("user_id", type=int)

    if not user_id:
        return "user_id não informado", 400

    # 🔥 garante estrutura QR no banco
    _ensure_qr_columns()

    # 🔥 busca dados do aluno
    bundle = _fetch_user_bundle(user_id)

    if not bundle:
        return "Usuário não encontrado", 404

    ctx = bundle["ctx"]

    # 🔥 garante QR
    try:
        img_url, target_url = ensure_qr(ctx)
    
        if img_url:
            ctx["url_validacao_qr_img_local"] = img_url
    
        if target_url:
            ctx["url_validacao_qr_target"] = target_url
    
    except Exception as e:
        print(f"[DECL][QR][erro] {e}", flush=True)

    # 🔥 FORMATA DATAS
    ctx["data_conclusao_formatada"] = formatar_data_extenso(
        ctx.get("data_conclusao_superior") or ctx.get("data_colacao")
    )
    
    ctx["data_registro_formatada"] = formatar_data_extenso(
        ctx.get("data_registro_diploma")
    )
    
    # 🔥 remove None
    safe_ctx = {k: v for k, v in ctx.items() if v is not None}

    # 🔥 renderiza com dados (SEM JS)
    return render_template(
        "declaracoes.html",
        **safe_ctx,
        ctx=safe_ctx,
        pdf_mode=False
    )


# ======================== VIEW PUBLICA =====================
@declaracao_bp.get("/public")
def declaracao_public_view():

    _ensure_qr_columns()

    user_id = request.args.get("user_id", type=int)

    if not user_id:
        return "user_id obrigatório", 400

    bundle = _fetch_user_bundle(user_id)

    if not bundle:
        return "Registro não encontrado", 404

    ctx = bundle["ctx"]

    # 🔥 GARANTE QR
    try:
        img_url, target_url = ensure_qr(ctx)
    
        if img_url:
            ctx["url_validacao_qr_img_local"] = img_url
    
        if target_url:
            ctx["url_validacao_qr_target"] = target_url
    
    except Exception as e:
        print(f"[DECL][QR][erro] {e}", flush=True)

    # 🔥 FORMATA DATAS
    ctx["data_conclusao_formatada"] = formatar_data_extenso(
        ctx.get("data_conclusao_superior") or ctx.get("data_colacao")
    )
    
    ctx["data_registro_formatada"] = formatar_data_extenso(
        ctx.get("data_registro_diploma")
    )
    
    # 🔥 remove None
    safe_ctx = {k: v for k, v in ctx.items() if v is not None}

    return render_template(
        "declaracoes.html",
        **safe_ctx,
        ctx=safe_ctx,
        pdf_mode=True
    )


# ======================== API DATA =========================
@declaracao_bp.get("/api/data")
def declaracao_api_data():

    user_id = request.args.get("user_id", type=int)

    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    bundle = _fetch_user_bundle(user_id)

    if not bundle:
        return jsonify(success=False, message="Usuário não encontrado"), 404

    ctx = bundle["ctx"]

    # 🔥 GARANTE QR
    try:
        img_url, target_url = ensure_qr(ctx)

        if img_url:
            ctx["url_validacao_qr_img_local"] = img_url

        if target_url:
            ctx["url_validacao_qr_target"] = target_url

    except Exception as e:
        print(f"[DECL][QR][erro] {e}", flush=True)

    ctx["url_validacao_qr_proxy"] = f"/aluno/diplomas/qr_img/{ctx.get('id')}.png"

    return jsonify(success=True, data=ctx)


# ======================== PDF STATIC =========================
@declaracao_bp.post("/api/pdf_static")
def declaracao_pdf_static():

    import os
    import subprocess
    import shutil
    import time

    user_id = request.form.get("user_id")

    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    bundle = _fetch_user_bundle(user_id)

    if not bundle:
        return jsonify(success=False, message="Usuário não encontrado"), 404

    ctx = bundle["ctx"]

    # 🔥 GARANTE QR
    try:
        ensure_qr(ctx)
    except Exception as e:
        print(f"[DECL][QR][erro] {e}", flush=True)

    # 🔥 NOME IGUAL AO DIPLOMA
    numero = (
        ctx.get("numero_registro")
        or ctx.get("codigo_consulta")
        or str(user_id)
    )

    filename = f"{numero}_declaracao.pdf"

    base_dir = UPLOAD_DIR
    os.makedirs(base_dir, exist_ok=True)

    pdf_path = os.path.join(base_dir, filename)

    # 🔥 REMOVE PDF ANTIGO (ESSENCIAL)
    try:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
    except Exception as e:
        print(f"[DECL][PDF][warn] erro ao remover antigo: {e}", flush=True)

    # 🔥 URL INTERNA (IGUAL DIPLOMA)
    url = f"http://127.0.0.1:5252/aluno/declaracoes/public?user_id={user_id}"

    # 🔥 DETECTA CHROME
    chrome_candidates = [
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser"
    ]

    chrome = None
    for c in chrome_candidates:
        if shutil.which(c):
            chrome = c
            break

    if not chrome:
        print("[DECL][PDF][erro] Chrome não encontrado", flush=True)
        return jsonify(success=False, message="Chrome não encontrado"), 500

    try:
        subprocess.run([
            chrome,
            "--headless",
            "--no-sandbox",
            "--disable-gpu",
            "--no-pdf-header-footer",   # 🔥 REMOVE HEADER/FOOTER (URL, DATA, 1/2)
            "--print-to-pdf=" + pdf_path,
            url
        ], check=True)

    except Exception as e:
        print(f"[DECL][PDF][erro] {e}", flush=True)
        return jsonify(success=False, message="Erro ao gerar PDF"), 500

    # 🔥 ANTI-CACHE DO NAVEGADOR
    return jsonify(
        success=True,
        pdf=f"/public/documentos/{filename}?v={int(time.time())}"
    )


# ======================== TEXTO DINÂMICO ===================
@declaracao_bp.get("/api/texto")
def declaracao_api_texto():

    user_id = request.args.get("user_id", type=int)

    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    bundle = _fetch_user_bundle(user_id)

    if not bundle:
        return jsonify(success=False, message="Usuário não encontrado"), 404

    ctx = bundle["ctx"]

    nome = ctx.get("nome", "")
    curso = ctx.get("curso_superior", "")
    instituicao = ctx.get("instituicao", "")
    data_conclusao = ctx.get("data_conclusao_superior") or ctx.get("data_colacao")
    carga = ctx.get("carga_horaria", "")

    texto = f"""
Declaramos para os devidos fins que {nome}, concluiu o curso de {curso},
ministrado por {instituicao}, com carga horária de {carga} horas,
tendo concluído em {data_conclusao}.

Esta declaração é emitida para fins legais e comprobatórios.
"""

    return jsonify(success=True, texto=texto.strip())


# ======================== ALIAS ============================
declaracao_alias_bp = Blueprint(
    "declaracao_alias",
    __name__,
    url_prefix="/aluno/declaracoes"
)

@declaracao_alias_bp.get("/view")
def declaracao_view_alias():
    return declaracao_view()

@declaracao_alias_bp.get("/api/data")
def declaracao_api_data_alias():
    return declaracao_api_data()

@declaracao_alias_bp.get("/public")
def declaracao_public_alias():
    return declaracao_public_view()

@declaracao_alias_bp.post("/api/pdf_static")
def declaracao_pdf_static_alias():
    return declaracao_pdf_static()

@declaracao_alias_bp.get("/api/texto")
def declaracao_api_texto_alias():
    return declaracao_api_texto()


# ======================== EXPORT ===========================
__all__ = [
    "declaracao_bp",
    "declaracao_alias_bp"
]