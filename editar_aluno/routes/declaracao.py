from __future__ import annotations

from flask import Blueprint, render_template, request, jsonify
from utils.qr_generator import ensure_qr

# ======================== BLUEPRINT ========================
declaracao_bp = Blueprint("declaracao", __name__, url_prefix="/declaracao")

# ======================== REUTILIZAÇÃO =====================
from routes.diplomas import _fetch_user_bundle, _ensure_qr_columns
from db import conectar
from utils.pdf_proteger import proteger_pdf
import shutil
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

# PROCESSA O PDF GERADO, MOVENDO PARA O DIRETÓRIO CORRETO
# E ATUALIZANDO O BANCO DE DADOS (VERSÃO SEGURA)
def _pos_processar_declaracao(user_id: int, numero: str, src_pdf: str):

    doc = "declaracao"
    filename = f"{numero}_{doc}.pdf"
    destino = os.path.join(UPLOAD_DIR, filename)

    print(f"[DECL][PROCESS] src_pdf={src_pdf}", flush=True)
    print(f"[DECL][PROCESS] destino={destino}", flush=True)

    # 🔥 1. GARANTE QUE O PDF EXISTE
    if not os.path.exists(src_pdf) or os.path.getsize(src_pdf) == 0:
        print(f"[DECL][ERRO] PDF NÃO EXISTE OU ESTÁ VAZIO: {src_pdf}", flush=True)
        return

    # 🔥 2. REMOVE APENAS ARQUIVOS ANTIGOS (NÃO REMOVE O ATUAL)
    try:
        for f in os.listdir(UPLOAD_DIR):
            if f.startswith(f"{numero}_{doc}.") and f != filename:
                try:
                    os.remove(os.path.join(UPLOAD_DIR, f))
                    print(f"[DECL][CLEAN] removido antigo: {f}", flush=True)
                except Exception as e:
                    print(f"[DECL][WARN] erro ao remover {f}: {e}", flush=True)
    except Exception as e:
        print(f"[DECL][WARN] erro ao listar diretório: {e}", flush=True)

    # 🔥 3. MOVE OU COPIA O PDF (SEM PERDER O ORIGINAL)
    try:
        if os.path.abspath(src_pdf) != os.path.abspath(destino):
            try:
                shutil.copy2(src_pdf, destino)
                print(f"[DECL][COPY] copiado para destino", flush=True)
            except Exception as e:
                print(f"[DECL][COPY][fail] tentando mover: {e}", flush=True)
                shutil.move(src_pdf, destino)
                print(f"[DECL][MOVE] movido para destino", flush=True)
        else:
            print(f"[DECL][INFO] src e destino são iguais", flush=True)
    except Exception as e:
        print(f"[DECL][ERRO] falha ao mover/copiar PDF: {e}", flush=True)
        return

    # 🔥 4. CONFIRMA QUE O ARQUIVO FINAL EXISTE
    if not os.path.exists(destino) or os.path.getsize(destino) == 0:
        print(f"[DECL][ERRO] DESTINO NÃO FOI GERADO: {destino}", flush=True)
        return

    # 🔥 5. ATUALIZA BANCO (IGUAL AO DIPLOMA)
    try:
        conn = conectar()
        cur = conn.cursor()

        cur.execute(
            "UPDATE users SET declaracao_conclusao = NULL WHERE id = %s",
            (user_id,)
        )

        cur.execute(
            "UPDATE users SET declaracao_conclusao_inativa = %s WHERE id = %s",
            (filename, user_id)
        )

        conn.commit()
        cur.close()
        conn.close()

        print(f"[DECL][UPLOAD][OK] declaracao_conclusao_inativa = {filename}", flush=True)

    except Exception as e:
        print(f"[DECL][UPLOAD][ERRO] {e}", flush=True)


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

    # 🔥 GARANTE QUE MATRICULA VEM DO BANCO (ANTES DE TUDO)
    if not ctx.get("matricula"):
        try:

            conn = conectar()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("SELECT matricula FROM users WHERE id = %s", (user_id,))
            row = cursor.fetchone()

            cursor.close()
            conn.close()

            if row and row.get("matricula"):
                ctx["matricula"] = row["matricula"]

        except Exception as e:
            print("[DECL][MATRICULA][DB ERRO]:", e)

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

    # 🔥 MONTA CONTEXTO SEGURO (DEPOIS DE TUDO)
    safe_ctx = ctx.copy()

    for k in list(safe_ctx.keys()):
        if safe_ctx[k] is None and k != "matricula":
            del safe_ctx[k]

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

    # 🔥 GARANTE QUE MATRICULA VEM DO BANCO (FORMA CORRETA)
    if not ctx.get("matricula"):
        try:

            conn = conectar()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("SELECT matricula FROM users WHERE id = %s", (user_id,))
            row = cursor.fetchone()

            cursor.close()
            conn.close()

            if row and row.get("matricula"):
                ctx["matricula"] = row["matricula"]

        except Exception as e:
            print("[DECL][MATRICULA][DB ERRO]:", e)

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

    # 🔥 MONTA CONTEXTO SEGURO (SEMPRE NO FINAL)
    safe_ctx = ctx.copy()

    for k in list(safe_ctx.keys()):
        if safe_ctx[k] is None and k != "matricula":
            del safe_ctx[k]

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

        # 🔒 Protege o PDF gerado contra edição
        proteger_pdf(pdf_path)

        try:
            _pos_processar_declaracao(
                user_id=int(user_id),
                numero=numero,
                src_pdf=pdf_path
            )
        except Exception as e:
            print(f"[DECL][warn] pós-processamento falhou: {e}", flush=True)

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