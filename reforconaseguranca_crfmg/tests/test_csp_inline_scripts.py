"""Garante que nenhum template tem <script> inline.

O CSP do site (script-src 'self', sem 'unsafe-inline') bloqueia a EXECUCAO
de qualquer <script> sem `src`, mas o navegador ainda insere a tag no DOM
normalmente -- entao o bug so aparece testando num navegador de verdade,
nunca em testes que so fazem requisicoes HTTP. Ja aconteceu duas vezes
(wizard de agendamento e painel admin). Este teste e estatico (le os
arquivos direto, sem precisar do Flask rodando) pra pegar isso de imediato.
"""

import re
from pathlib import Path

SCRIPT_SEM_SRC_RE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>", re.I)
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def test_nenhum_template_tem_script_inline():
    ofensores = []
    for arquivo in TEMPLATES_DIR.rglob("*.html"):
        conteudo = arquivo.read_text(encoding="utf-8")
        for m in SCRIPT_SEM_SRC_RE.finditer(conteudo):
            ofensores.append(f"{arquivo.relative_to(TEMPLATES_DIR)}: {m.group(0)}")

    assert ofensores == [], (
        "Scripts inline nao executam por causa do CSP (script-src 'self') -- "
        "mova o codigo pra um arquivo em static/js/ e referencie com <script src=...>. "
        "Se precisar passar dados do servidor pro JS, use atributos data-* num "
        "elemento existente (ver templates/agendamento/wizard.html).\n" + "\n".join(ofensores)
    )
