"""Query execution routes: ask, clarify, history, and feedback (verified queries)."""

from __future__ import annotations

import json
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import (
    AppContainer,
    SessionContext,
    enforce_rate_limit,
    get_container,
    get_owned_dataset,
    get_session,
)
from app.db.app_db import utcnow_iso
from app.models.schemas import (
    AskRequest,
    ClarifyRequest,
    FeedbackRequest,
    FeedbackResponse,
    HistoryItem,
    QueryResponse,
)

router = APIRouter(prefix="/datasets/{dataset_id}", tags=["query"])


@router.post("/ask", response_model=QueryResponse)
def ask_question(
    dataset_id: str,
    body: AskRequest,
    session: SessionContext = Depends(enforce_rate_limit),
    container: AppContainer = Depends(get_container),
) -> QueryResponse:
    dataset_row = get_owned_dataset(dataset_id, session, container)
    # An explicit request for the result is a read of the last completed answer,
    # not a new query. Never use an answer from another dataset.
    normalized = re.sub(r"[?.!]+$", "", body.question.strip().lower()).strip()
    if normalized in {
        "result", "results", "the result", "what is the result", "what are the results",
        "show the result", "show me the result", "show results", "show me the results",
        "explain the result", "explain this result", "explain that result",
        "what does this mean", "what does the result mean",
    }:
        if body.previous_history_id:
            previous = container.db.fetch_one(
                "SELECT * FROM query_history WHERE id = ? AND dataset_id = ? AND status = 'answer'",
                (body.previous_history_id, dataset_id),
            )
            if not previous:
                raise HTTPException(status_code=404, detail="Previous answer not found in this dataset.")
        else:
            previous = container.db.fetch_one(
                """SELECT * FROM query_history WHERE dataset_id = ? AND status = 'answer'
                   ORDER BY created_at DESC, rowid DESC LIMIT 1""",
                (dataset_id,),
            )
        quota = container.quota.get_quota(session.session_id)
        if not previous:
            return QueryResponse(
                question=body.question, status="unanswerable",
                message="Ask a question about your dataset first. I can then show or explain the result.",
                remaining_quota=quota.remaining, daily_quota_cap=quota.cap,
            )
        result = _restore_answer(previous)
        return result.model_copy(update={
            "question": body.question,
            "cached": True,
            "llm_calls": 0,
            "repair_attempts": 0,
            "message": f"Showing the previous answer to: {previous['question']}. No new SQL or AI request was run.",
            "remaining_quota": quota.remaining,
            "daily_quota_cap": quota.cap,
        })
    context = None
    if body.previous_history_id:
        prior = container.db.fetch_one(
            "SELECT question, sql FROM query_history WHERE id = ? AND dataset_id = ? AND status = 'answer'",
            (body.previous_history_id, dataset_id),
        )
        if not prior or not prior["sql"]:
            raise HTTPException(status_code=404, detail="Previous query not found in this dataset.")
        context = json.dumps({"previous_question": prior["question"][:1000], "previous_sql": prior["sql"][:3000]})
    return container.pipeline.ask(dataset_row, session.session_id, body.question, previous_context=context)


@router.post("/clarify", response_model=QueryResponse)
def clarify_question(
    dataset_id: str,
    body: ClarifyRequest,
    session: SessionContext = Depends(enforce_rate_limit),
    container: AppContainer = Depends(get_container),
) -> QueryResponse:
    dataset_row = get_owned_dataset(dataset_id, session, container)
    try:
        return container.pipeline.clarify(
            dataset_row=dataset_row,
            session_id=session.session_id,
            pending_id=body.pending_id,
            selections=body.selections,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history", response_model=list[HistoryItem])
def get_history(
    dataset_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[HistoryItem]:
    get_owned_dataset(dataset_id, session, container)
    rows = container.db.fetch_all(
        """
        SELECT * FROM query_history
        WHERE dataset_id = ?
        ORDER BY created_at DESC
        LIMIT 100
        """,
        (dataset_id,),
    )
    items: list[HistoryItem] = []
    for r in rows:
        chart = json.loads(r["chart_json"]) if r.get("chart_json") else None
        items.append(
            HistoryItem(
                id=r["id"],
                dataset_id=r["dataset_id"],
                question=r["question"],
                status=r["status"],
                sql=r.get("sql"),
                explanation=r.get("explanation"),
                assumptions=json.loads(r.get("assumptions_json") or "[]"),
                confidence_label=r.get("confidence_label"),
                row_count=r.get("row_count") or 0,
                execution_time_ms=r.get("execution_time_ms") or 0.0,
                chart_type=chart.get("type") if chart else None,
                warnings=json.loads(r.get("warnings_json") or "[]"),
                repair_attempts=r.get("repair_attempts") or 0,
                cached=bool(r.get("cached")),
                feedback=r.get("feedback"),
                feedback_note=r.get("feedback_note"),
                created_at=r["created_at"],
            )
        )
    return items


@router.get("/conversation", response_model=list[QueryResponse])
def get_conversation(
    dataset_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[QueryResponse]:
    """Restore completed results without re-running SQL or consuming model quota."""
    get_owned_dataset(dataset_id, session, container)
    rows = container.db.fetch_all(
        """
        SELECT * FROM query_history WHERE dataset_id = ? AND status != 'clarification'
        ORDER BY created_at DESC, rowid DESC LIMIT 30
        """, (dataset_id,),
    )
    return [_restore_answer(r) for r in reversed(rows)]


def _restore_answer(r: dict) -> QueryResponse:
    return QueryResponse(
        history_id=r["id"], question=r["question"], status=r["status"],
        sql=r["sql"], explanation=r["explanation"], assumptions=json.loads(r["assumptions_json"]),
        confidence=r["confidence"], confidence_label=r["confidence_label"],
        columns=json.loads(r["columns_json"]), rows=json.loads(r["rows_json"]),
        row_count=r["row_count"], truncated=bool(r["truncated"]),
        execution_time_ms=r["execution_time_ms"],
        chart=json.loads(r["chart_json"]) if r["chart_json"] else None,
        warnings=json.loads(r["warnings_json"]), applied_glossary=json.loads(r["applied_glossary_json"]),
        repair_attempts=r["repair_attempts"], llm_calls=r["llm_calls"], cached=bool(r["cached"]),
        answered_without_ai=bool(r["answered_without_ai"]), demo_answer=bool(r["demo_answer"]),
        history_feedback=r["feedback"], message=r["message"],
    )


@router.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(
    dataset_id: str,
    body: FeedbackRequest,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> FeedbackResponse:
    get_owned_dataset(dataset_id, session, container)
    h_row = container.db.fetch_one(
        "SELECT * FROM query_history WHERE id = ? AND dataset_id = ?",
        (body.history_id, dataset_id),
    )
    if not h_row:
        raise HTTPException(status_code=404, detail="History entry not found.")

    fid = f"fb_{uuid.uuid4().hex[:10]}"
    container.db.execute(
        """
        INSERT INTO feedback_entries (id, dataset_id, history_id, question, sql, verdict, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (fid, dataset_id, body.history_id, h_row["question"], h_row.get("sql"), body.verdict, body.note, utcnow_iso()),
    )
    container.db.execute(
        "UPDATE query_history SET feedback = ?, feedback_note = ? WHERE id = ?",
        (body.verdict, body.note, body.history_id),
    )

    verified_saved = False
    if body.verdict == "correct" and h_row.get("sql"):
        container.verified.save_verified(
            dataset_id=dataset_id,
            question=h_row["question"],
            sql=h_row["sql"],
            explanation=h_row.get("explanation") or "",
        )
        verified_saved = True

    return FeedbackResponse(
        id=fid,
        history_id=body.history_id,
        verdict=body.verdict,
        note=body.note,
        verified_saved=verified_saved,
    )
