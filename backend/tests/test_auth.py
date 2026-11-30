"""Sign up, log in, session lookup and log out through the HTTP API."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi.testclient import TestClient  # noqa: E402

from app import db  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def setup_function():
    db.reset(os.path.join(tempfile.mkdtemp(), "t.db"))


def test_signup_login_me_logout():
    r = client.post("/api/auth/signup", json={"name": "Asha", "phone": "+91 98765 43210", "password": "secret1"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["phone"] == "9876543210"
    assert body["user"]["deviceId"].startswith("user-")

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200 and me.json()["user"]["name"] == "Asha"

    r = client.post("/api/auth/login", json={"phone": "9876543210", "password": "secret1"})
    assert r.status_code == 200
    token = r.json()["token"]

    assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_rejects_bad_input():
    assert (
        client.post("/api/auth/signup", json={"name": "A", "phone": "9876543210", "password": "secret1"}).status_code
        == 400
    )
    assert (
        client.post("/api/auth/signup", json={"name": "Asha", "phone": "12345", "password": "secret1"}).status_code
        == 400
    )
    assert (
        client.post("/api/auth/signup", json={"name": "Asha", "phone": "9876543210", "password": "123"}).status_code
        == 400
    )


def test_duplicate_and_wrong_password():
    ok = {"name": "Ravi", "phone": "9123456780", "password": "secret1"}
    assert client.post("/api/auth/signup", json=ok).status_code == 200
    assert client.post("/api/auth/signup", json=ok).status_code == 409
    bad = client.post("/api/auth/login", json={"phone": "9123456780", "password": "nope123"})
    assert bad.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_google_login_creates_then_reuses_account(monkeypatch):
    from app import auth

    claims = {"sub": "g-123", "email": "asha@example.com", "email_verified": "true", "name": "Asha S"}
    monkeypatch.setattr(auth, "verify_google_token", lambda cred: claims)
    r = client.post("/api/auth/google", json={"credential": "x"})
    assert r.status_code == 200
    user = r.json()["user"]
    assert user["name"] == "Asha S" and user["email"] == "asha@example.com" and user["phone"] is None

    again = client.post("/api/auth/google", json={"credential": "x"}).json()
    assert again["user"]["id"] == user["id"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {again['token']}"})
    assert me.json()["user"]["email"] == "asha@example.com"
    # the placeholder phone can never be used to log in with a password
    assert client.post("/api/auth/login", json={"phone": "g:g-123", "password": ""}).status_code == 401


def test_google_disabled_without_client_id(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert client.get("/api/auth/config").json() == {"googleClientId": None}
    assert client.post("/api/auth/google", json={"credential": "x"}).status_code == 503
