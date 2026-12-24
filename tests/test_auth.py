from app.database import SessionLocal
from app.models import User
from app.seed import DEMO_EMAIL, DEMO_PASSWORD


def test_register_duplicate_email(client, user):
    data = {
        "email": "BUYER@example.com",
        "password": "test-pass-1",
        "full_name": "Другой",
        "phone": "+77001234567",
    }
    assert client.post("/api/auth/register", json=data).status_code == 409


def test_register_invalid_phone(client):
    data = {
        "email": "a@example.com",
        "password": "test-pass-1",
        "full_name": "Имя",
        "phone": "123",
    }
    assert client.post("/api/auth/register", json=data).status_code == 422


def test_role_cannot_be_set_by_user(client):
    data = {
        "email": "a@example.com",
        "password": "test-pass-1",
        "full_name": "Имя",
        "phone": "+77001234567",
        "role": "admin",
    }
    assert client.post("/api/auth/register", json=data).json()["role"] == "customer"


def test_wrong_password(client, user):
    response = client.post(
        "/api/auth/login",
        json={"email": "buyer@example.com", "password": "wrong-pass"},
    )
    assert response.status_code == 401


def test_password_is_hashed(client, user):
    with SessionLocal() as db:
        assert (
            "test-pass-1"
            not in db.query(User)
            .filter_by(email="buyer@example.com")
            .one()
            .password_hash
        )


def test_me_requires_valid_token(client, user):
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get(
            "/api/auth/me", headers={"Authorization": "Bearer bad"}
        ).status_code
        == 401
    )
    assert (
        client.get("/api/auth/me", headers=user).json()["email"]
        == "buyer@example.com"
    )

    demo = {"email": DEMO_EMAIL, "password": DEMO_PASSWORD}
    assert client.post("/api/auth/login", json=demo).status_code == 200
    assert client.get("/api/auth/me").json()["role"] == "customer"
