"""Pydantic v2 models for datasets, schema, pipeline, glossary, feedback, and exports."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ColumnType = Literal["numeric", "date", "text", "boolean"]
ChartType = Literal["bar", "line", "pie", "table"]
ConfidenceLabel = Literal["High", "Medium", "Low"]


class ColumnProfile(BaseModel):
    name: str
    original_name: str
    type: ColumnType
    sql_type: str
    null_count: int
    null_pct: float
    distinct_count: int
    sample_values: list[str] = Field(default_factory=list)
    is_primary_key_candidate: bool = False


class TableProfile(BaseModel):
    name: str
    original_name: str
    row_count: int
    columns: list[ColumnProfile]


class Relationship(BaseModel):
    id: str
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    confidence: float = Field(ge=0.0, le=1.0)
    overlap_ratio: float = Field(ge=0.0, le=1.0, default=0.0)
    confirmed: bool = False
    source: Literal["auto", "user"] = "auto"


class RelationshipUpdateRequest(BaseModel):
    relationships: list[Relationship]


class DatasetSummary(BaseModel):
    id: str
    name: str
    source_type: Literal["upload", "sample"]
    is_sample: bool = False
    table_count: int
    total_rows: int
    created_at: str
    expires_at: str | None = None
    tables: list[TableProfile]
    relationships: list[Relationship] = Field(default_factory=list)
    example_questions: list[str] = Field(default_factory=list)


class DataQualityColumnIssue(BaseModel):
    table: str
    column: str
    null_pct: float
    distinct_count: int
    issue: str


class DataQualitySummary(BaseModel):
    dataset_id: str
    total_tables: int
    total_rows: int
    total_columns: int
    overall_null_pct: float
    duplicate_row_tables: list[str] = Field(default_factory=list)
    issues: list[DataQualityColumnIssue] = Field(default_factory=list)


# --- LLM structured outputs ---


class AmbiguityOption(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=400)


class AmbiguousTerm(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=300)
    options: list[AmbiguityOption] = Field(min_length=2, max_length=4)


class AmbiguityCheckResult(BaseModel):
    is_ambiguous: bool
    terms: list[AmbiguousTerm] = Field(default_factory=list)


class SqlGenerationResult(BaseModel):
    sql: str = ""
    explanation: str = ""
    assumptions: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    unanswerable: bool = False
    unanswerable_reason: str = ""


# --- Glossary ---


class GlossaryEntry(BaseModel):
    id: str
    dataset_id: str
    term: str
    definition: str
    source: Literal["user_choice", "user_edit", "manual"] = "manual"
    created_at: str
    updated_at: str


class GlossaryCreateRequest(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=500)


class GlossaryUpdateRequest(BaseModel):
    term: str | None = Field(default=None, min_length=1, max_length=120)
    definition: str | None = Field(default=None, min_length=1, max_length=500)


# --- Ask & Clarify ---


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    previous_history_id: str | None = Field(default=None, max_length=64)


class ClarifySelection(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    option_id: str | None = None
    label: str | None = None
    definition: str = Field(min_length=1, max_length=500)


class ClarifyRequest(BaseModel):
    pending_id: str = Field(min_length=1, max_length=64)
    selections: list[ClarifySelection] = Field(min_length=1)


class ChartConfig(BaseModel):
    type: ChartType
    x_key: str | None = None
    y_keys: list[str] = Field(default_factory=list)
    reason: str = ""


class QueryResponse(BaseModel):
    status: Literal["answer", "clarification", "unanswerable", "blocked", "error"]
    history_id: str | None = None
    question: str
    # Clarification fields
    pending_id: str | None = None
    terms: list[AmbiguousTerm] = Field(default_factory=list)
    applied_glossary: list[dict[str, str]] = Field(default_factory=list)
    # Answer fields
    sql: str | None = None
    explanation: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    confidence: float | None = None
    confidence_label: ConfidenceLabel | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    execution_time_ms: float = 0.0
    chart: ChartConfig | None = None
    warnings: list[str] = Field(default_factory=list)
    repair_attempts: int = 0
    llm_calls: int = 0
    cached: bool = False
    answered_without_ai: bool = False
    demo_answer: bool = False
    queue_wait_seconds: int = 0
    history_feedback: Literal["correct", "wrong"] | None = None
    # Failure/unanswerable/blocked message
    message: str | None = None
    error_code: str | None = None
    remaining_quota: int | None = None
    daily_quota_cap: int | None = None


class HistoryItem(BaseModel):
    id: str
    dataset_id: str
    question: str
    status: str
    sql: str | None = None
    explanation: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    confidence_label: str | None = None
    row_count: int = 0
    execution_time_ms: float = 0.0
    chart_type: str | None = None
    warnings: list[str] = Field(default_factory=list)
    repair_attempts: int = 0
    cached: bool = False
    feedback: str | None = None
    feedback_note: str | None = None
    created_at: str


class FeedbackRequest(BaseModel):
    history_id: str = Field(min_length=1, max_length=64)
    verdict: Literal["correct", "wrong"]
    note: str = Field(default="", max_length=500)


class FeedbackResponse(BaseModel):
    id: str
    history_id: str
    verdict: str
    note: str
    verified_saved: bool


class ExportRequest(BaseModel):
    history_id: str = Field(min_length=1, max_length=64)
    format: Literal["csv", "pdf", "html"] = "csv"


class QuotaInfo(BaseModel):
    used_today: int
    cap: int
    remaining: int
    reset_date: str


class MetricsSnapshot(BaseModel):
    questions_total: int
    answers_total: int
    clarifications_total: int
    blocked_total: int
    unanswerable_total: int
    repairs_total: int
    errors_total: int
    cache_hits_total: int
    avg_latency_ms: float
    llm_calls_total: int
    verified_queries_total: int
    wrong_feedback_total: int
    provider_usage: dict[str, int] = Field(default_factory=dict)


class PdfDetectedTableSchema(BaseModel):
    id: str
    table_name: str
    page_number: int
    page_end: int
    merged: bool = False
    first_row_is_header: bool = True
    columns: list[str]
    rows: list[list[str]]
    row_count: int


class PdfPreviewResponse(BaseModel):
    filename: str
    page_count: int
    warning: str
    merge_notes: list[str] = Field(default_factory=list)
    tables: list[PdfDetectedTableSchema]


class PdfConfirmedTable(BaseModel):
    table_name: str = Field(min_length=1, max_length=64)
    include: bool = True
    first_row_is_header: bool = True
    rows: list[list[str]]


class PdfConfirmRequest(BaseModel):
    name: str | None = None
    tables: list[PdfConfirmedTable]
