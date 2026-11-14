import io

CPF_VALIDO = "020.621.616-54"
PDF_BYTES = b"%PDF-1.4 conteudo de teste"


def _passo00(client, cpf=CPF_VALIDO, tipo="farmaceutico"):
    return client.post("/servicos/pf/inscricao/passo-00", data={"cpf": cpf, "tipo_inscricao": tipo})


def _dados_passo01(**overrides):
    dados = {
        "nome": "Maria Teste da Silva",
        "data_nascimento": "20/05/1990",
        "sexo": "F",
        "nacionalidade": "brasileira",
        "uf_naturalidade": "MG",
        "naturalidade": "Belo Horizonte",
        "identidade_rg": "MG-12.345.678",
        "identidade_data_emissao": "10/01/2010",
        "uf_identidade": "MG",
        "orgao_emissor": "SSP",
        "estado_civil": "S",
        "tipo_sanguineo": "O+",
        "nome_mae": "Joana da Silva",
        "email": "maria@example.com",
        "celular": "(31) 99999-8888",
    }
    dados.update(overrides)
    return dados


def _dados_passo02(**overrides):
    dados = {
        "cep": "30190-120", "logradouro": "Rua Rodrigues Caldas", "numero": "493",
        "bairro": "Santo Agostinho", "cidade": "Belo Horizonte", "uf": "MG",
    }
    dados.update(overrides)
    return dados


def _avanca_ate_anexos(client, **overrides_passo01):
    _passo00(client)
    client.post("/servicos/pf/inscricao/passo-01", data=_dados_passo01(**overrides_passo01))
    client.post("/servicos/pf/inscricao/passo-02", data=_dados_passo02())
    client.post("/servicos/pf/inscricao/passo-03", data={"forma_ingresso": "primaria"})
    client.post(
        "/servicos/pf/inscricao/passo-04",
        data={
            "instituicao": "UFMG", "data_colacao_grau": "01/12/2015",
            "uf_instituicao": "MG", "cidade_instituicao": "Belo Horizonte",
        },
    )
    client.post(
        "/servicos/pf/inscricao/passo-05",
        data={"aceite_veracidade": "y", "aceite_responsabilidade": "y"},
    )


def _arquivo(nome, conteudo=PDF_BYTES):
    return (io.BytesIO(conteudo), nome)


def test_passo00_cria_rascunho_e_redireciona(client):
    resp = _passo00(client)
    assert resp.status_code == 302
    assert "/passo-01" in resp.headers["Location"]
    with client.session_transaction() as sess:
        assert sess.get("inscricao_uid")


def test_passo00_cpf_invalido_nao_cria_rascunho(client):
    resp = _passo00(client, cpf="111.111.111-11")
    assert resp.status_code == 400
    with client.session_transaction() as sess:
        assert not sess.get("inscricao_uid")


def test_nao_pode_pular_etapas(client):
    _passo00(client)
    # tenta acessar o passo 3 direto, sem preencher o passo 1
    resp = client.get("/servicos/pf/inscricao/passo-03")
    assert resp.status_code == 302
    assert "/passo-01" in resp.headers["Location"]


def test_passo01_persiste_dados_e_avanca(client):
    _passo00(client)
    resp = client.post("/servicos/pf/inscricao/passo-01", data=_dados_passo01())
    assert resp.status_code == 302
    assert "/passo-02" in resp.headers["Location"]


def test_xss_payload_e_escapado_ao_re_renderizar(client):
    _passo00(client)
    payload = "<script>alert(1)</script>"
    client.post("/servicos/pf/inscricao/passo-01", data=_dados_passo01(nome=payload))

    resp = client.get("/servicos/pf/inscricao/passo-01")
    body = resp.get_data(as_text=True)
    assert payload not in body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body


def test_passo03_a_passo05_avancam_ate_anexos(client):
    _passo00(client)
    client.post("/servicos/pf/inscricao/passo-01", data=_dados_passo01())
    client.post("/servicos/pf/inscricao/passo-02", data=_dados_passo02())

    resp = client.post("/servicos/pf/inscricao/passo-03", data={"forma_ingresso": "primaria"})
    assert resp.status_code == 302 and "/passo-04" in resp.headers["Location"]

    resp = client.post(
        "/servicos/pf/inscricao/passo-04",
        data={"instituicao": "UFMG", "data_colacao_grau": "01/12/2015", "uf_instituicao": "MG", "cidade_instituicao": "Belo Horizonte"},
    )
    assert resp.status_code == 302 and "/passo-05" in resp.headers["Location"]

    resp = client.post("/servicos/pf/inscricao/passo-05", data={"aceite_veracidade": "y", "aceite_responsabilidade": "y"})
    assert resp.status_code == 302 and "/anexos" in resp.headers["Location"]


def test_passo05_exige_os_dois_aceites(client):
    _passo00(client)
    client.post("/servicos/pf/inscricao/passo-01", data=_dados_passo01())
    client.post("/servicos/pf/inscricao/passo-02", data=_dados_passo02())
    client.post("/servicos/pf/inscricao/passo-03", data={"forma_ingresso": "primaria"})
    client.post(
        "/servicos/pf/inscricao/passo-04",
        data={"instituicao": "UFMG", "data_colacao_grau": "01/12/2015", "uf_instituicao": "MG", "cidade_instituicao": "Belo Horizonte"},
    )

    # so aceita uma das duas declaracoes
    resp = client.post("/servicos/pf/inscricao/passo-05", data={"aceite_veracidade": "y"})
    assert resp.status_code == 200


def test_anexos_exige_os_6_documentos_obrigatorios(client, app):
    _avanca_ate_anexos(client)

    resp = client.post(
        "/servicos/pf/inscricao/anexos",
        data={
            "rg_frente": _arquivo("rg_frente.pdf"),
            "rg_verso": _arquivo("rg_verso.pdf"),
            "cpf_arquivo": _arquivo("cpf.pdf"),
            "titulo_eleitor": _arquivo("titulo.pdf"),
            "diploma": [_arquivo("diploma.pdf")],
            # falta "historico"
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "histórico" in body.lower() or "Histórico" in body


def test_fluxo_completo_ate_concluido(client, app):
    _avanca_ate_anexos(client)

    resp = client.post(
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
    assert resp.status_code == 302
    assert "/concluido" in resp.headers["Location"]

    with app.app_context():
        from db.connection import query_all, query_one

        cpf_digits = "02062161654"
        row = query_one("SELECT * FROM inscricoes WHERE cpf = ?", (cpf_digits,))
        assert row["concluida"] == 1
        assert row["passo_atual"] == 6
        assert row["situacao"] == "pendente"

        uploads = query_all("SELECT * FROM uploads WHERE inscricao_id = ?", (row["id"],))
        tipos = {u["tipo_documento"] for u in uploads}
        assert tipos == {"rg_frente", "rg_verso", "cpf", "titulo_eleitor", "diploma", "historico"}

        andamentos = query_all("SELECT * FROM andamentos WHERE inscricao_id = ?", (row["id"],))
        assert len(andamentos) == 1
        assert andamentos[0]["concluido"] == 0
        assert row["protocolo"] and row["protocolo"].startswith("PF-")
        assert row["concluida_em"] is not None
        assert row["prazo_estimado_dias"] == 5

    resp = client.get("/servicos/pf/inscricao/concluido")
    body = resp.get_data(as_text=True)
    assert "Maria Teste da Silva" in body
    assert "020.621.616-54" in body
    assert "20/05/1990" in body
    assert "Aguardando análise do CRF/MG" in body
    assert "Em análise" in body
    assert "5 dias úteis" in body
    assert "rg_frente.pdf" in body


def test_concluido_sem_sessao_redireciona(client):
    resp = client.get("/servicos/pf/inscricao/concluido")
    assert resp.status_code == 302
    assert "/passo-00" in resp.headers["Location"]


def test_login_apos_concluida_mostra_status(client):
    _avanca_ate_anexos(client, senha="Abcde1!", senha_confirmacao="Abcde1!")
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

    with client.session_transaction() as sess:
        sess.clear()  # simula acesso posterior, sem sessao ativa

    resp = _passo00(client)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]

    resp = client.post(
        f"/servicos/pf/inscricao/login?cpf={CPF_VALIDO}", data={"cpf": CPF_VALIDO, "senha": "Abcde1!"}
    )
    assert resp.status_code == 302
    assert "/status" in resp.headers["Location"]

    resp = client.get("/servicos/pf/inscricao/status")
    assert resp.status_code == 200
    assert "Maria Teste da Silva" in resp.get_data(as_text=True)


def test_cep_proxy_retorna_endereco(client, monkeypatch):
    monkeypatch.setattr(
        "inscricao.routes.busca_cep",
        lambda cep: {"logradouro": "Rua Teste", "bairro": "Centro", "cidade": "Belo Horizonte", "uf": "MG"},
    )
    resp = client.get("/servicos/pf/inscricao/cep/30190120")
    assert resp.status_code == 200
    assert resp.get_json() == {
        "ok": True, "logradouro": "Rua Teste", "bairro": "Centro", "cidade": "Belo Horizonte", "uf": "MG",
    }


def test_cep_proxy_no_encontrado(client, monkeypatch):
    monkeypatch.setattr("inscricao.routes.busca_cep", lambda cep: None)
    resp = client.get("/servicos/pf/inscricao/cep/00000000")
    assert resp.status_code == 404
    assert resp.get_json() == {"ok": False}


def test_upload_com_conteudo_falso_e_rejeitado(client):
    _avanca_ate_anexos(client)

    conteudo_falso = b"isto nao e um pdf de verdade, apenas texto qualquer"
    resp = client.post(
        "/servicos/pf/inscricao/anexos",
        data={
            "rg_frente": (io.BytesIO(conteudo_falso), "rg_frente.pdf"),
            "rg_verso": _arquivo("rg_verso.pdf"),
            "cpf_arquivo": _arquivo("cpf.pdf"),
            "titulo_eleitor": _arquivo("titulo.pdf"),
            "diploma": [_arquivo("diploma.pdf")],
            "historico": [_arquivo("historico.pdf")],
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400


def test_cpf_sem_senha_ainda_retoma_direto_sem_login(client):
    _passo00(client)  # cria rascunho, ainda sem senha
    resp = _passo00(client)  # digita o mesmo CPF de novo
    assert resp.status_code == 302
    assert "/passo-01" in resp.headers["Location"]


def test_cpf_com_senha_exige_login_para_retomar(client):
    _passo00(client)
    client.post("/servicos/pf/inscricao/passo-01", data=_dados_passo01(senha="Abcde1!", senha_confirmacao="Abcde1!"))

    with client.session_transaction() as sess:
        sess.clear()  # simula um novo acesso, sem sessao ativa

    resp = _passo00(client)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]

    # senha errada nao retoma
    resp = client.post("/servicos/pf/inscricao/login", data={"cpf": CPF_VALIDO, "senha": "SenhaErrada1!"})
    assert resp.status_code == 200
    assert "inválid" in resp.get_data(as_text=True).lower()

    # senha certa retoma no passo em que parou
    resp = client.post(
        f"/servicos/pf/inscricao/login?cpf={CPF_VALIDO}", data={"cpf": CPF_VALIDO, "senha": "Abcde1!"}
    )
    assert resp.status_code == 302
    assert "/passo-02" in resp.headers["Location"]


def test_noindex_ligado_por_padrao(client):
    resp = client.get("/servicos/pf/inscricao/passo-00")
    assert resp.headers.get("X-Robots-Tag") == "noindex, nofollow, noarchive"

    resp = client.get("/robots.txt")
    assert resp.status_code == 200
    assert "Disallow: /" in resp.get_data(as_text=True)
