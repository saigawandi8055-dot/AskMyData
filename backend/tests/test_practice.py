"""Practice regression tests: validate AI evidence; preserve existing study endpoints."""
from __future__ import annotations

import json
from typing import Any

from fastapi.testclient import TestClient

from app.llm.base import LLMServiceUnavailableError
from app.services.practice import validate_questions
from app.services.study_extract import StudyChunk

TEXT = "Binary numbers use two digits, 0 and 1. A logic gate is a circuit that performs a logical operation."


def candidate(ref: str) -> dict[str, Any]:
    return {
        "question": "Which component performs a logical operation?",
        "options": ["logic gate", "monitor", "battery", "speaker"],
        "correct_index": 0,
        "explanation": "A logic gate applies a logical rule to its input and produces an output.",
        "memory_tip": "A gate represents a logical decision.",
        "topic": "Logic gates",
        "ref": ref,
        "quote": "A logic gate is a circuit that performs a logical operation.",
    }


def test_discards_fake_and_ambiguous_questions() -> None:
    good = candidate("Page 1")
    wrong_ref = candidate("Page 99")
    wrong_answer = {**good, "question": "Which device does the operation?", "correct_index": 2}
    duplicate_options = {**good, "question": "What component does the operation?", "options": ["logic gate", "Logic gate ", "battery", "speaker"]}
    fabricated_quote = {**good, "question": "Which logic device handles signals?", "quote": "A logic gate is an electronic computer."}
    result = validate_questions(json.dumps({"questions": [wrong_ref, wrong_answer, duplicate_options, fabricated_quote, good, good]}),
                                [StudyChunk("Page 1", 1, "Logic", TEXT)], 5)
    assert len(result) == 1
    assert result[0].correct_index is not None
    assert result[0].options[result[0].correct_index] == "logic gate"
    assert result[0].quote in TEXT


def test_practice_keeps_partial_after_bounded_repair_and_document_ownership(client, mock_llm) -> None:
    upload = client.post("/api/v1/study/upload", data={"pasted_text": TEXT, "title": "Logic notes"})
    assert upload.status_code == 201
    doc = upload.json()
    doc_id = doc["id"]
    original = client.get(f"/api/v1/study/{doc_id}").json()
    source = doc["chunks"][0]
    mock_llm.queue({"questions": [candidate(source["ref"])]}, {"questions": [candidate(source["ref"])]})
    quota_before = client.get("/api/v1/quota").json()["used_today"]
    response = client.post(f"/api/v1/practice/{doc_id}/generate", json={"count": 5, "difficulty": "foundation"})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "mcq"
    assert len(body["questions"]) == 1
    assert "1 of 5" in body["notice"]
    assert len(mock_llm.calls) == 2
    assert client.get("/api/v1/quota").json()["used_today"] == quota_before + 2
    assert client.get(f"/api/v1/study/{doc_id}").json() == original
    with TestClient(client.app) as other:
        denied = other.post(f"/api/v1/practice/{doc_id}/generate", json={"count": 5})
        assert denied.status_code == 403
    assert len(mock_llm.calls) == 2


def test_fallback_does_not_invent_choices(client, mock_llm) -> None:
    doc = client.post("/api/v1/study/upload", data={"pasted_text": TEXT, "title": "Logic"}).json()
    mock_llm.queue(LLMServiceUnavailableError())
    res = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"count": 5})
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "recall"
    assert body["questions"]
    assert all(not q["options"] and q["correct_index"] is None and q["quote"] in TEXT for q in body["questions"])
    assert len(mock_llm.calls) == 1


def test_unmatched_topic_makes_no_model_call(client, mock_llm) -> None:
    doc = client.post("/api/v1/study/upload", data={"pasted_text": TEXT}).json()
    response = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"topic": "photosynthesis", "count": 5})
    assert response.status_code == 200
    assert not response.json()["questions"]
    assert not mock_llm.calls


def test_reserves_existing_assistant_quota(client, mock_llm) -> None:
    doc = client.post("/api/v1/study/upload", data={"pasted_text": TEXT}).json()
    # Set the test container to a small daily cap, then use all but two calls.
    container = client.app.state.container
    container.quota.daily_cap = 3
    session_id = container.db.fetch_one(
        "SELECT owner_session_id FROM study_documents WHERE id = ?", (doc["id"],)
    )["owner_session_id"]
    container.quota.consume(session_id, 2)
    response = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"count": 5})
    assert response.status_code == 200
    assert response.json()["mode"] == "recall"
    assert "reserved" in response.json()["notice"]
    assert not mock_llm.calls


def test_ten_questions_topped_up_without_duplicates(client, mock_llm) -> None:
    facts = [
        ("Binary", "two digits"), ("Decimal", "ten digits"),
        ("Hexadecimal", "sixteen symbols"), ("Octal", "eight digits"),
        ("NOT", "inverts its input"), ("OR", "at least one true input"),
        ("AND", "all inputs true"), ("XOR", "unequal inputs"),
        ("NAND", "inverted AND"), ("NOR", "inverted OR"),
    ]
    text = " ".join(f"{term} represents {phrase}." for term, phrase in facts)
    doc = client.post("/api/v1/study/upload", data={"pasted_text": text, "title": "Logic notes"}).json()
    ref = doc["chunks"][0]["ref"]
    questions = [
        {**candidate(ref), "question": f"Which description fits {term}?",
         "options": [phrase, "incorrect one", "incorrect two", "incorrect three"],
         "quote": f"{term} represents {phrase}.", "topic": term}
        for term, phrase in facts
    ]
    mock_llm.queue({"questions": questions[:3]},
                   {"questions": [questions[0], *questions[3:]]})
    res = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"count": 10})
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "mcq"
    assert body["requested_count"] == 10
    assert len(body["questions"]) == 10
    assert len({q["id"] for q in body["questions"]}) == 10
    assert json.loads(mock_llm.calls[1][1])["count"] == 7
    assert len(json.loads(mock_llm.calls[1][1])["already_accepted"]) == 3

    mock_llm.queue({"questions": questions})
    res = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"count": 10})
    assert len(res.json()["questions"]) == 10
    assert len(mock_llm.calls) == 3  # no retry when the first response meets the count


def test_repair_failure_keeps_valid_questions(client, mock_llm) -> None:
    doc = client.post("/api/v1/study/upload", data={"pasted_text": TEXT}).json()
    mock_llm.queue({"questions": [candidate(doc["chunks"][0]["ref"])]}, LLMServiceUnavailableError())
    response = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"count": 10})
    assert response.status_code == 200
    assert response.json()["mode"] == "mcq"
    assert len(response.json()["questions"]) == 1
    assert "1 of 10" in response.json()["notice"]


def test_repair_respects_quota_reserve(client, mock_llm) -> None:
    doc = client.post("/api/v1/study/upload", data={"pasted_text": TEXT}).json()
    container = client.app.state.container
    container.quota.daily_cap = 6
    session_id = container.db.fetch_one(
        "SELECT owner_session_id FROM study_documents WHERE id = ?", (doc["id"],)
    )["owner_session_id"]
    container.quota.consume(session_id, 3)
    mock_llm.queue({"questions": [candidate(doc["chunks"][0]["ref"])]})
    response = client.post(f"/api/v1/practice/{doc['id']}/generate", json={"count": 10})
    assert response.json()["mode"] == "mcq"
    assert len(mock_llm.calls) == 1
    assert "reserved" in response.json()["notice"]
