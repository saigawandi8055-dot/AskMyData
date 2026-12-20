"""Deterministic chart type selector, confidence labels, and result sanity warnings."""

from __future__ import annotations

import re
from typing import Any

from app.models.schemas import ChartConfig, ConfidenceLabel, TableProfile

_DATE_COL_RE = re.compile(r"(date|month|year|day|week|quarter|period|time|created|updated)", re.I)
_TOP_N_RE = re.compile(r"\b(top|bottom|best|worst|highest|lowest)\s+(\d+)\b", re.I)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}(-\d{2})?")


def confidence_to_label(confidence: float | None) -> ConfidenceLabel:
    if confidence is None:
        return "Medium"
    if confidence >= 0.8:
        return "High"
    if confidence >= 0.5:
        return "Medium"
    return "Low"


def _is_numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _column_is_numeric(rows: list[dict[str, Any]], col: str) -> bool:
    vals = [r.get(col) for r in rows if r.get(col) is not None]
    if not vals:
        return False
    return sum(1 for v in vals if _is_numeric(v)) / len(vals) >= 0.8


def _column_is_date_like(rows: list[dict[str, Any]], col: str, known_date_cols: set[str]) -> bool:
    if col.lower() in known_date_cols:
        return True
    vals = [r.get(col) for r in rows if r.get(col) is not None]
    if not vals:
        return False
    str_vals = [str(v) for v in vals[:20]]
    if sum(1 for s in str_vals if _ISO_DATE_RE.match(s)) / len(str_vals) >= 0.8:
        return True
    return bool(_DATE_COL_RE.search(col)) and not _column_is_numeric(rows, col)


def select_chart(
    columns: list[str],
    rows: list[dict[str, Any]],
    question: str = "",
    tables: list[TableProfile] | None = None,
) -> ChartConfig:
    """Deterministically choose bar / line / pie / table without calling an LLM."""
    if not rows or not columns:
        return ChartConfig(type="table", reason="No rows to visualize.")
    if len(rows) == 1 and len(columns) == 1:
        return ChartConfig(type="table", reason="Single scalar metric is clearest as a value/table.")
    if len(columns) < 2:
        return ChartConfig(type="table", reason="Only one column returned.")

    known_date_cols: set[str] = set()
    if tables:
        for t in tables:
            for c in t.columns:
                if c.type == "date":
                    known_date_cols.add(c.name.lower())

    numeric_cols = [c for c in columns if _column_is_numeric(rows, c)]
    non_numeric_cols = [c for c in columns if c not in numeric_cols]

    if not numeric_cols:
        return ChartConfig(type="table", reason="No numeric measure column found to chart.")

    # Choose x axis: prefer date-like column, then first non-numeric column
    date_cols = [c for c in non_numeric_cols if _column_is_date_like(rows, c, known_date_cols)]
    # Exclude pure ID columns as y-axes when other metrics exist
    measure_cols = [c for c in numeric_cols if not c.lower().endswith("_id") and c.lower() != "id"]
    if not measure_cols:
        measure_cols = numeric_cols

    if date_cols and len(rows) >= 2:
        return ChartConfig(
            type="line",
            x_key=date_cols[0],
            y_keys=measure_cols[:3],
            reason=f"Time-series data detected on '{date_cols[0]}'.",
        )

    if not non_numeric_cols:
        return ChartConfig(type="table", reason="All columns are numeric; table view is clearest.")

    x_col = non_numeric_cols[0]
    y_col = measure_cols[0]
    distinct_x = len({str(r.get(x_col)) for r in rows})

    # Pie only for small category counts (2..6) with single non-negative measure and part-of-whole hint
    share_hint = bool(re.search(r"\b(share|percentage|percent|proportion|breakdown|split|distribution|by status)\b", question, re.I))
    all_non_neg = all((r.get(y_col) or 0) >= 0 for r in rows if _is_numeric(r.get(y_col)))
    if len(measure_cols) == 1 and 2 <= distinct_x <= 6 and len(rows) <= 6 and all_non_neg and share_hint:
        return ChartConfig(
            type="pie",
            x_key=x_col,
            y_keys=[y_col],
            reason=f"Small categorical breakdown ({distinct_x} categories).",
        )

    if 1 <= len(rows) <= 40:
        return ChartConfig(
            type="bar",
            x_key=x_col,
            y_keys=measure_cols[:3],
            reason=f"Categorical comparison across '{x_col}'.",
        )

    return ChartConfig(
        type="table",
        reason=f"Too many rows ({len(rows)}) for a readable chart; showing table view.",
    )


def generate_sanity_warnings(
    question: str,
    columns: list[str],
    rows: list[dict[str, Any]],
    truncated: bool = False,
    max_rows: int = 500,
) -> list[str]:
    warnings: list[str] = []
    if not rows:
        warnings.append("The query returned 0 rows. Filters may be too strict or values may differ in casing.")
        return warnings

    match = _TOP_N_RE.search(question)
    if match:
        requested = int(match.group(2))
        if requested > 1 and len(rows) == 1:
            warnings.append(
                f"You asked for {match.group(1)} {requested}, but only 1 row was returned."
            )

    if truncated:
        warnings.append(f"Results were capped at {max_rows} rows for performance.")

    # Check high null ratios in returned cells
    total_cells = len(rows) * len(columns)
    if total_cells > 0:
        null_cells = sum(1 for r in rows for c in columns if r.get(c) is None)
        null_ratio = null_cells / total_cells
        if null_ratio >= 0.3:
            warnings.append(
                f"About {null_ratio * 100:.0f}% of returned values are NULL/empty."
            )
    return warnings
