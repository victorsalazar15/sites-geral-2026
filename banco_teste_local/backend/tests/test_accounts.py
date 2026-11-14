from tests.conftest import auth_headers, login_user, register_user


def test_new_account_has_zero_balance(client):
    register_user(client)
    token = login_user(client)
    response = client.get("/accounts/me", headers=auth_headers(token))
    assert response.status_code == 200
    body = response.json()
    assert float(body["balance"]) == 0.0
    assert len(body["account_number"]) == 10


def test_deposit_endpoint_no_longer_exists(client):
    register_user(client)
    token = login_user(client)
    response = client.post("/accounts/me/deposit", json={"amount": "100.50"}, headers=auth_headers(token))
    assert response.status_code == 404
