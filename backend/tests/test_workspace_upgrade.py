"""Regression checks for workspace previews, restored results and contextual queries."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import MockLLMProvider


def _upload(client: TestClient) -> str:
    response = client.post(
        "/api/v1/datasets/upload",
        files=[("files", ("sales.csv", b"city,revenue\nAustin,48\nBoston,47\nDenver,24\n", "text/csv"))],
    )
    assert response.status_code == 201
    return response.json()["id"]


def _queue(llm: MockLLMProvider, sql: str) -> None:
    llm.queue(
        {"is_ambiguous": False, "terms": []},
        {"sql": sql, "explanation": "Revenue grouped by city.", "assumptions": [],
         "confidence": 0.9, "unanswerable": False, "unanswerable_reason": ""},
    )


def test_preview_and_restored_rows_do_not_consume_ai(client: TestClient, mock_llm: MockLLMProvider) -> None:
    ds = _upload(client)
    root = f"/api/v1/datasets/{ds}"
    preview = client.get(root + "/preview", params={"table": "sales"})
    assert preview.status_code == 200
    assert preview.json()["rows"][0] == {"city": "Austin", "revenue": 48}
    assert client.get(root + "/preview", params={"table": 'sales"; DROP TABLE sales;--'}).status_code == 404
    answer = client.post(root + "/ask", json={"question": "How many rows?"}).json()
    assert answer["status"] == "answer" and answer["answered_without_ai"]
    restored = client.get(root + "/conversation").json()
    assert restored[0]["rows"] == answer["rows"]
    assert restored[0]["answered_without_ai"] is True
    assert restored[0]["history_id"] == answer["history_id"]
    assert mock_llm.calls == []


def test_follow_up_context_uses_owned_sql_and_cannot_cross_dataset(client: TestClient, mock_llm: MockLLMProvider) -> None:
    ds = _upload(client)
    root = f"/api/v1/datasets/{ds}"
    _queue(mock_llm, "SELECT city, SUM(revenue) AS total FROM sales GROUP BY city")
    answer = client.post(root + "/ask", json={"question": "Revenue by city"}).json()
    assert answer["status"] == "answer"
    _queue(mock_llm, "SELECT SUM(revenue) AS total FROM sales WHERE city = 'Austin'")
    follow = client.post(root + "/ask", json={"question": "Now only Austin", "previous_history_id": answer["history_id"]})
    assert follow.status_code == 200 and follow.json()["status"] == "answer"
    assert follow.json()["rows"] == [{"total": 48}]
    assert "Prior executed query" in mock_llm.calls[-1][1]
    assert "GROUP BY city" in mock_llm.calls[-1][1]
    assert follow.json()["question"] == "Now only Austin"
    other = _upload(client)
    rejected = client.post(f"/api/v1/datasets/{other}/ask", json={"question": "Same", "previous_history_id": answer["history_id"]})
    assert rejected.status_code == 404
    blocked = client.post(root + "/ask", json={"question": "DROP TABLE sales", "previous_history_id": answer["history_id"]})
    assert blocked.json()["status"] == "blocked"


def test_result_follow_up_reuses_owned_answer_without_model_calls(client, mock_llm):
    ds = _upload(client)
    root = f"/api/v1/datasets/{ds}"
    empty = client.post(root + "/ask", json={"question": "result?"}).json()
    assert empty["status"] == "unanswerable"
    original = client.post(root + "/ask", json={"question": "How many rows?"}).json()
    assert original["status"] == "answer"
    quota_before = client.get("/api/v1/quota").json()["remaining"]
    result = client.post(root + "/ask", json={"question": "result?"}).json()
    assert result["status"] == "answer"
    assert result["rows"] == original["rows"]
    assert result["history_id"] == original["history_id"]
    assert result["cached"] and result["llm_calls"] == 0
    assert "No new SQL or AI request" in result["message"]
    assert client.get("/api/v1/quota").json()["remaining"] == quota_before
    assert mock_llm.calls == []
    other = _upload(client)
    response = client.post(f"/api/v1/datasets/{other}/ask", json={"question": "result?", "previous_history_id": original["history_id"]})
    assert response.status_code == 404


def test_suggestions_skip_numeric_period_and_id(client):
    response = client.post("/api/v1/datasets/upload", files=[
        ("files", ("report.csv", b"period,record_id,amount,category\n2021,1,10,A\n2022,2,20,B\n2023,3,30,A\n", "text/csv")),
    ])
    assert response.status_code == 201
    questions = response.json()["example_questions"]
    assert not any("total period" in q or "average period" in q or "total record_id" in q for q in questions)
    assert any("amount" in q for q in questions)
