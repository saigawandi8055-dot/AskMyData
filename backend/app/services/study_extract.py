"""Study Corner document extraction for PDF, PPTX, DOCX, TXT, and MD with scanned/encrypted detection."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber
from docx import Document as DocxDocument
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
from pptx import Presentation


class StudyExtractionError(Exception):
    """Raised when a study document cannot be read or is scanned/password-protected."""

    def __init__(self, message: str, code: str = "STUDY_EXTRACT_ERROR") -> None:
        super().__init__(message)
        self.code = code


@dataclass
class StudyChunk:
    ref: str
    page_number: int
    title: str
    text: str


@dataclass
class ExtractedStudyDocument:
    filename: str
    file_type: str
    total_units: int
    kept_units: int
    total_chars: int
    truncated: bool = False
    truncation_note: str | None = None
    chunks: list[StudyChunk] = field(default_factory=list)


def _apply_caps(
    chunks: list[StudyChunk],
    filename: str,
    file_type: str,
    max_pages: int,
    max_chars: int,
) -> ExtractedStudyDocument:
    total_units = len(chunks)
    kept: list[StudyChunk] = []
    running_chars = 0
    truncated = False
    reasons: list[str] = []

    seen_refs: set[str] = set()
    for idx, ch in enumerate(chunks, start=1):
        if ch.ref.casefold() in seen_refs:
            ch = StudyChunk(f"{ch.ref} ({idx})", ch.page_number, ch.title, ch.text)
        seen_refs.add(ch.ref.casefold())
        if idx > max_pages:
            truncated = True
            reasons.append(f"capped at {max_pages} pages/sections (document had {total_units})")
            break
        remaining = max_chars - running_chars
        if remaining <= 0:
            truncated = True
            reasons.append(f"capped at {max_chars:,} characters")
            break
        if len(ch.text) > remaining:
            kept.append(
                StudyChunk(
                    ref=ch.ref,
                    page_number=ch.page_number,
                    title=ch.title,
                    text=ch.text[:remaining],
                )
            )
            running_chars += remaining
            truncated = True
            reasons.append(f"capped at {max_chars:,} characters")
            break
        kept.append(ch)
        running_chars += len(ch.text)

    note = (
        f"Document was truncated ({'; '.join(reasons)}). Results cover only the first {len(kept)} section(s)."
        if truncated
        else None
    )
    return ExtractedStudyDocument(
        filename=filename,
        file_type=file_type,
        total_units=total_units,
        kept_units=len(kept),
        total_chars=running_chars,
        truncated=truncated,
        truncation_note=note,
        chunks=kept,
    )


def extract_study_document(
    filename: str,
    content: bytes,
    *,
    max_size_bytes: int,
    max_pages: int = 80,
    max_chars: int = 120_000,
) -> ExtractedStudyDocument:
    """Extract structured chunks with page/slide/section references from PDF, PPTX, DOCX, TXT, or MD."""
    if not content:
        raise StudyExtractionError(f"File '{filename}' is empty.", code="STUDY_EMPTY")
    if len(content) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        raise StudyExtractionError(
            f"File '{filename}' exceeds the maximum allowed size of {limit_mb:.0f} MB.",
            code="STUDY_TOO_LARGE",
        )

    lower = filename.lower()

    if lower.endswith(".pdf"):
        if not content.lstrip()[:8].startswith(b"%PDF-"):
            raise StudyExtractionError("Invalid PDF file.", code="STUDY_INVALID")
        try:
            pdf = pdfplumber.open(io.BytesIO(content))
        except Exception as exc:
            if (isinstance(exc, (PDFPasswordIncorrect, PDFEncryptionError)) or any(isinstance(arg, (PDFPasswordIncorrect, PDFEncryptionError)) for arg in exc.args)) or "password" in str(exc).lower() or "encrypt" in str(exc).lower():
                raise StudyExtractionError(
                    "This file is password-protected. Please unlock it first and upload again.",
                    code="STUDY_PASSWORD_PROTECTED",
                ) from exc
            raise StudyExtractionError(f"Could not open PDF '{filename}'.", code="STUDY_INVALID") from exc

        chunks: list[StudyChunk] = []
        total_text = 0
        try:
            for idx, page in enumerate(pdf.pages, start=1):
                txt = (page.extract_text() or "").strip()
                total_text += len(txt)
                if txt:
                    first = txt.splitlines()[0].strip()
                    title = first if 4 <= len(first) <= 100 and not first.isdigit() else f"Page {idx}"
                    chunks.append(StudyChunk(ref=f"Page {idx}", page_number=idx, title=title, text=txt))
        except Exception as exc:
            if (isinstance(exc, (PDFPasswordIncorrect, PDFEncryptionError)) or any(isinstance(arg, (PDFPasswordIncorrect, PDFEncryptionError)) for arg in exc.args)) or "password" in str(exc).lower() or "encrypt" in str(exc).lower():
                raise StudyExtractionError(
                    "This file is password-protected. Please unlock it first and upload again.",
                    code="STUDY_PASSWORD_PROTECTED",
                ) from exc
            raise StudyExtractionError(f"Could not read PDF '{filename}': {exc}", code="STUDY_INVALID") from exc
        finally:
            pdf.close()

        # Only treat the PDF as scanned when no text at all could be read.
        if total_text == 0:
            raise StudyExtractionError(
                "This looks like a scanned document, so we can't read its text. Try a text-based PDF, or paste the text.",
                code="STUDY_SCANNED",
            )
        return _apply_caps(chunks, filename, "pdf", max_pages, max_chars)

    if lower.endswith(".pptx"):
        try:
            prs = Presentation(io.BytesIO(content))
        except Exception as exc:
            if (isinstance(exc, (PDFPasswordIncorrect, PDFEncryptionError)) or any(isinstance(arg, (PDFPasswordIncorrect, PDFEncryptionError)) for arg in exc.args)) or "password" in str(exc).lower() or "encrypt" in str(exc).lower():
                raise StudyExtractionError(
                    "This file is password-protected. Please unlock it first and upload again.",
                    code="STUDY_PASSWORD_PROTECTED",
                ) from exc
            raise StudyExtractionError(f"Could not read PowerPoint file '{filename}'.", code="STUDY_INVALID") from exc

        chunks = []
        for idx, slide in enumerate(prs.slides, start=1):
            parts: list[str] = []
            title = f"Slide {idx}"
            if slide.shapes.title and slide.shapes.title.text.strip():
                title = slide.shapes.title.text.strip()
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    t = shape.text_frame.text.strip()
                    if t:
                        parts.append(t)
                if getattr(shape, "has_table", False):
                    for row in shape.table.rows:
                        row_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                        if row_txt:
                            parts.append(row_txt)
            body = "\n".join(parts).strip()
            if body:
                chunks.append(StudyChunk(ref=f"Slide {idx}", page_number=idx, title=title, text=body))
        if not chunks:
            raise StudyExtractionError("No readable text found in this PowerPoint file.", code="STUDY_EMPTY")
        return _apply_caps(chunks, filename, "pptx", max_pages, max_chars)

    if lower.endswith(".docx"):
        try:
            doc = DocxDocument(io.BytesIO(content))
        except Exception as exc:
            if (isinstance(exc, (PDFPasswordIncorrect, PDFEncryptionError)) or any(isinstance(arg, (PDFPasswordIncorrect, PDFEncryptionError)) for arg in exc.args)) or "password" in str(exc).lower() or "encrypt" in str(exc).lower():
                raise StudyExtractionError(
                    "This file is password-protected. Please unlock it first and upload again.",
                    code="STUDY_PASSWORD_PROTECTED",
                ) from exc
            raise StudyExtractionError(f"Could not read Word file '{filename}'.", code="STUDY_INVALID") from exc

        chunks = []
        current_title = "Section 1"
        current_lines: list[str] = []
        sec_idx = 1

        for para in doc.paragraphs:
            txt = para.text.strip()
            if not txt:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if style_name.startswith("heading"):
                if current_lines:
                    chunks.append(
                        StudyChunk(
                            ref=f"Section: {current_title}",
                            page_number=sec_idx,
                            title=current_title,
                            text="\n".join(current_lines),
                        )
                    )
                    sec_idx += 1
                    current_lines = []
                current_title = txt
            else:
                current_lines.append(txt)

        if current_lines:
            chunks.append(
                StudyChunk(
                    ref=f"Section: {current_title}",
                    page_number=sec_idx,
                    title=current_title,
                    text="\n".join(current_lines),
                )
            )
        if not chunks:
            raise StudyExtractionError("No readable text found in this Word document.", code="STUDY_EMPTY")
        return _apply_caps(chunks, filename, "docx", max_pages, max_chars)

    if lower.endswith(".txt") or lower.endswith(".md"):
        if b"\x00" in content[:1024]:
            raise StudyExtractionError("File appears to be binary rather than plain text.", code="STUDY_INVALID")
        text = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None or not text.strip():
            raise StudyExtractionError("Could not decode text file.", code="STUDY_EMPTY")
        chunks = split_plain_text_into_chunks(text)
        ftype = "md" if lower.endswith(".md") else "txt"
        return _apply_caps(chunks, filename, ftype, max_pages, max_chars)

    ext = Path(filename).suffix or "(none)"
    raise StudyExtractionError(
        f"Unsupported file type '{ext}'. Upload PDF, PPTX, DOCX, TXT, or MD.",
        code="STUDY_UNSUPPORTED",
    )


ALLOWED_STUDY_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_STUDY_IMAGE_MIMES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}


def validate_study_image(
    filename: str,
    content_type: str | None,
    content: bytes,
    *,
    max_size_bytes: int = 10 * 1024 * 1024,
) -> tuple[str, bytes]:
    """Validate an uploaded image (PNG, JPG, WEBP) by size, extension/MIME, and magic bytes."""
    if not content:
        raise StudyExtractionError("Attached image is empty.", code="STUDY_IMAGE_EMPTY")
    if len(content) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        raise StudyExtractionError(
            f"Image '{filename}' exceeds the maximum allowed size of {limit_mb:.0f} MB.",
            code="STUDY_IMAGE_TOO_LARGE",
        )

    ext = Path(filename or "").suffix.lower()
    mime_low = (content_type or "").split(";")[0].strip().lower()
    if ext and ext not in ALLOWED_STUDY_IMAGE_EXTENSIONS:
        raise StudyExtractionError(
            f"Unsupported image type '{ext}'. Upload PNG, JPG, or WEBP.",
            code="STUDY_UNSUPPORTED_IMAGE",
        )
    if mime_low and mime_low not in ALLOWED_STUDY_IMAGE_MIMES and mime_low != "application/octet-stream":
        raise StudyExtractionError(
            f"Unsupported image MIME type '{mime_low}'. Upload PNG, JPG, or WEBP.",
            code="STUDY_UNSUPPORTED_IMAGE",
        )

    detected_mime: str | None = None
    if content[:8] == b"\x89PNG\r\n\x1a\n":
        detected_mime = "image/png"
    elif content[:3] == b"\xff\xd8\xff":
        detected_mime = "image/jpeg"
    elif len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        detected_mime = "image/webp"

    if detected_mime is None:
        raise StudyExtractionError(
            "Invalid or corrupted image file. Please upload a valid PNG, JPG, or WEBP image.",
            code="STUDY_INVALID_IMAGE",
        )
    return detected_mime, content


def split_plain_text_into_chunks(text: str, chars_per_section: int = 3000) -> list[StudyChunk]:
    """Split markdown/plain text by headings or fixed-size sections with clear references."""
    lines = text.splitlines()
    chunks: list[StudyChunk] = []
    current_title = "Section 1"
    buf: list[str] = []
    sec_num = 1

    has_headings = any(re.match(r"^\s*#{1,3}\s+\S", ln) for ln in lines)
    if has_headings:
        for ln in lines:
            m = re.match(r"^\s*#{1,3}\s+(.+)$", ln)
            if m:
                if buf and "\n".join(buf).strip():
                    chunks.append(
                        StudyChunk(
                            ref=f"Section: {current_title}",
                            page_number=sec_num,
                            title=current_title,
                            text="\n".join(buf).strip(),
                        )
                    )
                    sec_num += 1
                    buf = []
                current_title = m.group(1).strip()
            else:
                buf.append(ln)
        if buf and "\n".join(buf).strip():
            chunks.append(
                StudyChunk(
                    ref=f"Section: {current_title}",
                    page_number=sec_num,
                    title=current_title,
                    text="\n".join(buf).strip(),
                )
            )
        return chunks

    clean = text.strip()
    for i in range(0, len(clean), chars_per_section):
        idx = (i // chars_per_section) + 1
        chunks.append(
            StudyChunk(
                ref=f"Section {idx}",
                page_number=idx,
                title=f"Section {idx}",
                text=clean[i : i + chars_per_section],
            )
        )
    return chunks
