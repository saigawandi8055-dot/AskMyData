"""Business glossary CRUD routes (GET/POST/PUT/DELETE)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import AppContainer, SessionContext, get_container, get_owned_dataset, get_session
from app.models.schemas import GlossaryCreateRequest, GlossaryEntry, GlossaryUpdateRequest

router = APIRouter(prefix="/datasets/{dataset_id}/glossary", tags=["glossary"])


@router.get("", response_model=list[GlossaryEntry])
def list_glossary(
    dataset_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[GlossaryEntry]:
    get_owned_dataset(dataset_id, session, container)
    return container.glossary.list_entries(dataset_id)


@router.post("", response_model=GlossaryEntry, status_code=status.HTTP_201_CREATED)
def create_glossary_entry(
    dataset_id: str,
    body: GlossaryCreateRequest,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> GlossaryEntry:
    get_owned_dataset(dataset_id, session, container)
    entry = container.glossary.upsert_entry(
        dataset_id=dataset_id,
        term=body.term,
        definition=body.definition,
        source="manual",
    )
    container.cache.invalidate_dataset(dataset_id)
    return entry


@router.put("/{entry_id}", response_model=GlossaryEntry)
def update_glossary_entry(
    dataset_id: str,
    entry_id: str,
    body: GlossaryUpdateRequest,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> GlossaryEntry:
    get_owned_dataset(dataset_id, session, container)
    updated = container.glossary.update_entry(
        dataset_id=dataset_id,
        entry_id=entry_id,
        term=body.term,
        definition=body.definition,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Glossary entry not found.")
    container.cache.invalidate_dataset(dataset_id)
    return updated


@router.delete("/{entry_id}")
def delete_glossary_entry(
    dataset_id: str,
    entry_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    get_owned_dataset(dataset_id, session, container)
    deleted = container.glossary.delete_entry(dataset_id, entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Glossary entry not found.")
    container.cache.invalidate_dataset(dataset_id)
    return {"message": "Glossary entry deleted.", "id": entry_id}
