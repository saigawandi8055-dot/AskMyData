"""Tests for Phase 3 PDF table extraction, preview, confirmation, and error detection."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle


def _make_table_pdf(pages: list[list[list[str]]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    for idx, rows in enumerate(pages):
        if idx > 0:
            story.append(PageBreak())
        story.append(Paragraph(f"Report Page {idx + 1}", styles["Normal"]))
        t = Table(rows)
        t.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ]
            )
        )
        story.append(t)
    doc.build(story)
    return buf.getvalue()


def _make_text_only_pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(72, 720, text)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_scanned_blank_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    # Draw vector/image-like rect with zero text
    c.rect(50, 50, 200, 200, stroke=1, fill=0)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_encrypted_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter, encrypt="secret123")
    c.drawString(72, 720, "Top secret document")
    c.showPage()
    c.save()
    return buf.getvalue()


def test_pdf_preview_and_confirm_loads_into_dataset(client: TestClient) -> None:
    pdf_bytes = _make_table_pdf(
        [
            [
                ["Customer", "City", "Spend"],
                ["Alice", "Boston", "1200"],
                ["Bob", "Austin", "850"],
            ]
        ]
    )
    prev = client.post(
        "/api/v1/datasets/pdf/preview",
        files={"file": ("sales.pdf", pdf_bytes, "application/pdf")},
    )
    assert prev.status_code == 200
    data = prev.json()
    assert data["page_count"] == 1
    assert len(data["tables"]) == 1
    assert data["tables"][0]["row_count"] == 3
    assert "warning" in data

    # Nothing loaded yet before confirm
    assert client.get("/api/v1/datasets").json() == []

    # Confirm load
    tbl = data["tables"][0]
    conf = client.post(
        "/api/v1/datasets/pdf/confirm",
        json={
            "name": "Sales PDF",
            "tables": [
                {
                    "table_name": tbl["table_name"],
                    "include": True,
                    "first_row_is_header": True,
                    "rows": tbl["rows"],
                }
            ],
        },
    )
    assert conf.status_code == 201
    ds = conf.json()
    assert ds["total_rows"] == 2
    assert ds["expires_at"] is not None  # Temporary-data TTL applies


def test_pdf_multipage_table_merges_when_headers_match(client: TestClient) -> None:
    pdf_bytes = _make_table_pdf(
        [
            [
                ["Item", "Qty", "Price"],
                ["Pen", "10", "2.50"],
            ],
            [
                ["Item", "Qty", "Price"],
                ["Notebook", "5", "8.00"],
            ],
        ]
    )
    prev = client.post(
        "/api/v1/datasets/pdf/preview",
        files={"file": ("multi.pdf", pdf_bytes, "application/pdf")},
    )
    assert prev.status_code == 200
    data = prev.json()
    assert len(data["tables"]) == 1
    assert data["tables"][0]["merged"] is True
    assert data["tables"][0]["page_number"] == 1
    assert data["tables"][0]["page_end"] == 2
    assert data["tables"][0]["row_count"] == 3
    assert len(data["merge_notes"]) == 1


def test_pdf_scanned_no_tables_and_password_protected_errors(client: TestClient) -> None:
    scanned = _make_scanned_blank_pdf()
    r_scan = client.post(
        "/api/v1/datasets/pdf/preview",
        files={"file": ("scan.pdf", scanned, "application/pdf")},
    )
    assert r_scan.status_code == 400
    assert "scanned" in r_scan.json()["detail"]["message"].lower()

    no_tables = _make_text_only_pdf("This is a regular paragraph of lecture notes with no tables at all.")
    r_notbl = client.post(
        "/api/v1/datasets/pdf/preview",
        files={"file": ("notes.pdf", no_tables, "application/pdf")},
    )
    assert r_notbl.status_code == 400
    assert "study corner" in r_notbl.json()["detail"]["message"].lower()

    locked = _make_encrypted_pdf()
    r_lock = client.post(
        "/api/v1/datasets/pdf/preview",
        files={"file": ("locked.pdf", locked, "application/pdf")},
    )
    assert r_lock.status_code == 400
    assert "password" in r_lock.json()["detail"]["message"].lower()
