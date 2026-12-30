"""Study Corner routes: upload/extract, list, generate tab on demand, glossary CRUD, markdown export, delete."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.api.deps import AppContainer, SessionContext, get_container, get_session
from app.db.app_db import utcnow_iso
from app.llm.base import LLMError, LLMNotConfiguredError, LLMRateLimitError
from app.services.study_extract import (
    StudyChunk,
    StudyExtractionError,
    extract_study_document,
    split_plain_text_into_chunks,
    validate_study_image,
)
from app.services.study_pipeline import StudyMode, StudyPipeline, StudyTab, revision_request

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


class StudyChatRequest(BaseModel):
    message: str = Field(default="", max_length=4000)
    focus_on: str = Field(default="", max_length=120)
    history: list[dict[str, str]] = Field(default_factory=list)
    regenerate: bool = False


def _build_study_chat_cache_key(
    doc_id: str,
    focus_on: str,
    message: str,
    history: list[dict[str, str]],
) -> str:
    norm_msg = re.sub(r"\s+", " ", message.strip().lower())
    norm_focus = re.sub(r"\s+", " ", focus_on.strip().lower())
    hist_tail = json.dumps(history[-4:], sort_keys=True)
    version = "revision-v3" if revision_request(message) else "tutor-v2"
    raw = f"{version}|{doc_id}|{norm_focus}|{norm_msg}|{hist_tail}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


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
        content = await file.read(container.settings.study_max_upload_size_bytes + 1)
        try:
            extracted = await run_in_threadpool(extract_study_document,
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
    cache_key = f"{body.tab}::{body.focus_on.strip().lower()}::tutor-v2"

    if body.tab == "revision_questions":
        cache_key = cache_key.removesuffix("tutor-v2") + "revision-v3"
    if not body.regenerate and cache_key in cache_dict:
        cached = dict(cache_dict[cache_key])
        if not (cached.get("basic_mode") and container.llm.is_configured):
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
    if body.tab == "key_terms" and not result.get("basic_mode"):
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
    if not result.get("basic_mode") and (body.tab != "revision_questions" or result["data"].get("items")):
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
        if data.get("diagram_mermaid"):
            lines.append(f"```mermaid\n{data['diagram_mermaid']}\n```\n")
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
                extra = f" — *{item['why_it_matters']}*" if item.get("why_it_matters") else ""
                lines.append(f"- **{item['term']}**: {item.get('definition', '')}{extra} *(Sources: {refs})*")
            elif "action" in item:
                lines.append(
                    f"- **{item['action']}** — Owner: {item.get('owner', 'Not stated')} | Deadline: {item.get('deadline', 'Not stated')} *(Sources: {refs})*"
                )
            else:
                heading = f"**{item['section_ref']} — {item['title']}**: " if item.get("section_ref") or item.get("title") else ""
                lines.append(f"- {heading}{item.get('point', '')} *(Sources: {refs})*")

    md = "\n".join(lines)
    return Response(
        content=md.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="study-brief-{doc_id}.md"'},
    )


async def _parse_chat_request(
    request: Request,
    max_image_bytes: int,
) -> tuple[str, str, list[dict[str, str]], list[tuple[str, bytes]] | None, str | None, bool]:
    """Parse either JSON or multipart/form-data (with optional image) for /study chat."""
    ctype = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in ctype:
        form = await request.form()
        message = str(form.get("message") or "")
        focus_on = str(form.get("focus_on") or "")[:120]
        regenerate = str(form.get("regenerate") or "").strip().lower() in {"1", "true", "yes"}
        raw_hist = str(form.get("history_json") or "[]")
        try:
            parsed_hist = json.loads(raw_hist)
            history = parsed_hist if isinstance(parsed_hist, list) else []
        except json.JSONDecodeError:
            history = []

        images: list[tuple[str, bytes]] | None = None
        image_name: str | None = None
        upload = form.get("image")
        if upload is not None and hasattr(upload, "read"):
            img_bytes = await upload.read()
            if img_bytes or getattr(upload, "filename", None):
                try:
                    mime, valid_bytes = validate_study_image(
                        getattr(upload, "filename", None) or "image.png",
                        getattr(upload, "content_type", None),
                        img_bytes,
                        max_size_bytes=min(max_image_bytes, 10 * 1024 * 1024),
                    )
                except StudyExtractionError as exc:
                    raise HTTPException(status_code=400, detail={"message": str(exc), "code": exc.code}) from exc
                images = [(mime, valid_bytes)]
                image_name = (getattr(upload, "filename", None) or "image")[:160]
        return message, focus_on, history, images, image_name, regenerate

    try:
        raw_body = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid JSON request payload.") from exc
    req = StudyChatRequest.model_validate(raw_body)
    return req.message, req.focus_on, req.history, None, None, req.regenerate


@router.post("/chat")
async def chat_study_standalone(
    request: Request,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Ask a study question or analyze an attached image without a pre-uploaded document."""
    message, focus_on, history, images, image_name, _regenerate = await _parse_chat_request(
        request, container.settings.study_max_upload_size_bytes
    )
    pipeline = StudyPipeline(container.llm, container.quota)
    try:
        result = await run_in_threadpool(pipeline.chat,
            session_id=session.session_id,
            chunks=[],
            message=message,
            history=history,
            focus_on=focus_on,
            images=images,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    q = container.quota.get_quota(session.session_id)
    result["remaining_quota"] = q.remaining
    result["daily_quota_cap"] = q.cap
    result["image_name"] = image_name
    return result


@router.get("/{doc_id}/chat")
def list_study_chat_history(
    doc_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    _get_owned_doc(doc_id, session, container)
    rows = container.db.fetch_all(
        """
        SELECT id, document_id, role, content, citations_json, has_image, image_name, basic_mode, created_at
        FROM study_chat_messages
        WHERE document_id = ?
        ORDER BY created_at ASC
        """,
        (doc_id,),
    )
    return [
        {
            "id": r["id"],
            "document_id": r["document_id"],
            "role": r["role"],
            "content": r["content"],
            "citations": json.loads(r["citations_json"] or "[]"),
            "has_image": bool(r["has_image"]),
            "image_name": r.get("image_name"),
            "basic_mode": bool(r["basic_mode"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


@router.delete("/{doc_id}/chat")
def clear_study_chat_history(
    doc_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    _get_owned_doc(doc_id, session, container)
    container.db.execute("DELETE FROM study_chat_messages WHERE document_id = ?", (doc_id,))
    return {"message": "Chat history cleared."}


@router.post("/{doc_id}/chat")
async def chat_study_document(
    doc_id: str,
    request: Request,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Conversational follow-up over a study document (supports optional attached image)."""
    row = _get_owned_doc(doc_id, session, container)
    message, focus_on, client_history, images, image_name, regenerate = await _parse_chat_request(
        request, container.settings.study_max_upload_size_bytes
    )

    meta = json.loads(row["pages_json"])
    raw_chunks = meta.get("chunks", []) if isinstance(meta, dict) else meta
    chunks = [StudyChunk(**c) for c in raw_chunks]

    # Prefer DB-stored recent history when client didn't send explicit history
    history = client_history
    if not history:
        db_hist = container.db.fetch_all(
            "SELECT role, content FROM study_chat_messages WHERE document_id = ? ORDER BY created_at DESC LIMIT 8",
            (doc_id,),
        )
        history = [{"role": r["role"], "content": r["content"]} for r in reversed(db_hist)]

    cache_history = history
    if (
        not client_history
        and len(cache_history) >= 2
        and cache_history[-2]["role"] == "user"
        and cache_history[-1]["role"] == "assistant"
        and re.sub(r"\s+", " ", cache_history[-2]["content"].strip().lower())
        == re.sub(r"\s+", " ", message.strip().lower())
    ):
        cache_history = cache_history[:-2]

    cache_key: str | None = None
    result: dict[str, Any] | None = None
    if not images and message.strip():
        cache_key = _build_study_chat_cache_key(doc_id, focus_on, message, cache_history)
        if not regenerate:
            cached_row = container.db.fetch_one(
                "SELECT response_json FROM study_chat_cache WHERE cache_key = ? AND document_id = ?",
                (cache_key, doc_id),
            )
            if cached_row:
                try:
                    cached_payload = json.loads(cached_row["response_json"])
                    if isinstance(cached_payload, dict) and not cached_payload.get("basic_mode"):
                        result = {**cached_payload, "cached": True, "llm_calls": 0}
                except json.JSONDecodeError:
                    result = None

    if result is None:
        pipeline = StudyPipeline(container.llm, container.quota)
        try:
            result = await run_in_threadpool(pipeline.chat,
                session_id=session.session_id,
                chunks=chunks,
                message=message,
                history=history,
                focus_on=focus_on,
                images=images,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        result["cached"] = False
        if cache_key and not images and not result.get("basic_mode") and result.get("llm_calls", 0) > 0:
            container.db.execute(
                """
                INSERT OR REPLACE INTO study_chat_cache (cache_key, document_id, response_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (cache_key, doc_id, json.dumps(result, default=str), utcnow_iso()),
            )

    # Persist conversation turns consistently with study_documents TTL (cascade delete)
    now_user = utcnow_iso()
    user_msg_id = f"scm_{uuid.uuid4().hex[:12]}"
    user_display = message.strip() or f"Explain attached image ({image_name or 'image'})"
    container.db.execute(
        """
        INSERT INTO study_chat_messages
            (id, document_id, owner_session_id, role, content, citations_json, has_image, image_name, basic_mode, created_at)
        VALUES (?, ?, ?, 'user', ?, '[]', ?, ?, 0, ?)
        """,
        (user_msg_id, doc_id, session.session_id, user_display, 1 if images else 0, image_name, now_user),
    )

    now_asst = utcnow_iso()
    asst_msg_id = f"scm_{uuid.uuid4().hex[:12]}"
    container.db.execute(
        """
        INSERT INTO study_chat_messages
            (id, document_id, owner_session_id, role, content, citations_json, has_image, image_name, basic_mode, created_at)
        VALUES (?, ?, ?, 'assistant', ?, ?, 0, NULL, ?, ?)
        """,
        (
            asst_msg_id,
            doc_id,
            session.session_id,
            result["answer"],
            json.dumps(result.get("citations", [])),
            1 if result.get("basic_mode") else 0,
            now_asst,
        ),
    )

    q = container.quota.get_quota(session.session_id)
    result["id"] = asst_msg_id
    result["user_message_id"] = user_msg_id
    result["remaining_quota"] = q.remaining
    result["daily_quota_cap"] = q.cap
    result["image_name"] = image_name
    return result


@router.delete("/{doc_id}")
def delete_study_document(
    doc_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    _get_owned_doc(doc_id, session, container)
    container.db.execute("DELETE FROM study_documents WHERE id = ?", (doc_id,))
    return {"message": "Study document deleted."}
