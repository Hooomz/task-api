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
    db_file = tmp_path / "test_tasks.db"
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


def _auth_headers(
    client: TestClient,
    email: str,
    password: str = "strongpassword123",
) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": password})
    login = client.post("/auth/login", data={"username": email, "password": password})
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_tasks_require_authentication(client: TestClient) -> None:
    assert client.get("/tasks").status_code == 401
    assert client.post("/tasks", json={"title": "Test"}).status_code == 401


def test_task_crud_and_filter(client: TestClient) -> None:
    headers = _auth_headers(client, "user1@example.com")

    create_res = client.post(
        "/tasks",
        json={"title": "Write tests", "description": "Cover CRUD endpoints"},
        headers=headers,
    )
    assert create_res.status_code == 201
    created = create_res.json()
    task_id = created["id"]
    assert created["completed"] is False

    list_res = client.get("/tasks", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    patch_res = client.patch(
        f"/tasks/{task_id}",
        json={"completed": True},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["completed"] is True

    open_tasks = client.get("/tasks", params={"completed": False}, headers=headers)
    assert open_tasks.status_code == 200
    assert len(open_tasks.json()) == 0

    done_tasks = client.get("/tasks", params={"completed": True}, headers=headers)
    assert done_tasks.status_code == 200
    assert len(done_tasks.json()) == 1

    delete_res = client.delete(f"/tasks/{task_id}", headers=headers)
    assert delete_res.status_code == 204

    after_delete = client.get(f"/tasks/{task_id}", headers=headers)
    assert after_delete.status_code == 404


def test_users_cannot_access_other_users_tasks(client: TestClient) -> None:
    headers_a = _auth_headers(client, "owner_a@example.com")
    headers_b = _auth_headers(client, "owner_b@example.com")

    task = client.post("/tasks", json={"title": "Private task"}, headers=headers_a).json()
    task_id = task["id"]

    assert client.get(f"/tasks/{task_id}", headers=headers_b).status_code == 404
    patch_res = client.patch(f"/tasks/{task_id}", json={"title": "Hacked"}, headers=headers_b)
    assert patch_res.status_code == 404
    assert client.delete(f"/tasks/{task_id}", headers=headers_b).status_code == 404