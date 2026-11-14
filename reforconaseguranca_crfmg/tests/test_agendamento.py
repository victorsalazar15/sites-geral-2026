import io
from datetime import date, timedelta

from agendamento.disponibilidade import STATUS_DISPONIVEL, STATUS_FECHADO, STATUS_LOTADO, STATUS_PASSADO, status_dia

CPF_VALIDO = "020.621.616-54"
PDF_BYTES = b"%PDF-1.4 conteudo de teste"
SENHA = "Abcde1!"


def _arquivo(nome):
    return (io.BytesIO(PDF_BYTES), nome)


def _cria_inscricao_concluida(client, senha=SENHA):
    client.post("/servicos/pf/inscricao/passo-00", data={"cpf": CPF_VALIDO, "tipo_inscricao": "farmaceutico"})
    client.post(
        "/servicos/pf/inscricao/passo-01",
        data={
            "nome": "Maria Teste da Silva", "data_nascimento": "20/05/1990", "sexo": "F",
            "nacionalidade": "brasileira", "uf_naturalidade": "MG", "naturalidade": "Belo Horizonte",
            "identidade_rg": "MG-12.345.678", "identidade_data_emissao": "10/01/2010", "uf_identidade": "MG",
            "orgao_emissor": "SSP", "estado_civil": "S", "tipo_sanguineo": "O+", "nome_mae": "Joana da Silva",
            "email": "maria@example.com", "celular": "(31) 99999-8888",
            "senha": senha, "senha_confirmacao": senha,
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


def _login_agendamento(client, cpf=CPF_VALIDO, senha=SENHA):
    return client.post("/agendamento/login", data={"cpf": cpf, "senha": senha})


def _proxima_data_com_status(local_codigo, status_alvo, dias_max=90):
    dia = date.today() + timedelta(days=1)
    for _ in range(dias_max):
        if status_dia(local_codigo, dia) == status_alvo:
            return dia
        dia += timedelta(days=1)
    raise AssertionError(f"nenhuma data com status {status_alvo!r} encontrada em {dias_max} dias")


def test_wizard_sem_login_redireciona(client):
    resp = client.get("/agendamento/")
    assert resp.status_code == 302
    assert "/agendamento/login" in resp.headers["Location"]


def test_login_com_senha_errada_falha(client):
    _cria_inscricao_concluida(client)
    resp = _login_agendamento(client, senha="SenhaErrada1!")
    assert resp.status_code == 200
    assert "inválid" in resp.get_data(as_text=True).lower()


def test_login_libera_acesso_e_preenche_dados(client):
    _cria_inscricao_concluida(client)
    resp = _login_agendamento(client)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/agendamento/")

    body = client.get("/agendamento/").get_data(as_text=True)
    assert "Maria Teste da Silva" in body
    assert "maria@example.com" in body
    assert "020.621.616-54" in body


def test_login_funciona_mesmo_sem_inscricao_concluida(client):
    # decisao do usuario: basta ter senha cadastrada, nao precisa ter
    # concluido a inscricao
    client.post("/servicos/pf/inscricao/passo-00", data={"cpf": CPF_VALIDO, "tipo_inscricao": "farmaceutico"})
    client.post(
        "/servicos/pf/inscricao/passo-01",
        data={
            "nome": "Maria Teste da Silva", "data_nascimento": "20/05/1990", "sexo": "F",
            "nacionalidade": "brasileira", "uf_naturalidade": "MG", "naturalidade": "Belo Horizonte",
            "identidade_rg": "MG-12.345.678", "identidade_data_emissao": "10/01/2010", "uf_identidade": "MG",
            "orgao_emissor": "SSP", "estado_civil": "S", "tipo_sanguineo": "O+", "nome_mae": "Joana da Silva",
            "email": "maria@example.com", "celular": "(31) 99999-8888",
            "senha": SENHA, "senha_confirmacao": SENHA,
        },
    )
    resp = _login_agendamento(client)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/agendamento/")


def test_dias_endpoint_sem_login_401(client):
    resp = client.get("/agendamento/dias?local=bh&ano=2026&mes=7")
    assert resp.status_code == 401


def test_dias_endpoint_valores_validos(client):
    _cria_inscricao_concluida(client)
    _login_agendamento(client)

    hoje = date.today()
    resp = client.get(f"/agendamento/dias?local=bh&ano={hoje.year}&mes={hoje.month}")
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert corpo["ok"] is True
    valores = set(corpo["dias"].values())
    assert valores <= {STATUS_PASSADO, STATUS_FECHADO, STATUS_DISPONIVEL, STATUS_LOTADO}


def test_dia_passado_nao_fica_disponivel():
    ontem = date.today() - timedelta(days=1)
    assert status_dia("bh", ontem) == STATUS_PASSADO


def test_domingo_fica_fechado():
    hoje = date.today()
    proximo_domingo = hoje + timedelta(days=(6 - hoje.weekday()) % 7 or 7)
    assert status_dia("bh", proximo_domingo) == STATUS_FECHADO


def test_natal_fica_fechado():
    natal = date(date.today().year, 12, 25)
    if natal <= date.today():
        natal = date(natal.year + 1, 12, 25)
    assert status_dia("bh", natal) == STATUS_FECHADO


def test_status_dia_e_estavel_entre_chamadas():
    dia = date.today() + timedelta(days=10)
    assert status_dia("bh", dia) == status_dia("bh", dia)


def test_horarios_endpoint_vazio_em_dia_lotado(client):
    _cria_inscricao_concluida(client)
    _login_agendamento(client)

    dia_lotado = _proxima_data_com_status("bh", STATUS_LOTADO)
    resp = client.get(f"/agendamento/horarios?local=bh&data={dia_lotado.isoformat()}")
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True, "horarios": []}


def test_confirmar_cria_agendamento_e_mostra_confirmacao(client, app):
    _cria_inscricao_concluida(client)
    _login_agendamento(client)

    dia_disponivel = _proxima_data_com_status("bh", STATUS_DISPONIVEL)
    horarios = client.get(f"/agendamento/horarios?local=bh&data={dia_disponivel.isoformat()}").get_json()["horarios"]
    assert horarios
    assert set(horarios[0].keys()) == {"horario", "guiche"}
    horario_escolhido = horarios[0]["horario"]

    resp = client.post(
        "/agendamento/confirmar",
        data={
            "nome": "Maria Teste da Silva", "email": "maria@example.com", "telefone": "31999998888",
            "numero_inscricao": "", "local": "bh", "servico": "conclusao_inscricao",
            "data": dia_disponivel.isoformat(), "horario": horario_escolhido,
        },
    )
    assert resp.status_code == 302
    assert "/agendamento/confirmacao/" in resp.headers["Location"]

    confirmacao = client.get(resp.headers["Location"]).get_data(as_text=True)
    assert "Agendamento confirmado" in confirmacao
    assert "Belo Horizonte (Sede)" in confirmacao
    assert horario_escolhido in confirmacao

    with app.app_context():
        from db.connection import query_one

        linha = query_one(
            "SELECT * FROM agendamentos WHERE local_codigo = 'bh' AND data_agendamento = ? AND horario = ?",
            (dia_disponivel.isoformat(), horario_escolhido),
        )
        assert linha is not None
        assert linha["guiche"] in ("Guichê 4", "Guichê 5")

    meus = client.get("/agendamento/meus").get_data(as_text=True)
    assert dia_disponivel.strftime("%d/%m/%Y") in meus


def test_confirmar_nao_permite_reservar_o_mesmo_horario_duas_vezes(client, app):
    _cria_inscricao_concluida(client)
    _login_agendamento(client)

    # "leste" tem um unico guiche -- a segunda reserva no mesmo slot tem que falhar
    dia_disponivel = _proxima_data_com_status("leste", STATUS_DISPONIVEL)
    horarios = client.get(f"/agendamento/horarios?local=leste&data={dia_disponivel.isoformat()}").get_json()["horarios"]
    assert horarios
    horario = horarios[0]["horario"]

    dados = {
        "nome": "Maria Teste da Silva", "email": "maria@example.com", "telefone": "31999998888",
        "numero_inscricao": "", "local": "leste", "servico": "conclusao_inscricao",
        "data": dia_disponivel.isoformat(), "horario": horario,
    }

    resp1 = client.post("/agendamento/confirmar", data=dados)
    assert "/agendamento/confirmacao/" in resp1.headers["Location"]

    resp2 = client.post("/agendamento/confirmar", data=dados)
    assert resp2.status_code == 302
    assert "/agendamento/confirmacao/" not in resp2.headers["Location"]

    with app.app_context():
        from db.connection import query_all

        linhas = query_all(
            "SELECT * FROM agendamentos WHERE local_codigo = 'leste' AND data_agendamento = ? AND horario = ?",
            (dia_disponivel.isoformat(), horario),
        )
        assert len(linhas) == 1
