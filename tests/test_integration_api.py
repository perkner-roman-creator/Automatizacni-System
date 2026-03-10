import os
import pytest
from fastapi.testclient import TestClient

# Použij in-memory SQLite před načtením aplikace
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.main import app  # noqa: E402
from app.database import Base, engine, SessionLocal, get_db  # noqa: E402

# Inicializace tabulek pro testovací DB
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="function")
def client():
    return TestClient(app)


def test_auth_flow_register_login_me(client):
    # Register
    reg_payload = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "testpass",
        "full_name": "Test User"
    }
    resp = client.post("/api/auth/register", json=reg_payload)
    assert resp.status_code == 200, resp.text

    # Login
    login_resp = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": "testpass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    # /me
    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert me_resp.status_code == 200, me_resp.text
    body = me_resp.json()
    assert body["username"] == "testuser"
    assert body["email"] == "test@example.com"
