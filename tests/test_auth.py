import os
from collections.abc import Generator
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_bootstrap.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from task_api.database import Base, get_db
from task_api.main import app


@pytest.fixture
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_auth.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        class_=Session,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_and_login(client: TestClient) -> None:
    register_res = client.post(
        "/auth/register",
        json={"email": "alice@example.com", "password": "strongpassword123"},
    )
    assert register_res.status_code == 201
    user_data = register_res.json()
    assert user_data["email"] == "alice@example.com"
    assert user_data["is_active"] is True
    assert "hashed_password" not in user_data

    login_res = client.post(
        "/auth/login",
        data={"username": "alice@example.com", "password": "strongpassword123"},
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    payload = {"email": "dup@example.com", "password": "strongpassword123"}
    first = client.post("/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/auth/register", json=payload)
    assert second.status_code == 409


def test_login_invalid_credentials_returns_401(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"email": "bob@example.com", "password": "strongpassword123"},
    )
    res = client.post(
        "/auth/login",
        data={"username": "bob@example.com", "password": "wrongpassword"},
    )
    assert res.status_code == 401