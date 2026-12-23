import asyncio
import os

import pytest
from sqlalchemy import event

from conftest import create_account, get_token, register_user
from src.models.transaction import Transaction


@pytest.mark.asyncio
async def test_register_login_and_password_is_not_returned(client):
    user = await register_user(client, "ANA@Example.com")
    assert user["email"] == "ana@example.com"
    assert "password" not in user
    assert "password_hash" not in user

    token = await get_token(client)
    assert token
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert (await client.get("/docs")).status_code == 200


@pytest.mark.asyncio
async def test_invalid_credentials_and_missing_bearer_are_rejected(client):
    await register_user(client)
    bad_login = await client.post(
        "/api/v1/auth/login",
        data={"username": "ana@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    assert (await client.get("/api/v1/accounts")).status_code == 401


@pytest.mark.asyncio
async def test_accounts_are_scoped_to_authenticated_user(client):
    await register_user(client)
    token_a = await get_token(client)
    own_account = await create_account(client, token_a)

    await register_user(client, "bia@example.com")
    token_b = await get_token(client, "bia@example.com")
    other_account = await create_account(client, token_b)

    listed = await client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {token_a}"})
    assert [item["id"] for item in listed.json()] == [own_account["id"]]
    assert listed.json()[0]["balance"] == "0.00"

    other_headers = {"Authorization": f"Bearer {token_a}"}
    account_response = await client.get(f"/api/v1/accounts/{other_account['id']}", headers=other_headers)
    deposit_response = await client.post(
        f"/api/v1/accounts/{other_account['id']}/deposits",
        json={"amount": "1.00"},
        headers=other_headers,
    )
    statement_response = await client.get(
        f"/api/v1/accounts/{other_account['id']}/transactions", headers=other_headers
    )
    assert account_response.status_code == 404
    assert deposit_response.status_code == 404
    assert statement_response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("amount", ["0", "-1.00", "1.001"])
async def test_rejects_nonpositive_or_overprecision_amounts(client, amount):
    await register_user(client)
    token = await get_token(client)
    account = await create_account(client, token)

    response = await client.post(
        f"/api/v1/accounts/{account['id']}/deposits",
        json={"amount": amount},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
    statement = await client.get(
        f"/api/v1/accounts/{account['id']}/transactions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert statement.json() == []


@pytest.mark.asyncio
async def test_deposit_and_withdrawal_update_balance_and_history(client):
    await register_user(client)
    token = await get_token(client)
    account = await create_account(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    deposit = await client.post(
        f"/api/v1/accounts/{account['id']}/deposits",
        json={"amount": "80.25"},
        headers=headers,
    )
    assert deposit.status_code == 201
    assert deposit.json()["amount"] == "80.25"
    assert deposit.json()["balance_after"] == "80.25"
    assert deposit.json()["type"] == "deposit"

    withdrawal = await client.post(
        f"/api/v1/accounts/{account['id']}/withdrawals",
        json={"amount": "20.10"},
        headers=headers,
    )
    assert withdrawal.status_code == 201
    assert withdrawal.json()["balance_after"] == "60.15"
    assert withdrawal.json()["type"] == "withdraw"

    account_response = await client.get(f"/api/v1/accounts/{account['id']}", headers=headers)
    assert account_response.json()["balance"] == "60.15"


@pytest.mark.asyncio
async def test_withdrawal_above_balance_is_rejected_without_history_change(client):
    await register_user(client)
    token = await get_token(client)
    account = await create_account(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.post(
        f"/api/v1/accounts/{account['id']}/withdrawals",
        json={"amount": "0.01"},
        headers=headers,
    )
    assert response.status_code == 409
    balance = await client.get(f"/api/v1/accounts/{account['id']}", headers=headers)
    statement = await client.get(f"/api/v1/accounts/{account['id']}/transactions", headers=headers)
    assert balance.json()["balance"] == "0.00"
    assert statement.json() == []


@pytest.mark.asyncio
async def test_statement_is_newest_first_and_paginated(client):
    await register_user(client)
    token = await get_token(client)
    account = await create_account(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    for amount in ("1.00", "2.00", "3.00"):
        result = await client.post(
            f"/api/v1/accounts/{account['id']}/deposits",
            json={"amount": amount},
            headers=headers,
        )
        assert result.status_code == 201

    first_page = await client.get(
        f"/api/v1/accounts/{account['id']}/transactions?limit=2&offset=0", headers=headers
    )
    second_page = await client.get(
        f"/api/v1/accounts/{account['id']}/transactions?limit=2&offset=2", headers=headers
    )
    assert [row["amount"] for row in first_page.json()] == ["3.00", "2.00"]
    assert [row["amount"] for row in second_page.json()] == ["1.00"]


@pytest.mark.asyncio
async def test_failed_transaction_rolls_back_balance_and_ledger(client):
    await register_user(client)
    token = await get_token(client)
    account = await create_account(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    def fail_insert(*args, **kwargs):
        raise RuntimeError("simulated persistence failure")

    event.listen(Transaction, "before_insert", fail_insert)
    try:
        failed = await client.post(
            f"/api/v1/accounts/{account['id']}/deposits",
            json={"amount": "10.00"},
            headers=headers,
        )
    finally:
        event.remove(Transaction, "before_insert", fail_insert)

    assert failed.status_code == 500
    balance = await client.get(f"/api/v1/accounts/{account['id']}", headers=headers)
    statement = await client.get(f"/api/v1/accounts/{account['id']}/transactions", headers=headers)
    assert balance.json()["balance"] == "0.00"
    assert statement.json() == []


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL", "").startswith("postgresql+asyncpg://"),
    reason="Set TEST_DATABASE_URL to an isolated PostgreSQL test database to exercise row locking.",
)
async def test_concurrent_withdrawals_never_overdraw(client):
    await register_user(client)
    token = await get_token(client)
    account = await create_account(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        f"/api/v1/accounts/{account['id']}/deposits",
        json={"amount": "10.00"},
        headers=headers,
    )
    path = f"/api/v1/accounts/{account['id']}/withdrawals"
    responses = await asyncio.gather(
        client.post(path, json={"amount": "7.00"}, headers=headers),
        client.post(path, json={"amount": "7.00"}, headers=headers),
    )

    assert sorted(response.status_code for response in responses) == [201, 409]
    balance = await client.get(f"/api/v1/accounts/{account['id']}", headers=headers)
    assert balance.json()["balance"] == "3.00"
