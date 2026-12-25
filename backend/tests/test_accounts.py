import pytest
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError

@pytest.mark.parametrize("payload,status", [
    ({"id": 7, "role": "manager"}, 200),
    ({"id": 7, "role": "student"}, 403),
    ({"id": 7, "role": "customer"}, 403),
    ({"role": "manager"}, 403),
])
def test_manager_role(api, payload, status):
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=api.create_access_token(payload))
    if status == 200:
        assert api.get_current_manager(credentials) == 7
    else:
        with pytest.raises(HTTPException) as caught:
            api.get_current_manager(credentials)
        assert caught.value.status_code == status

@pytest.mark.parametrize("kind", ["expired", "tampered"])
def test_invalid_token_rejected(api, kind):
    payload = {"id": 7, "role": "manager", "exp": datetime.now(timezone.utc) - timedelta(seconds=1)}
    token = jwt.encode(payload, api.SECRET_KEY if kind == "expired" else "different-secret-at-least-32-characters", algorithm=api.ALGORITHM)
    with pytest.raises(HTTPException) as caught:
        api.get_current_manager(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))
    assert caught.value.status_code == 401

@pytest.mark.parametrize("password", ["abcdefgh!", "12345678!", "abcd12345", "a1!"])
def test_registration_rejects_weak_password(api, password):
    model = getattr(api, "StudentRegister", None) or api.Register
    with pytest.raises(ValidationError):
        model(name="테스트", username="test@example.com", password=password, birth_date="2000-01-01", phone="01012345678")

def test_registration_normalizes_email(api):
    model = getattr(api, "StudentRegister", None) or api.Register
    record = model(name="테스트", username=" TEST@EXAMPLE.COM ", password="Example123!", birth_date="2000-01-01", phone="01012345678")
    assert record.username == "test@example.com"

@pytest.mark.parametrize("phone", ["010-1234-5678", "0212345678", "010123"])
def test_invalid_phone(api, phone):
    model = getattr(api, "StudentRegister", None) or api.Register
    with pytest.raises(ValidationError):
        model(name="테스트", username="test@example.com", password="Example123!", birth_date="2000-01-01", phone=phone)

def test_admin_endpoint_requires_auth(client):
    path = "/admin/students" if any(r.path == "/admin/students" for r in client.app.routes) else "/customers"
    assert client.get(path).status_code in (401, 403)

def test_sensitive_response_is_not_cached(client):
    response = client.post("/register", json={})
    assert response.status_code == 422
    assert "no-store" in response.headers["cache-control"]


def test_reset_password_succeeds_without_birth_date_and_revokes_tokens(api, client, monkeypatch):
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    old_hash = api.password_hasher.hash("OldPass123!")
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT NOT NULL, phone TEXT NOT NULL, password_hash TEXT NOT NULL, updated_at TEXT)"
        ))
        conn.execute(text(
            "CREATE TABLE refresh_tokens (id INTEGER PRIMARY KEY, token_hash TEXT NOT NULL, manager_id INTEGER, student_id INTEGER)"
        ))
        conn.execute(
            text("INSERT INTO students (id, name, username, phone, password_hash) VALUES (1, '홍길동', 'student@example.com', '01012345678', :pw)"),
            {"pw": old_hash},
        )
        conn.execute(text("INSERT INTO refresh_tokens (id, token_hash, student_id) VALUES (1, 'tok1', 1), (2, 'tok2', 2)"))

    monkeypatch.setattr(api, "engine", engine)
    try:
        check_resp = client.post("/reset-password/check-account", json={
            "name": "홍길동",
            "username": " STUDENT@EXAMPLE.COM ",
            "phone": "01012345678",
        })
        assert check_resp.status_code == 200
        assert check_resp.json()["verified"] is True

        reset_resp = client.post("/reset-password", json={
            "name": "홍길동",
            "username": " STUDENT@EXAMPLE.COM ",
            "phone": "01012345678",
            "new_password": "NewPassword1!",
        })
        assert reset_resp.status_code == 200
        assert "no-store" in reset_resp.headers["cache-control"]

        with engine.connect() as conn:
            new_hash = conn.execute(text("SELECT password_hash FROM students WHERE id = 1")).scalar_one()
            remaining_tokens = conn.execute(text("SELECT student_id FROM refresh_tokens ORDER BY id")).scalars().all()

        assert api.password_hasher.verify("NewPassword1!", new_hash)
        assert remaining_tokens == [2]
    finally:
        engine.dispose()


def test_reset_password_returns_404_when_account_not_found(api, client, monkeypatch):
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT NOT NULL, phone TEXT NOT NULL, password_hash TEXT NOT NULL, updated_at TEXT)"
        ))
        conn.execute(text(
            "CREATE TABLE refresh_tokens (id INTEGER PRIMARY KEY, token_hash TEXT NOT NULL, manager_id INTEGER, student_id INTEGER)"
        ))

    monkeypatch.setattr(api, "engine", engine)
    try:
        resp = client.post("/reset-password", json={
            "name": "없는학생",
            "username": "missing@example.com",
            "phone": "01099998888",
            "new_password": "NewPassword1!",
        })
        assert resp.status_code == 404
    finally:
        engine.dispose()

