from app.core.config import settings
from tests.conftest import auth_headers, login_user, register_user

ADMIN_AUTH = (settings.admin_username, settings.admin_password)


def test_admin_dashboard_requires_auth(client):
    response = client.get("/admin")
    assert response.status_code == 401


def test_admin_dashboard_rejects_wrong_credentials(client):
    response = client.get("/admin", auth=("admin", "wrong-password"))
    assert response.status_code == 401


def test_admin_dashboard_lists_accounts(client):
    register_user(client)
    response = client.get("/admin", auth=ADMIN_AUTH)
    assert response.status_code == 200
    body = response.json() if response.headers["content-type"].startswith("application/json") else response.text
    assert "alice@example.com" in body


def test_admin_can_credit_balance(client):
    user = register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()

    response = client.post(
        f"/admin/accounts/{account['account_number']}/adjust",
        data={"amount": "75.00", "reason": "Bônus de boas-vindas"},
        auth=ADMIN_AUTH,
    )
    assert response.status_code == 200  # followed the redirect back to /admin

    account_after = client.get("/accounts/me", headers=auth_headers(token)).json()
    assert float(account_after["balance"]) == 75.00


def test_admin_cannot_make_balance_negative(client):
    register_user(client)
    token = login_user(client)
    account = client.get("/accounts/me", headers=auth_headers(token)).json()

    response = client.post(
        f"/admin/accounts/{account['account_number']}/adjust",
        data={"amount": "-10.00", "reason": "Correção"},
        auth=ADMIN_AUTH,
    )
    assert response.status_code == 200

    account_after = client.get("/accounts/me", headers=auth_headers(token)).json()
    assert float(account_after["balance"]) == 0.0


def test_admin_adjust_unknown_account_returns_dashboard_with_error(client):
    response = client.post(
        "/admin/accounts/0000000000/adjust",
        data={"amount": "10.00"},
        auth=ADMIN_AUTH,
    )
    assert response.status_code == 200
