"""Text-based PDF table extraction with pdfplumber, cross-page merging, and scanned/encrypted detection."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import pdfplumber
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect

from app.services.ingest import dedupe_names, to_snake_case


class PdfExtractionError(Exception):
    """Raised for invalid, encrypted, scanned, or table-less PDFs."""

    def __init__(self, message: str, code: str = "PDF_ERROR") -> None:
        super().__init__(message)
        self.code = code


@dataclass
class DetectedPdfTable:
    id: str
    table_name: str
    page_number: int
    page_end: int
    merged: bool
    first_row_is_header: bool
    columns: list[str]
    rows: list[list[str]]  # Raw string rows (including row 0 so toggle works cleanly)
    row_count: int


@dataclass
class PdfPreviewResult:
    filename: str
    page_count: int
    warning: str
    merge_notes: list[str] = field(default_factory=list)
    tables: list[DetectedPdfTable] = field(default_factory=list)


def _clean_cell(val: object) -> str:
    if val is None:
        return ""
    return " ".join(str(val).split()).strip()


def _normalize_row(row: list[object], width: int) -> list[str]:
    cleaned = [_clean_cell(c) for c in row]
    if len(cleaned) < width:
        cleaned.extend([""] * (width - len(cleaned)))
    return cleaned[:width]


def _headers_match(a: list[str], b: list[str]) -> bool:
    if len(a) != len(b) or not a:
        return False
    na = [c.lower().strip() for c in a]
    nb = [c.lower().strip() for c in b]
    return na == nb and any(bool(c) for c in na)


def extract_pdf_tables_preview(
    filename: str,
    content: bytes,
    max_size_bytes: int,
) -> PdfPreviewResult:
    """Extract tables from a text-based PDF for user preview before ingestion."""
    if not content:
        raise PdfExtractionError(f"File '{filename}' is empty.", code="PDF_EMPTY")
    if len(content) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        raise PdfExtractionError(
            f"File '{filename}' exceeds the maximum allowed size of {limit_mb:.0f} MB.",
            code="PDF_TOO_LARGE",
        )
    if not content.lstrip()[:8].startswith(b"%PDF-"):
        raise PdfExtractionError(
            f"File '{filename}' does not appear to be a valid PDF.",
            code="PDF_INVALID",
        )

    try:
        pdf = pdfplumber.open(io.BytesIO(content))
    except Exception as exc:
        msg = str(exc).lower()
        if (isinstance(exc, (PDFPasswordIncorrect, PDFEncryptionError)) or any(isinstance(arg, (PDFPasswordIncorrect, PDFEncryptionError)) for arg in exc.args)) or "password" in msg or "encrypt" in msg:
            raise PdfExtractionError(
                "This PDF is password-protected. Please remove the password and upload it again.",
                code="PDF_PASSWORD_PROTECTED",
            ) from exc
        raise PdfExtractionError(
            f"Could not open PDF '{filename}'.",
            code="PDF_INVALID",
        ) from exc

    stem = to_snake_case(Path(filename).stem, fallback="pdf_table")
    raw_tables: list[DetectedPdfTable] = []
    total_text_chars = 0
    page_count = 0

    try:
        page_count = len(pdf.pages)
        if page_count == 0:
            raise PdfExtractionError("This PDF has no pages.", code="PDF_EMPTY")

        for p_idx, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            total_text_chars += len(text)

            found = page.extract_tables() or []
            for t_idx, tbl in enumerate(found, start=1):
                if not tbl:
                    continue
                width = max((len(r) for r in tbl if r), default=0)
                if width == 0:
                    continue
                norm_rows = [_normalize_row(list(r), width) for r in tbl if r and any(_clean_cell(c) for c in r)]
                if len(norm_rows) < 2:
                    continue
                raw_tables.append(
                    DetectedPdfTable(
                        id=f"p{p_idx}_t{t_idx}",
                        table_name=f"{stem}_p{p_idx}_{t_idx}",
                        page_number=p_idx,
                        page_end=p_idx,
                        merged=False,
                        first_row_is_header=True,
                        columns=norm_rows[0],
                        rows=norm_rows,
                        row_count=len(norm_rows),
                    )
                )
    except PdfExtractionError:
        raise
    except Exception as exc:
        msg = str(exc).lower()
        if (isinstance(exc, (PDFPasswordIncorrect, PDFEncryptionError)) or any(isinstance(arg, (PDFPasswordIncorrect, PDFEncryptionError)) for arg in exc.args)) or "password" in msg or "encrypt" in msg:
            raise PdfExtractionError(
                "This PDF is password-protected. Please remove the password and upload it again.",
                code="PDF_PASSWORD_PROTECTED",
            ) from exc
        raise PdfExtractionError(f"Could not read PDF '{filename}': {exc}", code="PDF_ERROR") from exc
    finally:
        pdf.close()

    # Detect scanned / image-only PDFs (very little or no extractable text)
    if total_text_chars == 0 and not raw_tables:
        raise PdfExtractionError(
            "This PDF looks scanned, so we can't read its tables. Try a text-based PDF, or upload CSV or Excel.",
            code="PDF_SCANNED",
        )

    if not raw_tables:
        raise PdfExtractionError(
            "No tables were found in this PDF. Try Study Corner to summarize and read this document.",
            code="PDF_NO_TABLES",
        )

    # Merge tables continuing across consecutive pages when column count and headers match
    merged_tables: list[DetectedPdfTable] = []
    merge_notes: list[str] = []
    for detected in raw_tables:
        if (
            merged_tables
            and detected.page_number == merged_tables[-1].page_end + 1
            and _headers_match(merged_tables[-1].columns, detected.columns)
        ):
            prev = merged_tables[-1]
            prev.rows.extend(detected.rows[1:])  # Skip repeated header row
            prev.page_end = detected.page_end
            prev.merged = True
            prev.row_count = len(prev.rows)
            merge_notes.append(
                f"Merged table '{prev.table_name}' across pages {prev.page_number}–{prev.page_end} "
                f"({len(prev.columns)} matching columns)."
            )
        else:
            merged_tables.append(detected)

    return PdfPreviewResult(
        filename=filename,
        page_count=page_count,
        warning="PDF table extraction can contain mistakes. Check the preview rows and headers before loading.",
        merge_notes=merge_notes,
        tables=merged_tables,
    )


def confirmed_pdf_tables_to_dataframes(
    confirmed_tables: list[dict],
    max_rows: int,
) -> list[tuple[str, pd.DataFrame]]:
    """Convert user-confirmed PDF tables into (table_name, DataFrame) pairs for standard ingest."""
    result: list[tuple[str, pd.DataFrame]] = []
    for item in confirmed_tables:
        if not item.get("include", True):
            continue
        rows: list[list[str]] = item.get("rows") or []
        if not rows:
            continue
        first_is_header = bool(item.get("first_row_is_header", True))
        if first_is_header and len(rows) >= 2:
            raw_headers = [c or f"col_{i + 1}" for i, c in enumerate(rows[0])]
            data_rows = rows[1:]
        else:
            width = len(rows[0])
            raw_headers = [f"col_{i + 1}" for i in range(width)]
            data_rows = rows

        if len(data_rows) > max_rows:
            raise PdfExtractionError(
                f"Table '{item.get('table_name', 'pdf')}' has {len(data_rows):,} rows, exceeding the limit of {max_rows:,}.",
                code="PDF_TOO_MANY_ROWS",
            )

        clean_headers = dedupe_names([to_snake_case(h, fallback="col") for h in raw_headers])
        df = pd.DataFrame(data_rows, columns=clean_headers)
        result.append((str(item.get("table_name") or "pdf_table"), df))

    if not result:
        raise PdfExtractionError("Select at least one table to load.", code="PDF_NO_SELECTION")
    return result
