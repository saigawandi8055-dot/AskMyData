"""Study Corner routes: upload/extract, list, generate tab on demand, glossary CRUD, markdown export, delete."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from app.api.deps import AppContainer, SessionContext, get_container, get_session
from app.db.app_db import utcnow_iso
from app.llm.base import LLMError, LLMNotConfiguredError, LLMRateLimitError
from app.services.study_extract import (
    StudyChunk,
    StudyExtractionError,
    extract_study_document,
    split_plain_text_into_chunks,
)
from app.services.study_pipeline import StudyMode, StudyPipeline, StudyTab

router = APIRouter(prefix="/study", tags=["study"])


class StudyGenerateRequest(BaseModel):
    mode: StudyMode = "study"
    tab: StudyTab = "summary"
    focus_on: str = Field(default="", max_length=120)
    regenerate: bool = False


class StudyGlossaryUpsert(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=500)
    source_pages: list[str] = Field(default_factory=list)


def _get_owned_doc(doc_id: str, session: SessionContext, container: AppContainer) -> dict[str, Any]:
    row = container.db.fetch_one("SELECT * FROM study_documents WHERE id = ?", (doc_id,))
    if not row:
        raise HTTPException(status_code=404, detail="Study document not found.")
    if row["owner_session_id"] == session.session_id:
        return row
    if session.user_id and row.get("user_id") == session.user_id:
        return row
    raise HTTPException(status_code=403, detail="You do not have access to this study document.")


def _doc_summary(row: dict[str, Any]) -> dict[str, Any]:
    meta = json.loads(row["pages_json"])
    chunks = meta.get("chunks", []) if isinstance(meta, dict) else meta
    return {
        "id": row["id"],
        "filename": row["filename"],
        "file_type": row["file_type"],
        "page_count": row["page_count"],
        "truncated": bool(meta.get("truncated", False)) if isinstance(meta, dict) else False,
        "truncation_note": meta.get("truncation_note") if isinstance(meta, dict) else None,
        "chunks": chunks,
        "cached_study_tabs": list(json.loads(row["analysis_study_json"] or "{}").keys()),
        "cached_work_tabs": list(json.loads(row["analysis_work_json"] or "{}").keys()),
        "created_at": row["created_at"],
        "expires_at": row.get("expires_at"),
    }


@router.get("")
def list_study_documents(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    if session.user_id:
        rows = container.db.fetch_all(
            "SELECT * FROM study_documents WHERE owner_session_id = ? OR user_id = ? ORDER BY created_at DESC",
            (session.session_id, session.user_id),
        )
    else:
        rows = container.db.fetch_all(
            "SELECT * FROM study_documents WHERE owner_session_id = ? ORDER BY created_at DESC",
            (session.session_id,),
        )
    return [_doc_summary(r) for r in rows]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_study_document(
    file: UploadFile | None = File(default=None),
    pasted_text: str | None = Form(default=None),
    title: str | None = Form(default=None),
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    if file is not None:
        content = await file.read()
        try:
            extracted = extract_study_document(
                filename=file.filename or "document.pdf",
                content=content,
                max_size_bytes=container.settings.study_max_upload_size_bytes,
                max_pages=container.settings.study_max_pages,
                max_chars=container.settings.study_max_chars,
            )
        except StudyExtractionError as exc:
            raise HTTPException(status_code=400, detail={"message": str(exc), "code": exc.code}) from exc
    elif pasted_text and pasted_text.strip():
        chunks = split_plain_text_into_chunks(pasted_text.strip())
        from app.services.study_extract import _apply_caps

        extracted = _apply_caps(
            chunks,
            (title or "Pasted Notes").strip() + ".txt",
            "txt",
            container.settings.study_max_pages,
            container.settings.study_max_chars,
        )
    else:
        raise HTTPException(status_code=400, detail="Upload a PDF, PPTX, DOCX, TXT, or MD file, or paste text.")

    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    expires_at = (
        (datetime.now(UTC) + timedelta(hours=container.settings.dataset_ttl_hours)).isoformat()
        if session.is_guest
        else None
    )
    pages_payload = {
        "truncated": extracted.truncated,
        "truncation_note": extracted.truncation_note,
        "chunks": [
            {
                "ref": c.ref,
                "page_number": c.page_number,
                "title": c.title,
                "text": c.text,
            }
            for c in extracted.chunks
        ],
    }

    container.db.execute(
        """
        INSERT INTO study_documents (
            id, owner_session_id, user_id, filename, file_type, page_count,
            pages_json, analysis_study_json, analysis_work_json, created_at, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '{}', '{}', ?, ?)
        """,
        (
            doc_id,
            session.session_id,
            session.user_id,
            extracted.filename[:160],
            extracted.file_type,
            extracted.kept_units,
            json.dumps(pages_payload),
            utcnow_iso(),
            expires_at,
        ),
    )
    row = container.db.fetch_one("SELECT * FROM study_documents WHERE id = ?", (doc_id,))
    assert row is not None
    return _doc_summary(row)


@router.get("/{doc_id}")
def get_study_document(
    doc_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    row = _get_owned_doc(doc_id, session, container)
    return _doc_summary(row)


@router.post("/{doc_id}/generate")
def generate_study_tab(
    doc_id: str,
    body: StudyGenerateRequest,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    row = _get_owned_doc(doc_id, session, container)
    col_name = "analysis_study_json" if body.mode == "study" else "analysis_work_json"
    cache_dict: dict[str, Any] = json.loads(row[col_name] or "{}")
    cache_key = f"{body.tab}::{body.focus_on.strip().lower()}"

    if not body.regenerate and cache_key in cache_dict:
        cached = dict(cache_dict[cache_key])
        cached["cached"] = True
        cached["llm_calls"] = 0
        q = container.quota.get_quota(session.session_id)
        cached["remaining_quota"] = q.remaining
        cached["daily_quota_cap"] = q.cap
        return cached

    meta = json.loads(row["pages_json"])
    raw_chunks = meta.get("chunks", []) if isinstance(meta, dict) else meta
    chunks = [StudyChunk(**c) for c in raw_chunks]

    pipeline = StudyPipeline(container.llm, container.quota)
    try:
        result = pipeline.generate_tab(
            session_id=session.session_id,
            chunks=chunks,
            mode=body.mode,
            tab=body.tab,
            focus_on=body.focus_on,
        )
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Save generated key_terms into per-document study_glossary_entries if empty
    if body.tab == "key_terms":
        for item in result["data"].get("items", []):
            term = str(item.get("term", "")).strip()
            defn = str(item.get("definition", "")).strip()
            refs = [s.get("ref", "") for s in item.get("sources", []) if s.get("ref")]
            if term and defn:
                now = utcnow_iso()
                container.db.execute(
                    """
                    INSERT INTO study_glossary_entries
                        (id, document_id, term, term_normalized, definition, source_pages_json, source, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'ai_extracted', ?, ?)
                    ON CONFLICT(document_id, term_normalized) DO NOTHING
                    """,
                    (
                        f"sg_{uuid.uuid4().hex[:12]}",
                        doc_id,
                        term,
                        term.lower(),
                        defn,
                        json.dumps(refs),
                        now,
                        now,
                    ),
                )

    result["cached"] = False
    cache_dict[cache_key] = result
    container.db.execute(
        f"UPDATE study_documents SET {col_name} = ? WHERE id = ?",  # noqa: S608
        (json.dumps(cache_dict), doc_id),
    )
    q = container.quota.get_quota(session.session_id)
    result["remaining_quota"] = q.remaining
    result["daily_quota_cap"] = q.cap
    return result


@router.get("/{doc_id}/glossary")
def list_study_glossary(
    doc_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    _get_owned_doc(doc_id, session, container)
    rows = container.db.fetch_all(
        "SELECT id, document_id, term, definition, source_pages_json, source, created_at, updated_at FROM study_glossary_entries WHERE document_id = ? ORDER BY term",
        (doc_id,),
    )
    return [
        {
            "id": r["id"],
            "document_id": r["document_id"],
            "term": r["term"],
            "definition": r["definition"],
            "source_pages": json.loads(r["source_pages_json"] or "[]"),
            "source": r["source"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


@router.post("/{doc_id}/glossary", status_code=status.HTTP_201_CREATED)
def upsert_study_glossary(
    doc_id: str,
    body: StudyGlossaryUpsert,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    _get_owned_doc(doc_id, session, container)
    now = utcnow_iso()
    norm = body.term.strip().lower()
    entry_id = f"sg_{uuid.uuid4().hex[:12]}"
    container.db.execute(
        """
        INSERT INTO study_glossary_entries
            (id, document_id, term, term_normalized, definition, source_pages_json, source, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, 'user_edit', ?, ?)
        ON CONFLICT(document_id, term_normalized)
        DO UPDATE SET term = excluded.term, definition = excluded.definition, source = 'user_edit', updated_at = excluded.updated_at
        """,
        (entry_id, doc_id, body.term.strip(), norm, body.definition.strip(), json.dumps(body.source_pages), now, now),
    )
    row = container.db.fetch_one(
        "SELECT * FROM study_glossary_entries WHERE document_id = ? AND term_normalized = ?",
        (doc_id, norm),
    )
    assert row is not None
    return {
        "id": row["id"],
        "document_id": row["document_id"],
        "term": row["term"],
        "definition": row["definition"],
        "source_pages": json.loads(row["source_pages_json"] or "[]"),
        "source": row["source"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.delete("/{doc_id}/glossary/{entry_id}")
def delete_study_glossary(
    doc_id: str,
    entry_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    _get_owned_doc(doc_id, session, container)
    container.db.execute(
        "DELETE FROM study_glossary_entries WHERE id = ? AND document_id = ?",
        (entry_id, doc_id),
    )
    return {"message": "Glossary term deleted."}


@router.get("/{doc_id}/export")
def export_study_markdown(
    doc_id: str,
    mode: Literal["study", "work"] = "study",
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> Response:
    row = _get_owned_doc(doc_id, session, container)
    col_name = "analysis_study_json" if mode == "study" else "analysis_work_json"
    cache_dict: dict[str, Any] = json.loads(row[col_name] or "{}")
    lines = [f"# {row['filename']} — {mode.title()} Brief\n"]
    for key, val in cache_dict.items():
        tab_name = key.split("::")[0].replace("_", " ").title()
        lines.append(f"\n## {tab_name}\n")
        data = val.get("data", {})
        if data.get("overview"):
            lines.append(f"{data['overview']}\n")
        for sec in data.get("sections", []):
            refs = ", ".join(s.get("ref", "") for s in sec.get("sources", []))
            lines.append(f"### {sec.get('title')}\n{sec.get('summary')} *(Sources: {refs})*\n")
        for item in data.get("items", []):
            refs = ", ".join(s.get("ref", "") for s in item.get("sources", []))
            if "question" in item:
                lines.append(
                    f"- **[{item.get('marks', '')}] {item['question']}**\n  Answer: {item.get('model_answer', '')} *(Sources: {refs})*"
                )
            elif "term" in item:
                lines.append(f"- **{item['term']}**: {item.get('definition', '')} *(Sources: {refs})*")
            elif "action" in item:
                lines.append(
                    f"- **{item['action']}** — Owner: {item.get('owner', 'Not stated')} | Deadline: {item.get('deadline', 'Not stated')} *(Sources: {refs})*"
                )
            else:
                lines.append(f"- {item.get('point', '')} *(Sources: {refs})*")

    md = "\n".join(lines)
    return Response(
        content=md.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="study-brief-{doc_id}.md"'},
    )


@router.delete("/{doc_id}")
def delete_study_document(
    doc_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    _get_owned_doc(doc_id, session, container)
    container.db.execute("DELETE FROM study_documents WHERE id = ?", (doc_id,))
    return {"message": "Study document deleted."}
