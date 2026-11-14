import re
from datetime import timedelta

from app.core.config import settings
from app.core.timezone import now_brazil
from app.models.password_reset_token import PasswordResetToken
from app.models.sub_admin import SubAdmin
from tests.conftest import auth_headers, login_user, register_user

ADMIN_AUTH = (settings.admin_username, settings.admin_password)
TOKEN_RE = re.compile(r"token=([\w\-]+)")


def _trigger_admin_reset(client, account_number):
    response = client.post(f"/admin/accounts/{account_number}/reset-password", auth=ADMIN_AUTH)
    assert response.status_code == 200
    match = TOKEN_RE.search(response.text)
    assert match is not None, response.text
    return match.group(1)


def test_admin_reset_generates_working_link_and_updates_password(client):
    register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()

    raw_token = _trigger_admin_reset(client, account["account_number"])

    response = client.post(
        "/redefinir-senha",
        data={"token": raw_token, "password": "novaSenha456", "password_confirm": "novaSenha456"},
    )
    assert response.status_code == 200
    assert "Senha redefinida" in response.text

    assert client.post("/auth/login", data={"username": "alice@example.com", "password": "novaSenha456"}).status_code == 200
    assert client.post("/auth/login", data={"username": "alice@example.com", "password": "secret123"}).status_code == 401


def test_reset_token_cannot_be_reused(client):
    register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()
    raw_token = _trigger_admin_reset(client, account["account_number"])

    first = client.post(
        "/redefinir-senha", data={"token": raw_token, "password": "novaSenha456", "password_confirm": "novaSenha456"}
    )
    assert "Senha redefinida" in first.text

    second = client.post(
        "/redefinir-senha", data={"token": raw_token, "password": "outraSenha789", "password_confirm": "outraSenha789"}
    )
    assert "inválido ou expirado" in second.text
    # Password from the first (successful) redemption must still be the one that works.
    assert client.post("/auth/login", data={"username": "alice@example.com", "password": "novaSenha456"}).status_code == 200


def test_expired_reset_token_is_rejected(client, db_session):
    register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()
    raw_token = _trigger_admin_reset(client, account["account_number"])

    reset_token = db_session.query(PasswordResetToken).order_by(PasswordResetToken.id.desc()).first()
    reset_token.expires_at = now_brazil().replace(tzinfo=None) - timedelta(hours=1)
    db_session.commit()

    response = client.post(
        "/redefinir-senha", data={"token": raw_token, "password": "novaSenha456", "password_confirm": "novaSenha456"}
    )
    assert "inválido ou expirado" in response.text
    assert client.post("/auth/login", data={"username": "alice@example.com", "password": "secret123"}).status_code == 200


def test_reset_rejects_mismatched_passwords(client):
    register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()
    raw_token = _trigger_admin_reset(client, account["account_number"])

    response = client.post(
        "/redefinir-senha", data={"token": raw_token, "password": "novaSenha456", "password_confirm": "diferente"}
    )
    assert "não conferem" in response.text
    # Original password must still work — nothing was changed.
    assert client.post("/auth/login", data={"username": "alice@example.com", "password": "secret123"}).status_code == 200


def test_reset_rejects_unknown_token(client):
    response = client.post(
        "/redefinir-senha", data={"token": "not-a-real-token", "password": "novaSenha456", "password_confirm": "novaSenha456"}
    )
    assert "inválido ou expirado" in response.text


def test_subadmin_can_reset_only_their_referred_account(client, db_session):
    client.post("/admin/subadmins", data={"username": "carla", "password": "test123", "name": "Carla"}, auth=ADMIN_AUTH)
    code = db_session.query(SubAdmin).filter(SubAdmin.username == "carla").first().referral_code

    client.post(
        "/auth/register",
        json={"name": "Indicado", "email": "indicado@example.com", "password": "secret123", "referral_code": code},
    )
    register_user(client)  # unrelated account, not referred by carla

    token = login_user(client, email="indicado@example.com", password="secret123")
    referred_account = client.get("/accounts/me", headers=auth_headers(token)).json()

    other_token = login_user(client)
    other_account = client.get("/accounts/me", headers=auth_headers(other_token)).json()

    # Carla can reset her own referred account.
    response = client.post(f"/subadmin/accounts/{referred_account['account_number']}/reset-password", auth=("carla", "test123"))
    assert response.status_code == 200
    assert TOKEN_RE.search(response.text) is not None

    # Carla cannot reset an account she didn't refer.
    response = client.post(f"/subadmin/accounts/{other_account['account_number']}/reset-password", auth=("carla", "test123"))
    assert response.status_code == 200
    assert "não encontrada" in response.text


def test_admin_reset_smtp_not_configured_still_returns_link(client):
    # Default test settings have no SMTP configured, so this is the real-world default path.
    register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()

    response = client.post(f"/admin/accounts/{account['account_number']}/reset-password", auth=ADMIN_AUTH)
    assert response.status_code == 200
    assert "email não configurado ou falhou" in response.text
    assert TOKEN_RE.search(response.text) is not None
