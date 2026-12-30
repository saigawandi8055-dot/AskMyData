"""Independent practice endpoint. Reuses the existing ownership, quota and provider."""
from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import AppContainer, SessionContext, enforce_rate_limit, get_container
from app.api.routes_study import _get_owned_doc
from app.services.practice import PracticeRequest, PracticeSet, build_practice
from app.services.study_extract import StudyChunk

router = APIRouter(prefix="/practice", tags=["practice"])


@router.post("/{doc_id}/generate", response_model=PracticeSet)
def generate_practice(
    doc_id: str,
    body: PracticeRequest,
    session: SessionContext = Depends(enforce_rate_limit),
    container: AppContainer = Depends(get_container),
) -> PracticeSet:
    row = _get_owned_doc(doc_id, session, container)
    if row.get("expires_at") and datetime.fromisoformat(row["expires_at"]).replace(tzinfo=UTC) <= datetime.now(UTC):
        raise HTTPException(status_code=404, detail="Study document has expired.")
    meta = json.loads(row["pages_json"])
    raw_chunks = meta.get("chunks", []) if isinstance(meta, dict) else meta
    return build_practice(container.llm, container.quota, session.session_id,
                          [StudyChunk(**c) for c in raw_chunks], body)
