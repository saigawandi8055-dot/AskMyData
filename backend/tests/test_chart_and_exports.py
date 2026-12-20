"""Tests for deterministic chart selector, sanity warnings, CSV/HTML/PDF exports."""

from __future__ import annotations

from app.services.chart_selector import confidence_to_label, generate_sanity_warnings, select_chart
from app.services.exports import export_csv, export_html_report, export_pdf_report


def test_deterministic_chart_selection() -> None:
    assert confidence_to_label(0.9) == "High"
    assert confidence_to_label(0.6) == "Medium"
    assert confidence_to_label(0.2) == "Low"

    # Scalar -> table
    c1 = select_chart(["total"], [{"total": 1000}], "total revenue")
    assert c1.type == "table"

    # Date series -> line
    c2 = select_chart(
        ["month", "revenue"],
        [{"month": "2024-01", "revenue": 100}, {"month": "2024-02", "revenue": 150}],
        "revenue by month",
    )
    assert c2.type == "line"
    assert c2.x_key == "month"

    # Small breakdown with share hint -> pie
    c3 = select_chart(
        ["status", "cnt"],
        [{"status": "delivered", "cnt": 100}, {"status": "cancelled", "cnt": 20}],
        "order breakdown by status",
    )
    assert c3.type == "pie"

    # Category comparison -> bar
    c4 = select_chart(
        ["city", "revenue"],
        [{"city": "NYC", "revenue": 500}, {"city": "LA", "revenue": 300}],
        "revenue by city",
    )
    assert c4.type == "bar"


def test_sanity_warnings() -> None:
    assert any("0 rows" in w for w in generate_sanity_warnings("anything", ["a"], []))
    assert any("only 1 row" in w for w in generate_sanity_warnings("top 5 cities", ["city", "n"], [{"city": "NYC", "n": 10}]))
    assert any("NULL" in w for w in generate_sanity_warnings("list", ["a", "b"], [{"a": 1, "b": None}, {"a": None, "b": None}]))


def test_exports_csv_html_pdf() -> None:
    history = {
        "question": "Revenue by city",
        "sql": "SELECT city, SUM(total_amount) AS rev FROM orders GROUP BY city",
        "explanation": "Shows total revenue grouped by city.",
        "confidence_label": "High",
        "assumptions": ["All currencies USD."],
        "columns": ["city", "rev"],
        "rows": [{"city": "New York", "rev": 1200.5}, {"city": "Boston", "rev": 800.0}],
        "chart": {"type": "bar", "x_key": "city", "y_keys": ["rev"]},
        "created_at": "2026-12-20T12:00:00Z",
    }
    csv_bytes = export_csv(history["columns"], history["rows"])
    assert b"New York" in csv_bytes

    html_bytes = export_html_report(history, "Sample Retail")
    assert b"<svg" in html_bytes
    assert b"Revenue by city" in html_bytes

    pdf_bytes = export_pdf_report(history, "Sample Retail")
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500
