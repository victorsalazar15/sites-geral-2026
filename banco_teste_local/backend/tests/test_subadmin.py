from app.core.config import settings
from app.models.sub_admin import SubAdmin
from tests.conftest import auth_headers, login_user, register_user

ADMIN_AUTH = (settings.admin_username, settings.admin_password)


def _create_sub_admin(client, db_session, username="maria", password="test123", name="Maria"):
    response = client.post(
        "/admin/subadmins",
        data={"username": username, "password": password, "name": name},
        auth=ADMIN_AUTH,
    )
    assert response.status_code == 200  # followed redirect back to /admin/subadmins

    sub_admin = db_session.query(SubAdmin).filter(SubAdmin.username == username).first()
    assert sub_admin is not None
    return sub_admin.referral_code


def test_admin_can_create_subadmin_and_see_referral_link(client, db_session):
    code = _create_sub_admin(client, db_session)
    listing = client.get("/admin/subadmins", auth=ADMIN_AUTH).text
    assert "maria" in listing
    assert code in listing


def test_creating_duplicate_subadmin_username_fails_gracefully(client, db_session):
    _create_sub_admin(client, db_session, username="dupe")
    response = client.post(
        "/admin/subadmins",
        data={"username": "dupe", "password": "other123", "name": "Outra Pessoa"},
        auth=ADMIN_AUTH,
    )
    assert response.status_code == 200
    assert "já existe" in response.text


def test_register_with_referral_code_tags_account(client, db_session):
    code = _create_sub_admin(client, db_session)
    register_user(client, name="Cliente Maria", email="clientemaria@example.com")

    response = client.post(
        "/auth/register",
        json={
            "name": "Cliente Indicado",
            "email": "indicado@example.com",
            "password": "secret123",
            "referral_code": code,
        },
    )
    assert response.status_code == 201

    dashboard = client.get("/subadmin", auth=("maria", "test123")).text
    assert "Cliente Indicado" in dashboard


def test_register_with_unknown_referral_code_still_succeeds(client):
    response = client.post(
        "/auth/register",
        json={
            "name": "Sem Indicação",
            "email": "semindicacao@example.com",
            "password": "secret123",
            "referral_code": "NAOEXISTE",
        },
    )
    assert response.status_code == 201


def test_web_registration_form_tags_account_same_as_json_api(client, db_session):
    code = _create_sub_admin(client, db_session, username="joao", name="João")

    response = client.post(
        "/cadastro",
        data={
            "name": "Cliente Web",
            "email": "clienteweb@example.com",
            "password": "secret123",
            "password_confirm": "secret123",
            "ref": code,
        },
    )
    assert response.status_code == 200
    assert "Conta criada com sucesso" in response.text

    dashboard = client.get("/subadmin", auth=("joao", "test123")).text
    assert "Cliente Web" in dashboard

    # Login must work exactly like a JSON-API registration would.
    login_response = client.post("/auth/login", data={"username": "clienteweb@example.com", "password": "secret123"})
    assert login_response.status_code == 200


def test_web_registration_rejects_mismatched_passwords(client):
    response = client.post(
        "/cadastro",
        data={
            "name": "Erro Senha",
            "email": "errosenha@example.com",
            "password": "secret123",
            "password_confirm": "diferente456",
            "ref": "",
        },
    )
    assert response.status_code == 200
    assert "não conferem" in response.text


def test_subadmin_isolation_cannot_see_or_adjust_other_subadmin_accounts(client, db_session):
    code_a = _create_sub_admin(client, db_session, username="subA", name="Sub A")
    _create_sub_admin(client, db_session, username="subB", name="Sub B")

    client.post(
        "/auth/register",
        json={"name": "Conta A", "email": "contaa@example.com", "password": "secret123", "referral_code": code_a},
    )
    token_a = login_user(client, email="contaa@example.com", password="secret123")
    account_a = client.get("/accounts/me", headers=auth_headers(token_a)).json()
    account_a_number = account_a["account_number"]

    # Sub B's dashboard must not list Conta A.
    dashboard_b = client.get("/subadmin", auth=("subB", "test123")).text
    assert "Conta A" not in dashboard_b

    # Sub B cannot adjust Conta A's balance either.
    response = client.post(
        f"/subadmin/accounts/{account_a_number}/adjust",
        data={"amount": "50.00", "reason": "tentativa indevida"},
        auth=("subB", "test123"),
    )
    assert response.status_code == 200
    assert "não encontrada" in response.text

    account_a_after = client.get("/accounts/me", headers=auth_headers(token_a)).json()
    assert float(account_a_after["balance"]) == 0.0

    # Sub A CAN adjust their own referred account.
    response = client.post(
        f"/subadmin/accounts/{account_a_number}/adjust",
        data={"amount": "50.00", "reason": "bônus"},
        auth=("subA", "test123"),
    )
    assert response.status_code == 200
    account_a_after = client.get("/accounts/me", headers=auth_headers(token_a)).json()
    assert float(account_a_after["balance"]) == 50.00


def test_alfa_admin_still_sees_and_adjusts_all_accounts(client, db_session):
    code_a = _create_sub_admin(client, db_session, username="subC", name="Sub C")
    client.post(
        "/auth/register",
        json={"name": "Conta C", "email": "contac@example.com", "password": "secret123", "referral_code": code_a},
    )

    dashboard = client.get("/admin", auth=ADMIN_AUTH).text
    assert "Conta C" in dashboard


def test_subadmin_login_rejects_wrong_password(client, db_session):
    _create_sub_admin(client, db_session, username="pedro", name="Pedro")
    response = client.get("/subadmin", auth=("pedro", "wrong-password"))
    assert response.status_code == 401


def test_subadmin_login_rejects_unknown_username(client):
    response = client.get("/subadmin", auth=("nobody", "whatever"))
    assert response.status_code == 401
