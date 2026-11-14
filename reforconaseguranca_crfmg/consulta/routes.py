from flask import Blueprint, render_template

from db.connection import query_all, query_one
from security.sanitize import clean_text

from .forms import ConsultaFarmaceuticoForm

bp = Blueprint("consulta", __name__)

# So inscricoes concluidas e com numero de inscricao CRF-MG ja preenchido
# pelo admin aparecem nessa busca publica -- rascunhos (concluida = 0) nunca
# aparecem. A situacao (pendente/deferido/indeferido) do fluxo de analise
# NAO filtra aqui de proposito: o admin so preenche inscricao_crfmg quando
# quer que aquele registro seja publicamente consultavel, independente de em
# que pe esta a analise da inscricao.
_FILTRO_PUBLICO = "concluida = 1 AND inscricao_crfmg IS NOT NULL AND inscricao_crfmg != ''"

LIMITE_RESULTADOS_NOME = 20

# O banco nao tem campo de "titulo" da formacao (ex.: resolucao do curso) nem
# de "tipo de titulacao" -- so guarda instituicao/uf/cidade/data (ver
# `escolaridade` no schema). Como esses dois pedacos nao existem pra
# consultar, ficam fixos aqui (nao inventamos numero de resolucao, que seria
# uma informacao factual verificavel e potencialmente errada).
_TITULO_POR_TIPO = {
    "farmaceutico": "Farmacêutico(a)",
    "tecnico": "Técnico(a) em Análises Clínicas",
}
_TIPO_TITULACAO = "Graduação Universitária"

_SITUACAO_LABEL = {
    "regular": "Regular",
    "deferido": "Deferido",
    "indeferido": "Indeferido",
    "pendente": "Pendente",
}


def _monta_resultado(inscricao):
    escolaridade = query_one("SELECT * FROM escolaridade WHERE inscricao_id = ?", (inscricao["id"],))
    titulacao = None
    if escolaridade:
        titulacao = {
            "titulo": _TITULO_POR_TIPO.get(inscricao["tipo_inscricao"], "Farmacêutico(a)"),
            "tipo": _TIPO_TITULACAO,
            "instituicao": escolaridade["instituicao"],
        }

    # Mesma fonte/regra do Acompanhamento do painel restrito (ver
    # restrito/routes.py) -- o admin escreve/confirma as etapas em
    # admin/detalhe.html e elas aparecem aqui tambem, publicamente.
    andamentos = query_all(
        "SELECT * FROM andamentos WHERE inscricao_id = ? ORDER BY id", (inscricao["id"],)
    )
    total_etapas = len(andamentos)
    etapas_concluidas = sum(1 for item in andamentos if item["concluido"])

    return {
        "inscricao_crfmg": inscricao["inscricao_crfmg"],
        "nome": inscricao["nome"],
        "tipo_label": "Farmacêutico(a)" if inscricao["tipo_inscricao"] == "farmaceutico" else "Técnico(a)",
        "situacao": inscricao["situacao"],
        "situacao_label": _SITUACAO_LABEL.get(inscricao["situacao"], "Pendente"),
        "titulacao": titulacao,
        "andamentos": andamentos,
        "total_etapas": total_etapas,
        "etapas_concluidas": etapas_concluidas,
    }


@bp.route("/sociedade/consultar-farmaceutico", methods=["GET", "POST"])
def consultar_farmaceutico():
    form = ConsultaFarmaceuticoForm()
    resultados = []
    buscou = False

    if form.validate_on_submit():
        buscou = True
        valor = clean_text(form.valor_busca.data, 180)

        if form.tipo_busca.data == "inscricao":
            linhas = query_all(
                f"SELECT * FROM inscricoes WHERE {_FILTRO_PUBLICO} AND inscricao_crfmg = ? COLLATE NOCASE",
                (valor,),
            )
        else:
            linhas = query_all(
                f"SELECT * FROM inscricoes WHERE {_FILTRO_PUBLICO} AND nome LIKE ? ORDER BY nome LIMIT ?",
                (f"%{valor}%", LIMITE_RESULTADOS_NOME),
            )

        resultados = [_monta_resultado(linha) for linha in linhas]

    return render_template(
        "consulta/consultar_farmaceutico.html",
        form=form,
        resultados=resultados,
        buscou=buscou,
    )
