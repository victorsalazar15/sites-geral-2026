"""Varre paginas renderizadas procurando <form method="post"> sem token CSRF.

Ja aconteceu duas vezes de um formulario POST ser adicionado sem
FlaskForm/hidden_tag() (ou sem o input escondido manual), causando erro 400
"The CSRF token is missing." em producao. Este teste cobre a pagina inteira
em vez de checar formularios especificos, pra pegar qualquer novo formulario
que apareca sem o token no futuro.
"""

import io
import re

FORM_POST_RE = re.compile(r'<form\b[^>]*\bmethod=["\']post["\'][^>]*>(.*?)</form>', re.I | re.S)

CPF_VALIDO = "020.621.616-54"
PDF_BYTES = b"%PDF-1.4 conteudo de teste"
SENHA_ADMIN = "senha-admin-teste"


def _formularios_post_sem_csrf(html):
    return [
        bloco for bloco in FORM_POST_RE.findall(html)
        if 'name="csrf_token"' not in bloco
    ]


def _arquivo(nome):
    return (io.BytesIO(PDF_BYTES), nome)


def _cria_inscricao_concluida(client, senha=None):
    dados_senha = {"senha": senha, "senha_confirmacao": senha} if senha else {}
    client.post("/servicos/pf/inscricao/passo-00", data={"cpf": CPF_VALIDO, "tipo_inscricao": "farmaceutico"})
    client.post(
        "/servicos/pf/inscricao/passo-01",
        data={
            "nome": "Maria Teste da Silva", "data_nascimento": "20/05/1990", "sexo": "F",
            "nacionalidade": "brasileira", "uf_naturalidade": "MG", "naturalidade": "Belo Horizonte",
            "identidade_rg": "MG-12.345.678", "identidade_data_emissao": "10/01/2010", "uf_identidade": "MG",
            "orgao_emissor": "SSP", "estado_civil": "S", "tipo_sanguineo": "O+", "nome_mae": "Joana da Silva",
            "email": "maria@example.com", "celular": "(31) 99999-8888", **dados_senha,
        },
    )
    client.post(
        "/servicos/pf/inscricao/passo-02",
        data={
            "cep": "30190-120", "logradouro": "Rua Rodrigues Caldas", "numero": "493",
            "bairro": "Santo Agostinho", "cidade": "Belo Horizonte", "uf": "MG",
        },
    )
    client.post("/servicos/pf/inscricao/passo-03", data={"forma_ingresso": "primaria"})
    client.post(
        "/servicos/pf/inscricao/passo-04",
        data={
            "instituicao": "UFMG", "data_colacao_grau": "01/12/2015",
            "uf_instituicao": "MG", "cidade_instituicao": "Belo Horizonte",
        },
    )
    client.post("/servicos/pf/inscricao/passo-05", data={"aceite_veracidade": "y", "aceite_responsabilidade": "y"})
    client.post(
        "/servicos/pf/inscricao/anexos",
        data={
            "rg_frente": _arquivo("rg_frente.pdf"),
            "rg_verso": _arquivo("rg_verso.pdf"),
            "cpf_arquivo": _arquivo("cpf.pdf"),
            "titulo_eleitor": _arquivo("titulo.pdf"),
            "diploma": [_arquivo("diploma.pdf")],
            "historico": [_arquivo("historico.pdf")],
        },
        content_type="multipart/form-data",
    )


def test_pagina_status_sem_formularios_post_sem_csrf(client):
    _cria_inscricao_concluida(client)
    html = client.get("/servicos/pf/inscricao/concluido").get_data(as_text=True)
    assert _formularios_post_sem_csrf(html) == []


def test_agendamento_wizard_sem_formularios_post_sem_csrf(client, app):
    senha = "Abcde1!"
    _cria_inscricao_concluida(client, senha=senha)
    client.post("/agendamento/login", data={"cpf": CPF_VALIDO, "senha": senha})

    app.config["WTF_CSRF_ENABLED"] = True
    html = client.get("/agendamento/").get_data(as_text=True)
    assert _formularios_post_sem_csrf(html) == []


def test_agendamento_meus_sem_formularios_post_sem_csrf(client, app):
    senha = "Abcde1!"
    _cria_inscricao_concluida(client, senha=senha)
    client.post("/agendamento/login", data={"cpf": CPF_VALIDO, "senha": senha})

    app.config["WTF_CSRF_ENABLED"] = True
    html = client.get("/agendamento/meus").get_data(as_text=True)
    assert _formularios_post_sem_csrf(html) == []


def test_admin_dashboard_sem_formularios_post_sem_csrf(client, app):
    _cria_inscricao_concluida(client)
    client.post("/admin/login", data={"senha": SENHA_ADMIN})
    html = client.get("/admin/").get_data(as_text=True)
    assert _formularios_post_sem_csrf(html) == []


def test_admin_detalhe_sem_formularios_post_sem_csrf_com_etapa_aberta(client, app):
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]

    client.post("/admin/login", data={"senha": SENHA_ADMIN})

    # os formularios que usam FlaskForm.hidden_tag() (situacao/protocolo) so
    # emitem o input de csrf_token quando WTF_CSRF_ENABLED esta ligado --
    # conftest.py desliga isso pra simplificar os outros testes, entao aqui
    # ligamos de volta so pra esta requisicao GET (nao afeta os POSTs de
    # setup acima, que ja rodaram) pra checar o HTML como sai em producao.
    app.config["WTF_CSRF_ENABLED"] = True
    html = client.get(f"/admin/inscricao/{inscricao_id}").get_data(as_text=True)
    assert _formularios_post_sem_csrf(html) == []


def test_admin_detalhe_sem_formularios_post_sem_csrf_com_etapa_confirmada(client, app):
    # confirma a etapa pra fazer aparecer o botao "Desfazer" e o form de
    # "proxima etapa" -- caminhos condicionais que so renderizam nesse estado
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]
        andamento_id = query_one("SELECT id FROM andamentos WHERE inscricao_id = ?", (inscricao_id,))["id"]

    client.post("/admin/login", data={"senha": SENHA_ADMIN})
    client.post(f"/admin/inscricao/{inscricao_id}/andamento/confirmar/{andamento_id}")

    app.config["WTF_CSRF_ENABLED"] = True
    html = client.get(f"/admin/inscricao/{inscricao_id}").get_data(as_text=True)
    assert _formularios_post_sem_csrf(html) == []
