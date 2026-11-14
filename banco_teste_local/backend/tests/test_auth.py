from tests.conftest import auth_headers, login_user, register_user


def test_register_creates_user_and_account(client):
    user = register_user(client)
    assert user["email"] == "alice@example.com"
    assert "id" in user


def test_register_duplicate_email_fails(client):
    register_user(client)
    response = client.post(
        "/auth/register", json={"name": "Alice 2", "email": "alice@example.com", "password": "other123"}
    )
    assert response.status_code == 400


def test_login_success_returns_token(client):
    register_user(client)
    token = login_user(client)
    assert token

    me = client.get("/accounts/me", headers=auth_headers(token))
    assert me.status_code == 200


def test_login_wrong_password_fails(client):
    register_user(client)
    response = client.post("/auth/login", data={"username": "alice@example.com", "password": "wrongpass"})
    assert response.status_code == 401


def test_access_without_token_fails(client):
    response = client.get("/accounts/me")
    assert response.status_code == 401
