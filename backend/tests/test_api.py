"""Tests for TTL cleanup, caching, rate limits, daily quota, and API endpoints (feedback, exports, metrics)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.app_db import AppDatabase, utcnow_iso
from app.services.cleanup import cleanup_expired_datasets
from app.services.rate_limit import SlidingWindowRateLimiter
from tests.conftest import MockLLMProvider


def test_ttl_cleanup_deletes_expired_only(tmp_path: Path) -> None:
    db = AppDatabase(tmp_path / "app.sqlite")
    expired_db = tmp_path / "expired.sqlite"
    fresh_db = tmp_path / "fresh.sqlite"
    expired_db.write_bytes(b"sqlite")
    fresh_db.write_bytes(b"sqlite")

    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    future = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    db.execute(
        "INSERT INTO datasets (id, owner_session_id, name, source_type, db_path, schema_json, schema_hash, created_at, expires_at) VALUES (?, 'g:1', 'Old', 'upload', ?, '[]', 'a', ?, ?)",
        ("ds_old", str(expired_db), utcnow_iso(), past),
    )
    db.execute(
        "INSERT INTO datasets (id, owner_session_id, name, source_type, db_path, schema_json, schema_hash, created_at, expires_at) VALUES (?, 'g:1', 'New', 'upload', ?, '[]', 'b', ?, ?)",
        ("ds_new", str(fresh_db), utcnow_iso(), future),
    )

    deleted = cleanup_expired_datasets(db)
    assert deleted == 1
    assert not expired_db.exists()
    assert fresh_db.exists()
    assert db.fetch_one("SELECT id FROM datasets WHERE id = 'ds_new'") is not None


def test_rate_limiter_enforces_rpm() -> None:
    limiter = SlidingWindowRateLimiter(requests_per_minute=2)
    limiter.check("s1")
    limiter.check("s1")
    try:
        limiter.check("s1")
        raise AssertionError("Expected RateLimitExceeded")
    except Exception as exc:
        assert "Rate limit" in str(exc)


def test_full_api_flow_upload_feedback_export_metrics(client: TestClient, mock_llm: MockLLMProvider) -> None:
    assert client.get("/api/v1/health").json()["status"] == "ok"

    csv_data = b"city,revenue,order_date\nNew York,500,2024-01-01\nBoston,300,2024-02-01\n"
    up = client.post(
        "/api/v1/datasets/upload",
        files=[("files", ("sales.csv", csv_data, "text/csv"))],
        data={"name": "Mini Sales"},
    )
    assert up.status_code == 201
    ds_id = up.json()["id"]

    # Quality & relationships
    assert client.get(f"/api/v1/datasets/{ds_id}/quality").status_code == 200

    # Ask
    mock_llm.queue(
        {"is_ambiguous": False, "terms": []},
        {
            "sql": "SELECT city, SUM(revenue) AS total_rev FROM sales GROUP BY city ORDER BY total_rev DESC",
            "explanation": "Revenue summed by city.",
            "assumptions": [],
            "confidence": 0.9,
            "unanswerable": False,
            "unanswerable_reason": "",
        },
    )
    ask = client.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Revenue by city"}).json()
    assert ask["status"] == "answer"
    hist_id = ask["history_id"]

    # Feedback (correct saves verified query)
    fb = client.post(
        f"/api/v1/datasets/{ds_id}/feedback",
        json={"history_id": hist_id, "verdict": "correct", "note": "Spot on"},
    ).json()
    assert fb["verified_saved"] is True

    # Wrong feedback appears in /feedback/wrong
    client.post(
        f"/api/v1/datasets/{ds_id}/feedback",
        json={"history_id": hist_id, "verdict": "wrong", "note": "Testing review queue"},
    )
    wrong = client.get("/api/v1/feedback/wrong", params={"dataset_id": ds_id}).json()
    assert len(wrong) == 1

    # Exports
    assert client.get(f"/api/v1/datasets/{ds_id}/export/{hist_id}?fmt=csv").status_code == 200
    assert client.get(f"/api/v1/datasets/{ds_id}/export/{hist_id}?fmt=html").status_code == 200
    pdf_resp = client.get(f"/api/v1/datasets/{ds_id}/export/{hist_id}?fmt=pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    # History, quota, metrics
    assert len(client.get(f"/api/v1/datasets/{ds_id}/history").json()) == 1
    assert client.get("/api/v1/quota").json()["used_today"] == 2
    metrics = client.get("/api/v1/metrics").json()
    assert metrics["answers_total"] == 1
    assert metrics["verified_queries_total"] == 1
    assert metrics["wrong_feedback_total"] == 1

    # Glossary API CRUD
    g_create = client.post(
        f"/api/v1/datasets/{ds_id}/glossary",
        json={"term": "big city", "definition": "city with revenue > 400"},
    )
    assert g_create.status_code == 201
    gid = g_create.json()["id"]
    assert client.put(f"/api/v1/datasets/{ds_id}/glossary/{gid}", json={"definition": "revenue > 350"}).status_code == 200
    assert client.delete(f"/api/v1/datasets/{ds_id}/glossary/{gid}").status_code == 200
