import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["JWT_SECRET"] = "test-only-secret-key-with-at-least-32-bytes"
os.environ["CORS_ORIGINS"] = '["http://testserver"]'

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.database import Base, get_session
from src.main import app
from src.models import Account, Transaction, User  # noqa: F401


@pytest.fixture
async def client(tmp_path):
    database_url = os.getenv("TEST_DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    test_engine = create_async_engine(database_url)
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    async def override_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client

    app.dependency_overrides.clear()
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


async def register_user(client: AsyncClient, email: str = "ana@example.com") -> dict:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "uma-senha-forte-123"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def get_token(client: AsyncClient, email: str = "ana@example.com") -> str:
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "uma-senha-forte-123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


async def create_account(client: AsyncClient, token: str, currency: str = "USD") -> dict:
    response = await client.post(
        "/api/v1/accounts",
        json={"currency": currency},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201, response.text
    return response.json()
