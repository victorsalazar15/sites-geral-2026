from app.core.config import settings
from tests.conftest import auth_headers, login_user, register_user

ADMIN_AUTH = (settings.admin_username, settings.admin_password)


def fund_account(client, account_number, amount):
    client.post(
        f"/admin/accounts/{account_number}/adjust",
        data={"amount": amount, "reason": "Fundos de teste"},
        auth=ADMIN_AUTH,
    )


def setup_two_users(client):
    register_user(client, name="Alice", email="alice@example.com")
    register_user(client, name="Bob", email="bob@example.com")
    alice_token = login_user(client, email="alice@example.com")
    bob_token = login_user(client, email="bob@example.com")

    alice_account = client.get("/accounts/me", headers=auth_headers(alice_token)).json()
    bob_account = client.get("/accounts/me", headers=auth_headers(bob_token)).json()
    return alice_token, alice_account, bob_token, bob_account


def test_transfer_success_updates_both_balances(client):
    alice_token, alice_account, bob_token, bob_account = setup_two_users(client)
    fund_account(client, alice_account["account_number"], "200.00")

    response = client.post(
        "/transactions/transfer",
        json={"to_account_number": bob_account["account_number"], "amount": "50.00", "description": "Aluguel"},
        headers=auth_headers(alice_token),
    )
    assert response.status_code == 200
    assert response.json()["counterparty_name"] == "Bob"

    alice_after = client.get("/accounts/me", headers=auth_headers(alice_token)).json()
    bob_after = client.get("/accounts/me", headers=auth_headers(bob_token)).json()
    assert float(alice_after["balance"]) == 150.00
    assert float(bob_after["balance"]) == 50.00


def test_transfer_insufficient_funds_fails(client):
    alice_token, alice_account, bob_token, bob_account = setup_two_users(client)

    response = client.post(
        "/transactions/transfer",
        json={"to_account_number": bob_account["account_number"], "amount": "10.00"},
        headers=auth_headers(alice_token),
    )
    assert response.status_code == 400

    alice_after = client.get("/accounts/me", headers=auth_headers(alice_token)).json()
    assert float(alice_after["balance"]) == 0.0


def test_transfer_to_unknown_key_still_debits_sender(client):
    """A key that matches no account in this system is treated like a real Pix to an
    external bank: it's accepted, the money leaves the sender's balance, and the extrato
    shows the typed key since there's no local account to name."""
    alice_token, alice_account, _, _ = setup_two_users(client)
    fund_account(client, alice_account["account_number"], "50.00")

    response = client.post(
        "/transactions/transfer",
        json={"to_account_number": "0000000000", "amount": "10.00"},
        headers=auth_headers(alice_token),
    )
    assert response.status_code == 200
    assert response.json()["to_account_id"] is None
    assert response.json()["counterparty_name"] == "0000000000"

    alice_after = client.get("/accounts/me", headers=auth_headers(alice_token)).json()
    assert float(alice_after["balance"]) == 40.00


def test_transfer_to_unknown_key_shows_typed_recipient_name(client):
    """When the sender types a name for an external key, the extrato and receipt should
    show that name instead of the raw key."""
    alice_token, alice_account, _, _ = setup_two_users(client)
    fund_account(client, alice_account["account_number"], "50.00")

    response = client.post(
        "/transactions/transfer",
        json={"to_account_number": "0000000000", "amount": "10.00", "recipient_name": "Maria Souza"},
        headers=auth_headers(alice_token),
    )
    assert response.status_code == 200
    assert response.json()["to_account_id"] is None
    assert response.json()["counterparty_name"] == "Maria Souza"

    statement = client.get("/transactions/me", headers=auth_headers(alice_token)).json()
    assert statement[0]["counterparty_name"] == "Maria Souza"


def test_transfer_to_own_account_fails(client):
    alice_token, alice_account, _, _ = setup_two_users(client)
    fund_account(client, alice_account["account_number"], "50.00")

    response = client.post(
        "/transactions/transfer",
        json={"to_account_number": alice_account["account_number"], "amount": "10.00"},
        headers=auth_headers(alice_token),
    )
    assert response.status_code == 400


def test_statement_lists_transactions_for_both_parties(client):
    alice_token, alice_account, bob_token, bob_account = setup_two_users(client)
    fund_account(client, alice_account["account_number"], "100.00")
    client.post(
        "/transactions/transfer",
        json={"to_account_number": bob_account["account_number"], "amount": "30.00"},
        headers=auth_headers(alice_token),
    )

    alice_statement = client.get("/transactions/me", headers=auth_headers(alice_token)).json()
    bob_statement = client.get("/transactions/me", headers=auth_headers(bob_token)).json()

    assert len(alice_statement) == 2  # admin adjustment + transfer out
    assert len(bob_statement) == 1  # transfer in
    assert {t["counterparty_name"] for t in alice_statement} == {settings.admin_username, "Bob"}
    assert bob_statement[0]["counterparty_name"] == "Alice"


def test_statement_pagination_limit(client):
    alice_token, alice_account, bob_token, bob_account = setup_two_users(client)
    fund_account(client, alice_account["account_number"], "1000.00")
    for _ in range(5):
        client.post(
            "/transactions/transfer",
            json={"to_account_number": bob_account["account_number"], "amount": "10.00"},
            headers=auth_headers(alice_token),
        )

    response = client.get("/transactions/me?limit=3", headers=auth_headers(alice_token))
    assert response.status_code == 200
    assert len(response.json()) == 3
