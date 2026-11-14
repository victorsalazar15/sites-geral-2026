import io

CPF_VALIDO = "020.621.616-54"
PDF_BYTES = b"%PDF-1.4 conteudo de teste"
SENHA_ADMIN = "senha-admin-teste"  # definida em conftest.py via monkeypatch


def _arquivo(nome):
    return (io.BytesIO(PDF_BYTES), nome)


def _cria_inscricao_concluida(client):
    client.post("/servicos/pf/inscricao/passo-00", data={"cpf": CPF_VALIDO, "tipo_inscricao": "farmaceutico"})
    client.post(
        "/servicos/pf/inscricao/passo-01",
        data={
            "nome": "Maria Teste da Silva", "data_nascimento": "20/05/1990", "sexo": "F",
            "nacionalidade": "brasileira", "uf_naturalidade": "MG", "naturalidade": "Belo Horizonte",
            "identidade_rg": "MG-12.345.678", "identidade_data_emissao": "10/01/2010", "uf_identidade": "MG",
            "orgao_emissor": "SSP", "estado_civil": "S", "tipo_sanguineo": "O+", "nome_mae": "Joana da Silva",
            "email": "maria@example.com", "celular": "(31) 99999-8888",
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
    client.post(
        "/servicos/pf/inscricao/passo-05", data={"aceite_veracidade": "y", "aceite_responsabilidade": "y"}
    )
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


def _login_admin(client, senha=SENHA_ADMIN):
    return client.post("/admin/login", data={"senha": senha})


def test_dashboard_sem_login_redireciona(client):
    resp = client.get("/admin/")
    assert resp.status_code == 302
    assert "/admin/login" in resp.headers["Location"]


def test_login_com_senha_errada_falha(client):
    resp = _login_admin(client, senha="senha-errada")
    assert resp.status_code == 200
    assert "inválida" in resp.get_data(as_text=True).lower()
    with client.session_transaction() as sess:
        assert not sess.get("is_admin")


def test_login_com_senha_certa_libera_acesso(client):
    resp = _login_admin(client)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/admin/")

    resp = client.get("/admin/")
    assert resp.status_code == 200


def test_dashboard_lista_apenas_inscricoes_concluidas(client, app):
    _cria_inscricao_concluida(client)
    with client.session_transaction() as sess:
        sess.pop("inscricao_uid", None)

    _login_admin(client)
    resp = client.get("/admin/")
    assert resp.status_code == 200
    assert "Maria Teste da Silva" in resp.get_data(as_text=True)


def test_confirmar_andamento_adicionar_proxima_e_mudar_situacao(client, app):
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]

    _login_admin(client)

    detalhe = client.get(f"/admin/inscricao/{inscricao_id}")
    assert "Aguardando análise do CRF/MG" in detalhe.get_data(as_text=True)

    with app.app_context():
        from db.connection import query_one

        andamento_id = query_one(
            "SELECT id FROM andamentos WHERE inscricao_id = ? AND concluido = 0", (inscricao_id,)
        )["id"]

    # nao deixa adicionar proxima etapa com a atual ainda aberta
    resp = client.post(
        f"/admin/inscricao/{inscricao_id}/andamento/novo", data={"texto": "Nao deveria entrar"}
    )
    assert resp.status_code == 302

    resp = client.post(f"/admin/inscricao/{inscricao_id}/andamento/confirmar/{andamento_id}")
    assert resp.status_code == 302

    resp = client.post(
        f"/admin/inscricao/{inscricao_id}/andamento/novo",
        data={"texto": "Documentos em análise pela secretaria"},
    )
    assert resp.status_code == 302

    resp = client.post(f"/admin/inscricao/{inscricao_id}/situacao", data={"situacao": "deferido"})
    assert resp.status_code == 302

    detalhe = client.get(f"/admin/inscricao/{inscricao_id}")
    body = detalhe.get_data(as_text=True)
    assert "Documentos em análise pela secretaria" in body
    assert "Deferido" in body

    with app.app_context():
        from db.connection import query_all, query_one

        row = query_one("SELECT situacao FROM inscricoes WHERE id = ?", (inscricao_id,))
        assert row["situacao"] == "deferido"

        andamentos = query_all(
            "SELECT * FROM andamentos WHERE inscricao_id = ? ORDER BY criado_em", (inscricao_id,)
        )
        assert len(andamentos) == 2
        assert andamentos[0]["concluido"] == 1
        assert andamentos[1]["concluido"] == 0


def test_formularios_de_acao_incluem_csrf_token(client, app):
    # regressao: os botoes "Confirmar" e "Sair" ja foram para produção sem o
    # token CSRF (formularios sem FlaskForm/hidden_tag), causando 400 "The
    # CSRF token is missing." Este teste garante que o input escondido
    # continua presente no HTML renderizado.
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]

    _login_admin(client)

    detalhe = client.get(f"/admin/inscricao/{inscricao_id}").get_data(as_text=True)
    assert detalhe.count('name="csrf_token"') >= 2  # confirmar + editar

    dashboard = client.get("/admin/").get_data(as_text=True)
    assert 'name="csrf_token"' in dashboard  # botao "Sair" no topo


def test_editar_andamento_atualiza_texto(client, app):
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]

    _login_admin(client)
    with app.app_context():
        from db.connection import query_one

        andamento_id = query_one("SELECT id FROM andamentos WHERE inscricao_id = ?", (inscricao_id,))["id"]

    resp = client.post(
        f"/admin/inscricao/{inscricao_id}/andamento/editar/{andamento_id}",
        data={"texto": "Aguardando análise do CRF/MG (corrigido)"},
    )
    assert resp.status_code == 302

    body = client.get(f"/admin/inscricao/{inscricao_id}").get_data(as_text=True)
    assert "Aguardando análise do CRF/MG (corrigido)" in body


def test_desconfirmar_so_permite_a_etapa_mais_recente(client, app):
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]

    _login_admin(client)
    with app.app_context():
        from db.connection import query_one

        primeiro_id = query_one("SELECT id FROM andamentos WHERE inscricao_id = ?", (inscricao_id,))["id"]

    client.post(f"/admin/inscricao/{inscricao_id}/andamento/confirmar/{primeiro_id}")
    client.post(f"/admin/inscricao/{inscricao_id}/andamento/novo", data={"texto": "Segunda etapa"})
    with app.app_context():
        from db.connection import query_one

        segundo_id = query_one(
            "SELECT id FROM andamentos WHERE inscricao_id = ? AND concluido = 0", (inscricao_id,)
        )["id"]

    # nao deixa desfazer a primeira etapa -- ja existe uma mais recente
    resp = client.post(f"/admin/inscricao/{inscricao_id}/andamento/desconfirmar/{primeiro_id}")
    assert resp.status_code == 302
    with app.app_context():
        from db.connection import query_one

        assert query_one("SELECT concluido FROM andamentos WHERE id = ?", (primeiro_id,))["concluido"] == 1

    client.post(f"/admin/inscricao/{inscricao_id}/andamento/confirmar/{segundo_id}")

    # a mais recente pode ser desfeita
    resp = client.post(f"/admin/inscricao/{inscricao_id}/andamento/desconfirmar/{segundo_id}")
    assert resp.status_code == 302
    with app.app_context():
        from db.connection import query_one

        row = query_one("SELECT concluido, concluido_em FROM andamentos WHERE id = ?", (segundo_id,))
        assert row["concluido"] == 0
        assert row["concluido_em"] is None


def test_admin_pode_editar_protocolo_e_prazo(client, app):
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]
        protocolo_gerado = query_one("SELECT protocolo FROM inscricoes WHERE id = ?", (inscricao_id,))["protocolo"]
        assert protocolo_gerado.startswith("PF-")

    _login_admin(client)

    resp = client.post(
        f"/admin/inscricao/{inscricao_id}/protocolo",
        data={"protocolo": "PF-CUSTOM-0001", "prazo_estimado_dias": "10"},
    )
    assert resp.status_code == 302

    with app.app_context():
        from db.connection import query_one

        row = query_one("SELECT protocolo, prazo_estimado_dias FROM inscricoes WHERE id = ?", (inscricao_id,))
        assert row["protocolo"] == "PF-CUSTOM-0001"
        assert row["prazo_estimado_dias"] == 10

    body = client.get("/servicos/pf/inscricao/status").get_data(as_text=True)
    assert "PF-CUSTOM-0001" in body
    assert "10 dias úteis" in body


def test_pendencia_aparece_quando_situacao_indeferida(client, app):
    _cria_inscricao_concluida(client)
    with app.app_context():
        from db.connection import execute, query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]
        execute("UPDATE inscricoes SET situacao = 'indeferido' WHERE id = ?", (inscricao_id,))

    body = client.get("/servicos/pf/inscricao/status").get_data(as_text=True)
    assert "status-pendencia" in body
    assert "Aguardando análise do CRF/MG" in body
    assert "Nenhuma pendência registrada" not in body
    assert "Indeferido" in body


def test_status_publico_reflete_mudanca_do_admin(client, app):
    # sessao do proprio candidato ja fica ativa apos a conclusao (nao faz
    # login de novo) -- basta mudar a situacao pelo admin e reconsultar
    _cria_inscricao_concluida(client)

    with app.app_context():
        from db.connection import execute, query_one

        inscricao_id = query_one("SELECT id FROM inscricoes WHERE cpf = ?", ("02062161654",))["id"]
        execute("UPDATE inscricoes SET situacao = 'deferido' WHERE id = ?", (inscricao_id,))

    resp = client.get("/servicos/pf/inscricao/status")
    assert resp.status_code == 200
    assert "Deferido" in resp.get_data(as_text=True)
