"""Point the app at a temporary SQLite file before it is imported."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_root = Path(tempfile.mkdtemp(prefix="boyar-api-"))
_db = _root / "test.db"
os.environ["DATABASE_URL"] = "sqlite:///" + _db.as_posix()
os.environ["SECRET_KEY"] = "test-secret-key-0123456789"
os.environ["ADMIN_EMAIL"] = "admin@example.com"
os.environ["ADMIN_PASSWORD"] = "Adminpass123"
os.environ["COOKIE_SECURE"] = "false"
os.environ["ENVIRONMENT"] = "test"
os.environ["PUBLIC_PRICES_ENABLED"] = "false"
os.environ["MEDIA_ROOT"] = str(_root / "media")
os.environ["SMTP_HOST"] = ""
os.environ["CORS_ORIGINS"] = "http://testserver"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, email: str, password: str) -> str:
    headers = {}
    if client.cookies.get("session") and client.cookies.get("csrf"):
        headers["X-CSRF-Token"] = client.cookies.get("csrf")
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


def auth(csrf: str, **extra: str) -> dict[str, str]:
    headers = {"X-CSRF-Token": csrf}
    headers.update(extra)
    return headers
