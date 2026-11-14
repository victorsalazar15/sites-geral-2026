# routes/historico_gerar.py
"""
Blueprint NOVO e independente pra geração automática de histórico a partir de um
PDF-modelo por curso. Não toca em routes/diplomas.py nem routes/declaracao.py.

Modelos NÃO são cadastrados por upload: basta colocar o PDF direto na pasta
utils.historico_generator.MODELOS_DIR (na VPS), com o nome do arquivo igual ao
nome do curso. O sistema escaneia essa pasta sozinho.
"""

from __future__ import annotations

import os

from flask import Blueprint, request, jsonify
from werkzeug.utils import secure_filename

from utils.historico_generator import (
    gerar_historico,
    HistoricoGeracaoErro,
    listar_modelos,
    nome_arquivo_modelo,
    MODELOS_DIR,
)

historico_gerar_bp = Blueprint("historico_gerar", __name__, url_prefix="/aluno/historico_gerar")


@historico_gerar_bp.post("/api/gerar")
def api_gerar():
    payload = request.get_json(silent=True) or {}
    user_id = request.form.get("user_id", type=int) or payload.get("user_id")
    modelo_arquivo = (request.form.get("modelo_arquivo") or payload.get("modelo_arquivo") or "").strip() or None
    if not user_id:
        return jsonify(success=False, message="user_id obrigatório"), 400

    try:
        resultado = gerar_historico(int(user_id), modelo_arquivo=modelo_arquivo)
        return jsonify(resultado)
    except HistoricoGeracaoErro as e:
        return jsonify(success=False, message=str(e)), 422
    except Exception as e:
        print(f"[HISTORICO][GERAR][erro] {e}", flush=True)
        return jsonify(success=False, message=f"Erro inesperado: {e}"), 500


@historico_gerar_bp.get("/api/modelos")
def api_listar_modelos():
    """Lista os PDF-modelo encontrados na pasta (só leitura, útil pra conferir o que já foi colocado lá)."""
    return jsonify(success=True, modelos=listar_modelos())


@historico_gerar_bp.post("/api/upload_modelo")
def api_upload_modelo():
    """
    Recebe um PDF-modelo pra um curso que ainda não tem modelo cadastrado (ver
    templates/editar.html, botão que só aparece quando resolver_modelo_curso não
    achou nada pro curso do aluno). Salva já com o nome na convenção oficial, pra
    resolver_modelo_curso()/listar_modelos() reconhecerem sozinhos depois.
    """
    curso_superior = (request.form.get("curso_superior") or "").strip()
    if not curso_superior:
        return jsonify(success=False, message="curso_superior obrigatório"), 400

    arquivo = request.files.get("modelo_pdf")
    if not arquivo or not arquivo.filename:
        return jsonify(success=False, message="Selecione um arquivo PDF."), 400
    if not arquivo.filename.lower().endswith(".pdf"):
        return jsonify(success=False, message="O modelo precisa ser um arquivo PDF."), 400

    nome_arquivo = secure_filename(nome_arquivo_modelo(curso_superior))
    if not nome_arquivo or nome_arquivo == ".pdf":
        return jsonify(success=False, message="Não foi possível determinar o nome do modelo a partir do curso."), 422

    os.makedirs(MODELOS_DIR, exist_ok=True)
    destino = os.path.join(MODELOS_DIR, nome_arquivo)
    if os.path.isfile(destino):
        try:
            os.remove(destino)
        except OSError:
            pass
    arquivo.save(destino)

    return jsonify(success=True, arquivo=nome_arquivo, curso_nome=os.path.splitext(nome_arquivo)[0])


__all__ = ["historico_gerar_bp"]
