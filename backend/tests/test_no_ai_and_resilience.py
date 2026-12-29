"""Tests for Phase 2: no-AI answers without an API key, caching, cap counting, and providers/status."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.llm.base import LLMTimeoutError
from app.main import create_app
from tests.conftest import MockLLMProvider


def test_no_ai_answers_work_with_no_api_key(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-key-no-ai-1234567890",
        gemini_api_key="",
        gemini_model="",
        gemini_fallback_model="",
        llm_startup_check=False,
        daily_call_cap=25,
    )
    app = create_app(settings=cfg)
    with TestClient(app) as tc:
        ds = tc.post("/api/v1/datasets/sample").json()
        ds_id = ds["id"]

        # Row count
        r_rows = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "How many rows in orders?"}).json()
        assert r_rows["status"] == "answer"
        assert r_rows["answered_without_ai"] is True
        assert r_rows["llm_calls"] == 0
        assert r_rows["rows"][0]["row_count"] == 240

        # Column count
        r_cols = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "How many columns in customers?"}).json()
        assert r_cols["status"] == "answer"
        assert r_cols["answered_without_ai"] is True
        assert r_cols["rows"][0]["column_count"] >= 4

        # Column names & types
        r_types = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "List the column types for products"}).json()
        assert r_types["status"] == "answer"
        assert r_types["answered_without_ai"] is True
        assert any(row["column"] == "category" for row in r_types["rows"])

        # Distinct values
        r_dist = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Distinct values of category in products"}).json()
        assert r_dist["status"] == "answer"
        assert r_dist["answered_without_ai"] is True
        assert r_dist["row_count"] >= 2

        # Null counts
        r_null = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Null counts in orders"}).json()
        assert r_null["status"] == "answer"
        assert r_null["answered_without_ai"] is True

        # Min / Max / Sum / Average
        r_avg = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Average total_amount in orders"}).json()
        assert r_avg["status"] == "answer"
        assert r_avg["answered_without_ai"] is True

        # Top N values
        r_top = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Top 3 values of city in customers"}).json()
        assert r_top["status"] == "answer"
        assert r_top["answered_without_ai"] is True
        assert 1 <= r_top["row_count"] <= 3

        # Simple group-by total: "total X by Y"
        r_grp = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "total total_amount by status"}).json()
        assert r_grp["status"] == "answer"
        assert r_grp["answered_without_ai"] is True
        assert r_grp["row_count"] >= 1

        # Simple exact-value filter
        r_flt = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "orders where status is delivered"}).json()
        assert r_flt["status"] == "answer"
        assert r_flt["answered_without_ai"] is True
        assert r_flt["row_count"] >= 1

        # Rule-based clarification + resolution without AI
        r_clar = tc.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Who is my best customer?"}).json()
        assert r_clar["status"] == "clarification"
        assert r_clar["llm_calls"] == 0
        opt = r_clar["terms"][0]["options"][0]
        r_res = tc.post(
            f"/api/v1/datasets/{ds_id}/clarify",
            json={
                "pending_id": r_clar["pending_id"],
                "selections": [{"term": "best customer", "option_id": opt["id"], "label": opt["label"], "definition": opt["definition"]}],
            },
        ).json()
        assert r_res["status"] == "answer"
        assert r_res["answered_without_ai"] is True
        assert r_res["llm_calls"] == 0

        # Quota never consumed by no-AI answers
        q = tc.get("/api/v1/quota").json()
        assert q["cap"] == 25
        assert q["used_today"] == 0
        assert q["remaining"] == 25


def test_demo_mode_applies_only_to_sample_dataset(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-demo-mode-1234567890",
        gemini_api_key="",
        gemini_model="",
        llm_startup_check=False,
        demo_mode=True,
    )
    app = create_app(settings=cfg)
    with TestClient(app) as tc:
        # Sample dataset gets labeled demo answer
        ds_sample = tc.post("/api/v1/datasets/sample").json()["id"]
        demo_resp = tc.post(
            f"/api/v1/datasets/{ds_sample}/ask",
            json={"question": "Show monthly revenue trend"},
        ).json()
        assert demo_resp["status"] == "answer"
        assert demo_resp["demo_answer"] is True
        assert demo_resp["llm_calls"] == 0

        # Uploaded CSV must NEVER use demo mode
        up = tc.post(
            "/api/v1/datasets/upload",
            files={"files": ("my_sales.csv", b"month,amount\n2025-01,100\n2025-02,200\n", "text/csv")},
        ).json()
        up_resp = tc.post(
            f"/api/v1/datasets/{up['id']}/ask",
            json={"question": "Show monthly revenue trend"},
        ).json()
        assert up_resp["demo_answer"] is False
        assert up_resp["status"] == "error"
        assert up_resp["error_code"] == "LLM_NOT_CONFIGURED"


def test_only_successful_llm_calls_count_toward_daily_cap_and_cache_works(
    client: TestClient, mock_llm: MockLLMProvider
) -> None:
    ds_id = client.post("/api/v1/datasets/sample").json()["id"]

    # Failing call must NOT consume daily quota
    mock_llm.queue(LLMTimeoutError("The AI is not responding."))
    err_resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "Compare monthly revenue growth"},
    ).json()
    assert err_resp["status"] == "error"
    assert err_resp["error_code"] == "TIMEOUT"
    assert "not responding" in err_resp["message"].lower()
    assert client.get("/api/v1/quota").json()["used_today"] == 0

    # Successful call consumes quota and populates cache
    mock_llm.queue(
        {"is_ambiguous": False, "terms": []},
        {
            "sql": "SELECT city, COUNT(*) AS n FROM customers GROUP BY city ORDER BY n DESC",
            "explanation": "Customer count by city.",
            "assumptions": [],
            "confidence": 0.9,
            "unanswerable": False,
            "unanswerable_reason": "",
        },
    )
    ok_resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "Customer count by city"},
    ).json()
    assert ok_resp["status"] == "answer"
    assert ok_resp["cached"] is False
    used_after_ok = client.get("/api/v1/quota").json()["used_today"]
    assert used_after_ok == 2

    # Repeated question hits cache with 0 LLM calls
    cached_resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "Customer count by city"},
    ).json()
    assert cached_resp["status"] == "answer"
    assert cached_resp["cached"] is True
    assert cached_resp["llm_calls"] == 0
    assert client.get("/api/v1/quota").json()["used_today"] == used_after_ok


def test_providers_status_endpoint_exposes_no_secrets(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-status-1234567890",
        gemini_api_key="super-secret-do-not-expose",
        gemini_model="gemini-test-a",
        gemini_fallback_model="gemini-test-b",
        gemini_fallback_model_2="",
        llm_startup_check=False,
    )
    app = create_app(settings=cfg)
    with TestClient(app) as tc:
        res = tc.get("/api/v1/providers/status")
        assert res.status_code == 200
        body = res.json()
        assert body["provider"] == "gemini"
        assert body["configured"] is True
        assert len(body["models"]) == 2
        assert "super-secret-do-not-expose" not in res.text

