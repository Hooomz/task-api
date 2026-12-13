# Task API

A REST API built with **FastAPI**, **SQLAlchemy 2.0**, **Pydantic v2**, and **JWT** bearer authentication.

## Features

- **User Authentication:** Registration (`POST /auth/register`) with password hashing (`pwdlib`) and login (`POST /auth/login`) issuing signed JWT access tokens (`PyJWT`).
- **Task CRUD & Filtering:** Create, list (with optional `?completed=true|false` filter), inspect, patch, and delete tasks (`GET/POST /tasks`, `GET/PATCH/DELETE /tasks/{id}`).
- **Per-User Ownership Isolation:** Every task belongs to a user (`owner_id`), returning `404` when accessing non-existent or foreign task IDs.
- **Automated Quality Checks:** Linted with `ruff` and tested with `pytest` via GitHub Actions.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn task_api.main:app --reload
```

Interactive API docs are available at `http://127.0.0.1:8000/docs`.

## Docker Usage

```bash
docker build -t task-api .
docker run -d --name task-api \
  -p 8000:8000 \
  -e JWT_SECRET_KEY="replace-with-a-strong-random-secret" \
  -v task-api-data:/data \
  task-api
```

## Development & Testing

```bash
ruff check .
pytest -v
```