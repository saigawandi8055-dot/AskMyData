"""Tests for optional user auth, password hashing, signed tokens, and strict session isolation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.auth import (
    hash_password,
    sign_session_token,
    verify_password,
    verify_session_token,
)
from tests.conftest import MockLLMProvider


def test_password_hashing_and_token_signing() -> None:
    pw = "SuperSecretPass!2026"
    hashed = hash_password(pw)
    assert pw not in hashed
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong", hashed) is False

    tok = sign_session_token({"sid": "u:1", "uid": "1", "guest": False}, "key123", ttl_seconds=60)
    payload = verify_session_token(tok, "key123")
    assert payload is not None and payload["uid"] == "1"
    # Tampered signature rejected
    assert verify_session_token(tok + "tamper", "key123") is None
    assert verify_session_token(tok, "otherkey") is None


def test_session_isolation_between_two_guests(tmp_settings: Settings) -> None:
    app = create_app(settings=tmp_settings, llm_override=MockLLMProvider())
    with TestClient(app) as client_a, TestClient(app) as client_b:
        ds_a = client_a.post("/api/v1/datasets/sample").json()
        # client_b MUST NOT read or delete client_a's dataset
        assert client_b.get(f"/api/v1/datasets/{ds_a['id']}/schema").status_code == 403
        assert client_b.delete(f"/api/v1/datasets/{ds_a['id']}").status_code == 403
        # client_a can access & delete its own
        assert client_a.get(f"/api/v1/datasets/{ds_a['id']}/schema").status_code == 200
        assert client_a.delete(f"/api/v1/datasets/{ds_a['id']}").status_code == 200


def test_register_login_and_persisted_datasets(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "password": "strongpassword123", "name": "Owner"},
    )
    assert reg.status_code == 201
    token = reg.json()["token"]
    assert token

    me = client.get("/api/v1/auth/me").json()
    assert me["email"] == "owner@example.com"
    assert me["is_guest"] is False

    # Dataset created while logged in has no guest TTL expiry
    ds = client.post("/api/v1/datasets/sample").json()
    assert ds["expires_at"] is None

    # Logout reverts to guest
    client.post("/api/v1/auth/logout")
    me_guest = client.get("/api/v1/auth/me").json()
    assert me_guest["is_guest"] is True

    # Login again restores access
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "strongpassword123"},
    )
    assert login.status_code == 200
    assert client.get(f"/api/v1/datasets/{ds['id']}/schema").status_code == 200


def test_data_summary_delete_data_and_delete_account(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "deleter@example.com", "password": "strongpassword123", "name": "Deleter"},
    )
    assert reg.status_code == 201

    ds = client.post("/api/v1/datasets/sample").json()
    client.post(
        f"/api/v1/datasets/{ds['id']}/glossary",
        json={"term": "vip", "definition": "total_amount >= 1000"},
    )

    summary = client.get("/api/v1/auth/data-summary").json()
    assert summary["dataset_count"] == 1
    assert summary["glossary_count"] == 1

    # Delete data only (keeps account)
    del_data = client.delete("/api/v1/auth/data")
    assert del_data.status_code == 200
    assert del_data.json()["deleted_datasets"] == 1
    assert del_data.json()["account_deleted"] is False
    assert client.get("/api/v1/auth/me").json()["is_guest"] is False
    assert client.get("/api/v1/auth/data-summary").json()["dataset_count"] == 0

    # Delete account permanently
    client.post("/api/v1/datasets/sample")
    del_acct = client.delete("/api/v1/auth/me")
    assert del_acct.status_code == 200
    assert del_acct.json()["account_deleted"] is True
    assert client.get("/api/v1/auth/me").json()["is_guest"] is True
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "deleter@example.com", "password": "strongpassword123"},
        ).status_code
        == 401
    )
