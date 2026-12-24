import os
import tempfile
from pathlib import Path

# Тесты работают с отдельной временной базой и не затрагивают apteka.db.
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["APTEKA_DATABASE_URL"] = f"sqlite:///{Path(_tmp.name) / 'test.db'}"
os.environ["APTEKA_SECRET_KEY"] = "test-key-only-for-automated-tests-0001"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app.seed import ADMIN_EMAIL, ADMIN_PASSWORD


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def login(client, email, password):
    token = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    assert token.status_code == 200
    client.cookies.clear()
    return {"Authorization": f"Bearer {token.json()['access_token']}"}


@pytest.fixture
def make_user(client):
    def _make(email="buyer@example.com"):
        data = {
            "email": email,
            "password": "test-pass-1",
            "full_name": "Тест Тестов",
            "phone": "+77001234567",
        }
        assert client.post("/api/auth/register", json=data).status_code == 201
        return login(client, email, data["password"])

    return _make


@pytest.fixture
def user(make_user):
    return make_user()


@pytest.fixture
def admin(client):
    return login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture
def find(client):
    """Возвращает товар из каталога по названию."""
    return lambda name: client.get("/api/products", params={"q": name}).json()[
        "items"
    ][0]
