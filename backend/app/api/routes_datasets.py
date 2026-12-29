"""Dataset upload (single/multi CSV & multi-sheet XLSX), sample retail dataset, schema, relationships, quality, delete, export."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status

from app.api.deps import AppContainer, SessionContext, get_container, get_owned_dataset, get_session
from app.db.app_db import utcnow_iso
from app.db.session_db import QueryExecutionError, execute_readonly_query
from app.models.schemas import (
    DataQualitySummary,
    DatasetSummary,
    PdfConfirmRequest,
    PdfDetectedTableSchema,
    PdfPreviewResponse,
    Relationship,
    RelationshipUpdateRequest,
    TableProfile,
)
from app.services.cleanup import delete_dataset_files_and_record
from app.services.exports import export_csv, export_html_report, export_pdf_report
from app.services.ingest import (
    IngestionError,
    build_sample_retail_tables,
    build_sqlite_and_profile,
    compute_data_quality_summary,
    generate_example_questions,
    sniff_and_read_file,
)
from app.services.pdf_tables import (
    PdfExtractionError,
    confirmed_pdf_tables_to_dataframes,
    extract_pdf_tables_preview,
)
from app.services.relationships import detect_relationships

router = APIRouter(prefix="/datasets", tags=["datasets"])


def _row_to_summary(row: dict[str, Any]) -> DatasetSummary:
    tables = [TableProfile.model_validate(t) for t in json.loads(row["schema_json"])]
    rels = [Relationship.model_validate(r) for r in json.loads(row.get("relationships_json") or "[]")]
    return DatasetSummary(
        id=row["id"],
        name=row["name"],
        source_type=row["source_type"],
        is_sample=bool(row["is_sample"]),
        table_count=row["table_count"],
        total_rows=row["total_rows"],
        created_at=row["created_at"],
        expires_at=row.get("expires_at"),
        tables=tables,
        relationships=rels,
        example_questions=generate_example_questions(tables),
    )


def _persist_dataset(
    container: AppContainer,
    session: SessionContext,
    name: str,
    source_type: str,
    is_sample: bool,
    raw_tables: list[tuple[str, pd.DataFrame]],
) -> DatasetSummary:
    dataset_id = f"ds_{uuid.uuid4().hex[:12]}"
    db_path = container.settings.datasets_dir / f"{dataset_id}.sqlite"
    tables, schema_hash, total_rows = build_sqlite_and_profile(raw_tables, db_path)
    rels = detect_relationships(tables, db_path)

    now = utcnow_iso()
    expires_at: str | None = None
    if session.is_guest:
        expires_at = (
            datetime.now(UTC) + timedelta(hours=container.settings.dataset_ttl_hours)
        ).isoformat()

    container.db.execute(
        """
        INSERT INTO datasets (
            id, owner_session_id, user_id, name, source_type, is_sample,
            db_path, schema_json, schema_hash, relationships_json,
            total_rows, table_count, created_at, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            dataset_id,
            session.session_id,
            session.user_id,
            name[:120],
            source_type,
            1 if is_sample else 0,
            str(db_path),
            json.dumps([t.model_dump() for t in tables]),
            schema_hash,
            json.dumps([r.model_dump() for r in rels]),
            total_rows,
            len(tables),
            now,
            expires_at,
        ),
    )
    row = container.db.fetch_one("SELECT * FROM datasets WHERE id = ?", (dataset_id,))
    assert row is not None
    return _row_to_summary(row)


@router.get("", response_model=list[DatasetSummary])
def list_datasets(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[DatasetSummary]:
    if session.user_id:
        rows = container.db.fetch_all(
            "SELECT * FROM datasets WHERE owner_session_id = ? OR user_id = ? ORDER BY created_at DESC",
            (session.session_id, session.user_id),
        )
    else:
        rows = container.db.fetch_all(
            "SELECT * FROM datasets WHERE owner_session_id = ? ORDER BY created_at DESC",
            (session.session_id,),
        )
    return [_row_to_summary(r) for r in rows]


@router.post("/upload", response_model=DatasetSummary, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    files: list[UploadFile] = File(...),
    name: str | None = Form(default=None),
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DatasetSummary:
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one CSV or XLSX file.")
    if len(files) > container.settings.max_upload_files:
        raise HTTPException(
            status_code=400,
            detail=f"You can upload at most {container.settings.max_upload_files} files per dataset.",
        )

    all_tables: list[tuple[str, pd.DataFrame]] = []
    total_bytes = 0
    for f in files:
        content = await f.read()
        total_bytes += len(content)
        if total_bytes > container.settings.max_upload_size_bytes * 2:
            raise HTTPException(
                status_code=413,
                detail="Combined upload size exceeds the allowed limit.",
            )
        try:
            parsed = sniff_and_read_file(
                filename=f.filename or "upload.csv",
                content=content,
                max_size_bytes=container.settings.max_upload_size_bytes,
                max_rows=container.settings.max_upload_rows,
            )
            all_tables.extend(parsed)
        except IngestionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    dataset_name = (name or "").strip() or (
        Path(files[0].filename or "Uploaded Dataset").stem
        if len(files) == 1
        else f"Multi-table ({len(all_tables)} tables)"
    )
    return _persist_dataset(container, session, dataset_name, "upload", False, all_tables)


@router.post("/pdf/preview", response_model=PdfPreviewResponse)
async def preview_pdf_tables(
    file: UploadFile = File(...),
    _session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> PdfPreviewResponse:
    content = await file.read()
    try:
        preview = extract_pdf_tables_preview(
            filename=file.filename or "document.pdf",
            content=content,
            max_size_bytes=container.settings.max_upload_size_bytes,
        )
    except PdfExtractionError as exc:
        raise HTTPException(status_code=400, detail={"message": str(exc), "code": exc.code}) from exc

    return PdfPreviewResponse(
        filename=preview.filename,
        page_count=preview.page_count,
        warning=preview.warning,
        merge_notes=preview.merge_notes,
        tables=[
            PdfDetectedTableSchema(
                id=t.id,
                table_name=t.table_name,
                page_number=t.page_number,
                page_end=t.page_end,
                merged=t.merged,
                first_row_is_header=t.first_row_is_header,
                columns=t.columns,
                rows=t.rows,
                row_count=t.row_count,
            )
            for t in preview.tables
        ],
    )


@router.post("/pdf/confirm", response_model=DatasetSummary, status_code=status.HTTP_201_CREATED)
def confirm_pdf_tables(
    body: PdfConfirmRequest,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DatasetSummary:
    try:
        raw_tables = confirmed_pdf_tables_to_dataframes(
            [t.model_dump() for t in body.tables],
            max_rows=container.settings.max_upload_rows,
        )
    except PdfExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    dataset_name = (body.name or "").strip() or f"PDF Tables ({len(raw_tables)})"
    return _persist_dataset(container, session, dataset_name, "upload", False, raw_tables)


@router.post("/sample", response_model=DatasetSummary, status_code=status.HTTP_201_CREATED)
def load_sample_dataset(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DatasetSummary:
    raw_tables = build_sample_retail_tables()
    return _persist_dataset(
        container,
        session,
        name="Sample Retail Store",
        source_type="sample",
        is_sample=True,
        raw_tables=raw_tables,
    )


@router.get("/{dataset_id}/schema", response_model=DatasetSummary)
def get_schema(
    dataset_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DatasetSummary:
    row = get_owned_dataset(dataset_id, session, container)
    return _row_to_summary(row)


@router.get("/{dataset_id}/preview")
def preview_table(
    dataset_id: str,
    table: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    row = get_owned_dataset(dataset_id, session, container)
    tables = {t["name"]: t for t in json.loads(row["schema_json"])}
    if table not in tables:
        raise HTTPException(status_code=404, detail="Table not found.")
    # Only identifiers from the owned dataset's stored schema are accepted.
    quoted = '"' + table.replace('"', '""') + '"'
    try:
        result = execute_readonly_query(
            Path(row["db_path"]), f"SELECT * FROM {quoted} LIMIT 20",  # noqa: S608
            max_rows=20, timeout_seconds=container.settings.sql_timeout_seconds,
        )
    except QueryExecutionError as exc:
        raise HTTPException(status_code=400, detail="Could not read this table.") from exc
    return {"columns": result.columns, "rows": result.rows, "total_rows": tables[table]["row_count"]}


@router.put("/{dataset_id}/relationships", response_model=list[Relationship])
def update_relationships(
    dataset_id: str,
    body: RelationshipUpdateRequest,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> list[Relationship]:
    row = get_owned_dataset(dataset_id, session, container)
    tables = [TableProfile.model_validate(t) for t in json.loads(row["schema_json"])]
    schema_map = {t.name: {c.name for c in t.columns} for t in tables}

    for rel in body.relationships:
        if rel.from_table not in schema_map or rel.from_column not in schema_map[rel.from_table]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid source column {rel.from_table}.{rel.from_column}.",
            )
        if rel.to_table not in schema_map or rel.to_column not in schema_map[rel.to_table]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid target column {rel.to_table}.{rel.to_column}.",
            )

    container.db.execute(
        "UPDATE datasets SET relationships_json = ? WHERE id = ?",
        (json.dumps([r.model_dump() for r in body.relationships]), dataset_id),
    )
    container.cache.invalidate_dataset(dataset_id)
    return body.relationships


@router.get("/{dataset_id}/quality", response_model=DataQualitySummary)
def get_data_quality(
    dataset_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DataQualitySummary:
    row = get_owned_dataset(dataset_id, session, container)
    tables = [TableProfile.model_validate(t) for t in json.loads(row["schema_json"])]
    return compute_data_quality_summary(dataset_id, tables, Path(row["db_path"]))


@router.get("/{dataset_id}/export/{history_id}")
def export_result(
    dataset_id: str,
    history_id: str,
    fmt: str = "csv",
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> Response:
    ds_row = get_owned_dataset(dataset_id, session, container)
    h_row = container.db.fetch_one(
        "SELECT * FROM query_history WHERE id = ? AND dataset_id = ?",
        (history_id, dataset_id),
    )
    if not h_row:
        raise HTTPException(status_code=404, detail="Query result not found.")

    payload = {
        "question": h_row["question"],
        "sql": h_row["sql"],
        "explanation": h_row["explanation"],
        "confidence_label": h_row["confidence_label"],
        "assumptions": json.loads(h_row["assumptions_json"] or "[]"),
        "columns": json.loads(h_row["columns_json"] or "[]"),
        "rows": json.loads(h_row["rows_json"] or "[]"),
        "chart": json.loads(h_row["chart_json"]) if h_row["chart_json"] else None,
        "created_at": h_row["created_at"],
    }

    if fmt == "csv":
        data = export_csv(payload["columns"], payload["rows"])
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="askmydata-{history_id}.csv"'},
        )
    if fmt == "html":
        data = export_html_report(payload, ds_row["name"])
        return Response(
            content=data,
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="askmydata-{history_id}.html"'},
        )
    if fmt == "pdf":
        data = export_pdf_report(payload, ds_row["name"])
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="askmydata-{history_id}.pdf"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported format. Use csv, html, or pdf.")


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    row = get_owned_dataset(dataset_id, session, container)
    delete_dataset_files_and_record(container.db, dataset_id, row["db_path"])
    return {"message": "Dataset and all associated files deleted.", "id": dataset_id}
