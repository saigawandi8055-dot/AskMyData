"""Tests for Study Corner: extraction per file type, scanned PDF, truncation, citations, caching, cap, and TTL."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pptx import Presentation
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.config import Settings
from app.db.app_db import AppDatabase
from app.llm.base import LLMTimeoutError
from app.main import create_app
from app.services.cleanup import cleanup_expired_datasets
from app.services.study_extract import StudyChunk, extract_study_document
from app.services.study_pipeline import SourceCitation, verify_citation
from tests.conftest import MockLLMProvider


def _make_pdf_pages(texts: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for txt in texts:
        c.drawString(72, 720, txt)
        c.showPage()
    c.save()
    return buf.getvalue()


def _make_scanned_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.rect(40, 40, 150, 150, stroke=1, fill=0)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_pptx(slides: list[tuple[str, str]]) -> bytes:
    prs = Presentation()
    layout = prs.slide_layouts[1]
    for title, body in slides:
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _make_docx(sections: list[tuple[str, str]]) -> bytes:
    doc = DocxDocument()
    for heading, body in sections:
        doc.add_heading(heading, level=1)
        doc.add_paragraph(body)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_study_extraction_per_file_type_and_truncation() -> None:
    pdf_bytes = _make_pdf_pages([
        "Photosynthesis converts light energy into chemical energy in plants.",
        "Cellular respiration breaks down glucose to release ATP energy.",
        "Page three discusses mitosis and cell division stages.",
    ])
    res_pdf = extract_study_document(
        "bio.pdf",
        pdf_bytes,
        max_size_bytes=5_000_000,
        max_pages=2,
        max_chars=50_000,
    )
    assert res_pdf.file_type == "pdf"
    assert res_pdf.kept_units == 2
    assert res_pdf.truncated is True
    assert res_pdf.chunks[0].ref == "Page 1"
    assert res_pdf.chunks[1].ref == "Page 2"

    pptx_bytes = _make_pptx([("Intro", "Quarterly revenue grew 18 percent."), ("Risks", "Supply chain delays.")])
    res_pptx = extract_study_document("deck.pptx", pptx_bytes, max_size_bytes=5_000_000)
    assert res_pptx.file_type == "pptx"
    assert res_pptx.chunks[0].ref == "Slide 1"
    assert "Quarterly revenue" in res_pptx.chunks[0].text

    docx_bytes = _make_docx([("Chapter 1", "Supply and demand determine market equilibrium.")])
    res_docx = extract_study_document("notes.docx", docx_bytes, max_size_bytes=5_000_000)
    assert res_docx.file_type == "docx"
    assert res_docx.chunks[0].ref == "Section: Chapter 1"

    res_md = extract_study_document(
        "syllabus.md",
        b"# Unit 1\nLinear algebra basics.\n# Unit 2\nEigenvalues and vectors.",
        max_size_bytes=5_000_000,
    )
    assert res_md.file_type == "md"
    assert len(res_md.chunks) == 2
    assert res_md.chunks[1].ref == "Section: Unit 2"

    res_txt = extract_study_document(
        "plain.txt",
        b"Simple plain text study notes for biology exam.",
        max_size_bytes=5_000_000,
    )
    assert res_txt.file_type == "txt"
    assert res_txt.chunks[0].ref == "Section 1"


def test_study_scanned_pdf_rejected(client: TestClient) -> None:
    scanned = _make_scanned_pdf()
    resp = client.post(
        "/api/v1/study/upload",
        files={"file": ("scan.pdf", scanned, "application/pdf")},
    )
    assert resp.status_code == 400
    assert "scanned" in resp.json()["detail"]["message"].lower()


def test_deterministic_citation_checker() -> None:
    chunks = [
        StudyChunk(
            ref="Page 1",
            page_number=1,
            title="Page 1",
            text="Photosynthesis converts sunlight into glucose and oxygen.",
        )
    ]
    by_ref = {c.ref.lower(): " ".join(c.text.lower().split()) for c in chunks}
    all_norm = by_ref["page 1"]

    assert verify_citation(SourceCitation(ref="Page 1", snippet="converts   SUNLIGHT into glucose"), by_ref, all_norm) is True
    assert verify_citation(SourceCitation(ref="Page 1", snippet="invented hallucinated fact"), by_ref, all_norm) is False
    assert verify_citation(SourceCitation(ref="Page 9", snippet="converts sunlight into glucose"), by_ref, all_norm) is False


def test_study_generate_json_retry_citation_filtering_cache_and_cap(
    client: TestClient, mock_llm: MockLLMProvider
) -> None:
    up = client.post(
        "/api/v1/study/upload",
        data={
            "pasted_text": "# Chapter 1\nMitochondria are the powerhouse of the cell and produce ATP.",
            "title": "Biology Notes",
        },
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Non-matching focus returns 0 LLM calls
    miss = client.post(
        f"/api/v1/study/{doc_id}/generate",
        json={"mode": "study", "tab": "summary", "focus_on": "Chapter 99"},
    )
    assert miss.status_code == 200
    assert miss.json()["llm_calls"] == 0
    assert "no sections matched" in miss.json()["data"]["overview"].lower()

    # Invalid JSON retries, then valid JSON with 1 valid citation and 1 hallucinated citation
    mock_llm.queue(
        "not json",
        {
            "items": [
                {
                    "point": "Mitochondria produce ATP.",
                    "sources": [{"ref": "Section: Chapter 1", "snippet": "powerhouse of the cell and produce ATP"}],
                },
                {
                    "point": "Hallucinated point.",
                    "sources": [{"ref": "Section: Chapter 1", "snippet": "this quote does not exist anywhere"}],
                },
            ]
        },
    )
    gen = client.post(
        f"/api/v1/study/{doc_id}/generate",
        json={"mode": "study", "tab": "important_points"},
    )
    assert gen.status_code == 200
    body = gen.json()
    assert body["verified_citations"] == 1
    assert body["flagged_citations"] == 1
    assert len(body["data"]["items"]) == 1
    assert body["data"]["items"][0]["point"] == "Mitochondria produce ATP."

    used_after_gen = client.get("/api/v1/quota").json()["used_today"]
    assert used_after_gen == 2

    # Second request hits cache (0 LLM calls)
    cached = client.post(
        f"/api/v1/study/{doc_id}/generate",
        json={"mode": "study", "tab": "important_points"},
    ).json()
    assert cached["cached"] is True
    assert cached["llm_calls"] == 0
    assert client.get("/api/v1/quota").json()["used_today"] == used_after_gen

    # Failed LLM call falls back cleanly to Basic mode and does not increment quota
    mock_llm.queue(LLMTimeoutError("The AI is not responding."))
    fail = client.post(
        f"/api/v1/study/{doc_id}/generate",
        json={"mode": "work", "tab": "key_decisions"},
    )
    assert fail.status_code == 200
    assert fail.json()["basic_mode"] is True
    assert fail.json()["llm_calls"] == 0
    assert client.get("/api/v1/quota").json()["used_today"] == used_after_gen

    # Markdown export works
    md = client.get(f"/api/v1/study/{doc_id}/export?mode=study")
    assert md.status_code == 200
    assert "Mitochondria produce ATP" in md.text


def test_study_document_ttl_cleanup(tmp_settings: Settings) -> None:
    db = AppDatabase(tmp_settings.app_db_path)
    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    db.execute(
        """
        INSERT INTO study_documents (id, owner_session_id, filename, file_type, page_count, pages_json, created_at, expires_at)
        VALUES ('doc_expired', 'g:1', 'old.pdf', 'pdf', 1, '{"chunks": []}', ?, ?)
        """,
        (past, past),
    )
    deleted = cleanup_expired_datasets(db)
    assert deleted == 1
    assert db.fetch_one("SELECT id FROM study_documents WHERE id = 'doc_expired'") is None


def test_study_corner_works_without_api_key_for_extraction_and_sections(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        secret_key="test-secret-study-nokey-1234567890",
        gemini_api_key="",
        gemini_model="",
        llm_startup_check=False,
    )
    app = create_app(settings=cfg)
    with TestClient(app) as tc:
        up = tc.post(
            "/api/v1/study/upload",
            files={"file": ("lecture.txt", b"Section one covers photosynthesis and chlorophyll.", "text/plain")},
        )
        assert up.status_code == 201
        doc = up.json()
        assert len(doc["chunks"]) == 1
        assert "photosynthesis" in doc["chunks"][0]["text"]

        gen = tc.post(
            f"/api/v1/study/{doc['id']}/generate",
            json={"mode": "study", "tab": "summary"},
        )
        assert gen.status_code == 200
        gbody = gen.json()
        assert gbody["basic_mode"] is True
        assert gbody["llm_calls"] == 0
        assert "photosynthesis" in gbody["data"]["sections"][0]["summary"].lower()

        # Extracted document & sections remain browsable
        fetched = tc.get(f"/api/v1/study/{doc['id']}").json()
        assert len(fetched["chunks"]) == 1
