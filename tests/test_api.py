import os
import uuid

import pytest
from fastapi.testclient import TestClient

from agentic_pm.api.main import create_app
from agentic_pm.app_store import AppStore
from agentic_pm.auth import create_token
from agentic_pm.config import Settings

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
SECRET = "test-secret-" + "x" * 40
PASSWORD = "correct horse battery"


@pytest.fixture
def client():
    if not DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    store = AppStore(DATABASE_URL, schema=f"api_{uuid.uuid4().hex[:8]}")
    settings = Settings(_env_file=None, jwt_secret=SECRET)
    with TestClient(create_app(settings, store)) as test_client:
        yield test_client
    store.drop_schema()


def register(client, username, password=PASSWORD):
    return client.post("/auth/register", json={"username": username, "password": password})


def login(client, username, password=PASSWORD):
    return client.post("/auth/login", data={"username": username, "password": password})


def auth_headers(client, username):
    register(client, username)
    token = login(client, username).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_then_login_then_me(client):
    assert register(client, "alice").status_code == 201
    response = login(client, "alice")
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    me = client.get("/me", headers={"Authorization": f"Bearer {response.json()['access_token']}"})
    assert me.json()["username"] == "alice"


def test_duplicate_username_is_rejected_case_insensitively(client):
    register(client, "alice")
    assert register(client, "ALICE").status_code == 409


@pytest.mark.parametrize("username", ["ab", "has space", "bad/char", "x" * 40])
def test_invalid_username_is_rejected(client, username):
    assert register(client, username).status_code == 422


def test_short_password_is_rejected(client):
    assert register(client, "alice", "short").status_code == 422


def test_wrong_password_and_unknown_user_get_the_same_error(client):
    register(client, "alice")
    wrong = login(client, "alice", "not the password")
    unknown = login(client, "nobody")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_password_is_stored_hashed(client):
    register(client, "alice")
    _, stored = client.app.state.store.get_credentials("alice")
    assert stored != PASSWORD
    assert stored.startswith("$argon2")


def test_protected_routes_require_a_token(client):
    assert client.get("/me").status_code == 401
    assert client.get("/threads").status_code == 401
    assert client.post("/threads", json={}).status_code == 401


def test_tampered_token_is_rejected(client):
    headers = auth_headers(client, "alice")
    forged = {"Authorization": headers["Authorization"][:-3] + "abc"}
    assert client.get("/me", headers=forged).status_code == 401


def test_expired_token_is_rejected(client):
    user = client.app.state.store.create_user("alice", "x")
    token = create_token(str(user.id), SECRET, expires_minutes=-1)
    assert client.get("/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_signed_with_another_secret_is_rejected(client):
    user = client.app.state.store.create_user("alice", "x")
    token = create_token(str(user.id), "another-secret-" + "y" * 40, expires_minutes=5)
    assert client.get("/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_threads_can_be_created_listed_and_deleted(client):
    headers = auth_headers(client, "alice")
    created = client.post("/threads", json={"title": "Library project"}, headers=headers)
    assert created.status_code == 201
    thread_id = created.json()["id"]
    assert [t["title"] for t in client.get("/threads", headers=headers).json()] == [
        "Library project"
    ]
    assert client.delete(f"/threads/{thread_id}", headers=headers).status_code == 204
    assert client.get("/threads", headers=headers).json() == []


def test_a_user_cannot_see_or_touch_another_users_threads(client):
    alice = auth_headers(client, "alice")
    bob = auth_headers(client, "bob")
    thread_id = client.post("/threads", json={"title": "Secret"}, headers=alice).json()["id"]

    assert client.get("/threads", headers=bob).json() == []
    assert client.get(f"/threads/{thread_id}", headers=bob).status_code == 404
    assert client.delete(f"/threads/{thread_id}", headers=bob).status_code == 404
    assert client.get(f"/threads/{thread_id}", headers=alice).status_code == 200


def test_empty_thread_title_is_rejected(client):
    headers = auth_headers(client, "alice")
    assert client.post("/threads", json={"title": ""}, headers=headers).status_code == 422


def test_app_refuses_to_start_without_a_strong_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_app(Settings(_env_file=None, jwt_secret="short"), AppStore("postgresql://x"))
