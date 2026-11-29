from __future__ import annotations

import pytest
from app import create_app, store


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("VERSION", "test")
    monkeypatch.delenv("API_TOKEN", raising=False)
    store.reset()
    return create_app()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def authed_app(monkeypatch):
    monkeypatch.setenv("VERSION", "test")
    monkeypatch.setenv("API_TOKEN", "secret-token")
    store.reset()
    return create_app()


@pytest.fixture
def authed_client(authed_app):
    return authed_app.test_client()


def test_index(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.get_json()["service"] == "taskflow-api"


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "healthy"
    assert body["version"] == "test"


def test_version(client):
    assert client.get("/version").get_json() == {"version": "test"}


def test_metrics_exposed(client):
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"flask_http_request_total" in resp.data


def test_task_crud_without_auth_when_token_unset(client):
    create = client.post("/api/v1/tasks", json={"title": "write docs"})
    assert create.status_code == 201
    task_id = create.get_json()["id"]

    listed = client.get("/api/v1/tasks").get_json()["tasks"]
    assert any(t["id"] == task_id for t in listed)

    got = client.get(f"/api/v1/tasks/{task_id}")
    assert got.status_code == 200
    assert got.get_json()["done"] is False

    patched = client.patch(f"/api/v1/tasks/{task_id}", json={"done": True})
    assert patched.status_code == 200
    assert patched.get_json()["done"] is True

    deleted = client.delete(f"/api/v1/tasks/{task_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/tasks/{task_id}").status_code == 404


def test_create_task_validation(client):
    resp = client.post("/api/v1/tasks", json={})
    assert resp.status_code == 400

    resp = client.post("/api/v1/tasks", json={"title": "   "})
    assert resp.status_code == 400


def test_write_endpoints_require_token_when_configured(authed_client):
    resp = authed_client.post("/api/v1/tasks", json={"title": "secured"})
    assert resp.status_code == 401

    resp = authed_client.post(
        "/api/v1/tasks",
        json={"title": "secured"},
        headers={"X-API-Token": "wrong"},
    )
    assert resp.status_code == 401

    resp = authed_client.post(
        "/api/v1/tasks",
        json={"title": "secured"},
        headers={"X-API-Token": "secret-token"},
    )
    assert resp.status_code == 201


def test_read_endpoints_do_not_require_token_when_configured(authed_client):
    assert authed_client.get("/api/v1/tasks").status_code == 200


def test_stats(client):
    client.post("/api/v1/tasks", json={"title": "a"})
    task = client.post("/api/v1/tasks", json={"title": "b"}).get_json()
    client.patch(f"/api/v1/tasks/{task['id']}", json={"done": True})

    stats = client.get("/api/v1/tasks/stats").get_json()
    assert stats == {"total": 2, "done": 1, "pending": 1}


def test_boom(client):
    assert client.get("/api/v1/boom").status_code == 500


def test_404_returns_json(client):
    resp = client.get("/nope")
    assert resp.status_code == 404
    assert resp.get_json() == {"error": "not found"}


def test_request_id_header_present(client):
    resp = client.get("/healthz")
    assert "X-Request-ID" in resp.headers
