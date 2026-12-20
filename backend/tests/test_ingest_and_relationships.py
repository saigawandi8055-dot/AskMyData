"""Tests for CSV/XLSX ingestion, column cleaning, type inference, profiling, and multi-table relationship detection."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import pytest

from app.services.ingest import (
    IngestionError,
    build_sample_retail_tables,
    build_sqlite_and_profile,
    compute_data_quality_summary,
    dedupe_names,
    sniff_and_read_file,
    to_snake_case,
)
from app.services.relationships import detect_relationships


def test_snake_case_and_dedupe() -> None:
    assert to_snake_case("Customer Name!") == "customer_name"
    assert to_snake_case("OrderDate") == "order_date"
    assert to_snake_case("2024 Revenue ($)") == "col_2024_revenue"
    assert to_snake_case("select") == "select_val"
    assert dedupe_names(["amount", "amount", "amount"]) == ["amount", "amount_2", "amount_3"]


def test_csv_ingestion_and_bad_file_rejection() -> None:
    csv_bytes = (
        b"Customer Name,Order Date,Amount,Active\n"
        b"Alice,2024-01-15,$120.50,yes\n"
        b"Bob,2024-02-20,$89.00,no\n"
    )
    tables = sniff_and_read_file("sales.csv", csv_bytes, max_size_bytes=1024 * 1024, max_rows=100)
    assert len(tables) == 1
    assert tables[0][0] == "sales"
    assert len(tables[0][1]) == 2

    with pytest.raises(IngestionError, match="empty"):
        sniff_and_read_file("empty.csv", b"", max_size_bytes=1024, max_rows=10)

    with pytest.raises(IngestionError, match="Unsupported file type"):
        sniff_and_read_file("notes.txt", b"hello", max_size_bytes=1024, max_rows=10)

    with pytest.raises(IngestionError, match="binary"):
        sniff_and_read_file("fake.csv", b"col\x00binary\x00data", max_size_bytes=1024, max_rows=10)

    with pytest.raises(IngestionError, match="valid .xlsx"):
        sniff_and_read_file("fake.xlsx", b"not-a-zip-file", max_size_bytes=1024, max_rows=10)

    with pytest.raises(IngestionError, match="maximum allowed size"):
        sniff_and_read_file("big.csv", b"a,b\n1,2\n", max_size_bytes=4, max_rows=10)


def test_multisheet_xlsx_and_relationship_detection(tmp_path: Path) -> None:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame(
            {"Customer ID": [1, 2, 3], "Name": ["Alice", "Bob", "Cara"]}
        ).to_excel(writer, sheet_name="Customers", index=False)
        pd.DataFrame(
            {"Order ID": [10, 11, 12], "Customer ID": [1, 2, 1], "Amount": [50.0, 75.5, 20.0]}
        ).to_excel(writer, sheet_name="Orders", index=False)

    tables = sniff_and_read_file(
        "store.xlsx", buf.getvalue(), max_size_bytes=5 * 1024 * 1024, max_rows=1000
    )
    assert len(tables) == 2

    db_path = tmp_path / "store.sqlite"
    profiles, schema_hash, total_rows = build_sqlite_and_profile(tables, db_path)
    assert len(schema_hash) == 16
    assert total_rows == 6
    assert {p.name for p in profiles} == {"customers", "orders"}

    rels = detect_relationships(profiles, db_path)
    assert len(rels) >= 1
    assert any(
        r.from_table == "orders" and r.from_column == "customer_id" and r.to_table == "customers"
        for r in rels
    )


def test_sample_retail_dataset_profile_and_relationships(tmp_path: Path) -> None:
    raw = build_sample_retail_tables()
    db_path = tmp_path / "sample.sqlite"
    profiles, _hash, total_rows = build_sqlite_and_profile(raw, db_path)
    assert {t.name for t in profiles} == {"customers", "products", "orders", "order_items"}
    assert total_rows > 500

    rels = detect_relationships(profiles, db_path)
    pairs = {(r.from_table, r.from_column, r.to_table, r.to_column) for r in rels}
    assert ("orders", "customer_id", "customers", "customer_id") in pairs
    assert ("order_items", "order_id", "orders", "order_id") in pairs
    assert ("order_items", "product_id", "products", "product_id") in pairs

    quality = compute_data_quality_summary("ds_sample", profiles, db_path)
    assert quality.total_tables == 4
    assert quality.total_rows == total_rows
    assert quality.overall_null_pct > 0  # realistic missing emails/payment methods
