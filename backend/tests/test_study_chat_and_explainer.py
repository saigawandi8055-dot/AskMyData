"""Tests for Study Corner chat, image validation, Basic mode cleanup, citations, and Data Assistant explanation depth."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.llm.base import LLMInvalidKeyError
from app.main import create_app
from app.services.study_extract import StudyChunk
from app.services.study_pipeline import validate_inline_citations
from tests.conftest import MockLLMProvider

_VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
_VALID_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
_VALID_WEBP = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 24


def test_citation_chip_extraction_and_validation() -> None:
    chunks = [
        StudyChunk(
            ref="Slide 1",
            page_number=1,
            title="Smart City Pillars",
            text="Smart cities rely on IoT sensors and open data platforms.",
        ),
        StudyChunk(
            ref="Slide 2",
            page_number=2,
            title="Human City",
            text="Human-centered design prioritizes citizen accessibility.",
        ),
    ]
    raw = (
        "Sensors collect urban metrics [Slide 1, Slide 2]. "
        "Unrelated fabricated ref [Slide 99] should be stripped."
    )
    cleaned, citations = validate_inline_citations(raw, chunks)
    assert "[Slide 1]" in cleaned
    assert "[Slide 2]" in cleaned
    assert "[Slide 99]" not in cleaned
    refs = {c["ref"] for c in citations}
    assert refs == {"Slide 1", "Slide 2"}


def test_study_chat_endpoint_history_focus_and_vision(
    client: TestClient, mock_llm: MockLLMProvider
) -> None:
    up = client.post(
        "/api/v1/study/upload",
        data={
            "pasted_text": (
                "# Chapter 1\n"
                "Supervised learning maps labeled inputs to target outputs.\n"
                "# Chapter 2\n"
                "Unsupervised learning discovers hidden clusters in unlabeled data."
            ),
            "title": "ML Basics",
        },
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    mock_llm.queue(
        "Supervised learning uses labeled examples [Section: Chapter 1]. "
        "Ignore fake ref [Slide 404]."
    )
    chat_res = client.post(
        f"/api/v1/study/{doc_id}/chat",
        json={"message": "Explain supervised learning", "focus_on": "Chapter 1"},
    )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert "labeled examples" in body["answer"]
    assert "[Section: Chapter 1]" in body["answer"]
    assert "[Slide 404]" not in body["answer"]
    assert body["citations"][0]["ref"] == "Section: Chapter 1"
    assert body["llm_calls"] == 1

    # History persisted
    hist = client.get(f"/api/v1/study/{doc_id}/chat")
    assert hist.status_code == 200
    msgs = hist.json()
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"

    # Follow-up with attached valid PNG triggers Gemini Vision image payload
    mock_llm.queue("This diagram illustrates gradient descent steps.")
    img_chat = client.post(
        f"/api/v1/study/{doc_id}/chat",
        data={"message": "Explain this diagram", "focus_on": ""},
        files={"image": ("diagram.png", _VALID_PNG, "image/png")},
    )
    assert img_chat.status_code == 200
    assert "gradient descent" in img_chat.json()["answer"].lower()
    assert len(mock_llm.image_calls[-1]) == 1
    assert mock_llm.image_calls[-1][0][0] == "image/png"

    # Clear history works
    clr = client.delete(f"/api/v1/study/{doc_id}/chat")
    assert clr.status_code == 200
    assert client.get(f"/api/v1/study/{doc_id}/chat").json() == []


def test_study_image_upload_type_and_size_validation(
    client: TestClient, mock_llm: MockLLMProvider
) -> None:
    # Empty image rejected
    r_empty = client.post(
        "/api/v1/study/chat",
        data={"message": "Explain"},
        files={"image": ("empty.png", b"", "image/png")},
    )
    assert r_empty.status_code == 400
    assert r_empty.json()["detail"]["code"] == "STUDY_IMAGE_EMPTY"

    # Spoofed PNG (not real PNG magic bytes) rejected
    r_spoof = client.post(
        "/api/v1/study/chat",
        data={"message": "Explain"},
        files={"image": ("fake.png", b"not-a-real-png-file", "image/png")},
    )
    assert r_spoof.status_code == 400
    assert r_spoof.json()["detail"]["code"] == "STUDY_INVALID_IMAGE"

    # Unsupported extension rejected
    r_ext = client.post(
        "/api/v1/study/chat",
        data={"message": "Explain"},
        files={"image": ("anim.gif", b"GIF89a" + b"\x00" * 16, "image/gif")},
    )
    assert r_ext.status_code == 400
    assert r_ext.json()["detail"]["code"] == "STUDY_UNSUPPORTED_IMAGE"

    # Oversized image (>10MB) rejected
    r_big = client.post(
        "/api/v1/study/chat",
        data={"message": "Explain"},
        files={"image": ("huge.png", _VALID_PNG + b"\x00" * (10 * 1024 * 1024 + 100), "image/png")},
    )
    assert r_big.status_code == 400
    assert r_big.json()["detail"]["code"] == "STUDY_IMAGE_TOO_LARGE"

    # Valid JPEG and WEBP accepted
    mock_llm.queue("JPEG diagram parsed.", "WEBP diagram parsed.")
    r_jpg = client.post(
        "/api/v1/study/chat",
        data={"message": "Explain"},
        files={"image": ("photo.jpg", _VALID_JPEG, "image/jpeg")},
    )
    assert r_jpg.status_code == 200
    r_webp = client.post(
        "/api/v1/study/chat",
        data={"message": "Explain"},
        files={"image": ("chart.webp", _VALID_WEBP, "image/webp")},
    )
    assert r_webp.status_code == 200


def test_study_basic_mode_anti_filler_and_honest_image_gate(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-basic-clean-1234567890",
        gemini_api_key="",
        gemini_model="",
        llm_startup_check=False,
    )
    app = create_app(settings=cfg)
    with TestClient(app) as tc:
        # Image without Gemini key must respond honestly and never fake an answer
        img_res = tc.post(
            "/api/v1/study/chat",
            data={"message": "Explain this chart"},
            files={"image": ("chart.png", _VALID_PNG, "image/png")},
        )
        assert img_res.status_code == 200
        ibody = img_res.json()
        assert ibody["image_requires_gemini"] is True
        assert ibody["llm_calls"] == 0
        assert "gemini" in ibody["answer"].lower()

        # Upload markdown simulating slides with repeating boilerplate & "01 / 17" counters
        notes = (
            "# Urban Mobility\nCS101 Lecture Footer\n01 / 17\n• Public transit lowers urban congestion.\n\n"
            "# Energy Grid\nCS101 Lecture Footer\n02 / 17\n• Smart meters balance peak electricity demand.\n\n"
            "# Water Systems\nCS101 Lecture Footer\n03 / 17\n• Acoustic sensors detect pipe leaks early.\n"
        )
        up = tc.post(
            "/api/v1/study/upload",
            data={"pasted_text": notes, "title": "Smart Infrastructure"},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]

        pts = tc.post(
            f"/api/v1/study/{doc_id}/generate",
            json={"mode": "study", "tab": "important_points"},
        ).json()
        assert pts["basic_mode"] is True
        combined_points = " ".join(it["point"] for it in pts["data"]["items"])
        assert "01 / 17" not in combined_points
        assert "02 / 17" not in combined_points
        assert "CS101 Lecture Footer" not in combined_points
        assert "Public transit lowers urban congestion" in combined_points

        rev = tc.post(
            f"/api/v1/study/{doc_id}/generate",
            json={"mode": "study", "tab": "revision_questions"},
        ).json()
        questions = [it["question"] for it in rev["data"]["items"]]
        assert all("what does slide" not in q.lower() for q in questions)
        assert questions == []
        assert "no artificial questions" in rev["notice"]


def test_data_assistant_explanation_depth_and_brevity_mode(
    client: TestClient, mock_llm: MockLLMProvider
) -> None:
    ds_id = client.post("/api/v1/datasets/sample").json()["id"]

    # 1. Default detailed explanation mode
    mock_llm.queue(
        {"is_ambiguous": False, "terms": []},
        {
            "sql": (
                "SELECT c.city, ROUND(SUM(o.total_amount), 2) AS total_revenue "
                "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                "GROUP BY c.city ORDER BY total_revenue DESC LIMIT 5"
            ),
            "explanation": "Sums order revenue per customer city to identify top regional markets.",
            "assumptions": ["Includes all order statuses."],
            "confidence": 0.94,
            "unanswerable": False,
            "unanswerable_reason": "",
        },
    )
    deep_resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "Compare revenue by customer city"},
    ).json()
    assert deep_resp["status"] == "answer"
    expl = deep_resp["explanation"]
    assert "### Direct Answer" in expl
    assert "### Key Insights & Breakdown" in expl
    assert "### Business Meaning & Next Steps" in expl
    assert "### How It Was Computed" in expl
    assert "```mermaid" in expl

    # 2. Explicit concise override ("just the number")
    mock_llm.queue(
        {"is_ambiguous": False, "terms": []},
        {
            "sql": "SELECT COUNT(DISTINCT city) AS city_count FROM customers",
            "explanation": "Counts unique cities.",
            "assumptions": [],
            "confidence": 0.95,
            "unanswerable": False,
            "unanswerable_reason": "",
        },
    )
    short_resp = client.post(
        f"/api/v1/datasets/{ds_id}/ask",
        json={"question": "How many unique cities in customers? just the number"},
    ).json()
    assert short_resp["status"] == "answer"
    short_expl = short_resp["explanation"]
    assert "### Direct Answer" not in short_expl
    assert "\n" not in short_expl.strip()
    assert "City Count" in short_expl


def test_study_chat_caching_isolation_and_401_fail_fast(
    tmp_path: Path, mock_llm: MockLLMProvider
) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-study-cache-iso-1234567890",
        llm_startup_check=False,
    )
    app = create_app(settings=cfg, llm_override=mock_llm)
    with TestClient(app) as tc1, TestClient(app) as tc2:
        up = tc1.post(
            "/api/v1/study/upload",
            data={
                "pasted_text": "# Section 1\nNeural networks learn hierarchical features.",
                "title": "Deep Learning",
            },
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]

        # Session isolation: different session cannot chat on tc1's document
        iso = tc2.post(f"/api/v1/study/{doc_id}/chat", json={"message": "Summarize"})
        assert iso.status_code == 403

        # Chat response is cached on repeat (0 LLM calls) and bypassed when regenerate=True
        mock_llm.queue("First answer [Section 1].", "Regenerated answer [Section 1].")
        r1 = tc1.post(
            f"/api/v1/study/{doc_id}/chat",
            json={"message": "What do neural networks learn?", "history": []},
        ).json()
        assert r1["cached"] is False
        assert r1["llm_calls"] == 1
        used_after_first = tc1.get("/api/v1/quota").json()["used_today"]

        r2 = tc1.post(
            f"/api/v1/study/{doc_id}/chat",
            json={"message": "What do neural networks learn?", "history": []},
        ).json()
        assert r2["cached"] is True
        assert r2["llm_calls"] == 0
        assert tc1.get("/api/v1/quota").json()["used_today"] == used_after_first

        r3 = tc1.post(
            f"/api/v1/study/{doc_id}/chat",
            json={"message": "What do neural networks learn?", "history": [], "regenerate": True},
        ).json()
        assert r3["cached"] is False
        assert r3["llm_calls"] == 1
        assert "Regenerated answer" in r3["answer"]

        # 401 Invalid Key fails fast into clean Basic mode without consuming quota
        mock_llm.queue(LLMInvalidKeyError("Google rejected this API key.", 401))
        used_before_err = tc1.get("/api/v1/quota").json()["used_today"]
        r4 = tc1.post(
            f"/api/v1/study/{doc_id}/chat",
            json={"message": "Explain hierarchical features"},
        ).json()
        assert r4["basic_mode"] is True
        assert r4["llm_calls"] == 0
        assert tc1.get("/api/v1/quota").json()["used_today"] == used_before_err


def test_session_cookie_with_distinct_session_secret_and_isolation(
    tmp_path: Path, mock_llm: MockLLMProvider
) -> None:
    """Regression test: SESSION_SECRET != default SECRET_KEY must not break guest cookie auth."""
    cfg = Settings(
        data_dir=tmp_path / "data",
        session_secret="stable-session-secret-different-from-default-12345",
        secret_key="random-fallback-secret-key-99999",
        llm_startup_check=False,
    )
    app = create_app(settings=cfg, llm_override=mock_llm)
    with TestClient(app) as owner, TestClient(app) as intruder:
        # 1. Dataset upload -> read schema (200) -> intruder (403)
        ds_up = owner.post(
            "/api/v1/datasets/upload",
            files={"files": ("sales.csv", b"item,qty\nApple,5\nBanana,8\n", "text/csv")},
        )
        assert ds_up.status_code == 201
        assert "set-cookie" in {k.lower() for k in ds_up.headers}
        ds_id = ds_up.json()["id"]

        assert owner.get(f"/api/v1/datasets/{ds_id}/schema").status_code == 200
        assert intruder.get(f"/api/v1/datasets/{ds_id}/schema").status_code == 403

        # 2. Study upload -> read doc & chat (200) -> intruder (403)
        st_up = owner.post(
            "/api/v1/study/upload",
            files={"file": ("notes.txt", b"Ohm's law: V = I * R.", "text/plain")},
        )
        assert st_up.status_code == 201
        doc_id = st_up.json()["id"]

        assert owner.get(f"/api/v1/study/{doc_id}").status_code == 200
        mock_llm.queue("Using $V = IR$, voltage is 10 V.")
        chat_ok = owner.post(
            f"/api/v1/study/{doc_id}/chat",
            json={"message": "If I=2A and R=5 Ohm, find V."},
        )
        assert chat_ok.status_code == 200
        assert intruder.get(f"/api/v1/study/{doc_id}").status_code == 403
        assert intruder.post(f"/api/v1/study/{doc_id}/chat", json={"message": "hi"}).status_code == 403
