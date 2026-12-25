"""Compact schema prompt context builder with sample values, stats, join paths, and size cap."""

from __future__ import annotations

from app.models.schemas import Relationship, TableProfile


def build_schema_context(
    tables: list[TableProfile],
    relationships: list[Relationship] | None = None,
    max_chars: int = 12_000,
) -> str:
    """Build a compact, grounded representation of tables, columns, sample values, and joins.

    Never sends raw rows. Enforces a hard character cap to keep token usage low.
    """
    lines: list[str] = ["SQLite Database Schema:"]
    for tbl in tables:
        lines.append(f"\nTable: {tbl.name} ({tbl.row_count} rows)")
        for col in tbl.columns:
            parts = [f"{col.name} ({col.sql_type}, {col.type})"]
            if col.is_primary_key_candidate:
                parts.append("PK")
            parts.append(f"{col.distinct_count} distinct")
            if col.null_pct > 0:
                parts.append(f"{col.null_pct:.1f}% null")
            if col.sample_values:
                if col.type == "date" and len(col.sample_values) == 2:
                    parts.append(f"range: {col.sample_values[0]} to {col.sample_values[1]}")
                else:
                    vals = ", ".join(repr(v) for v in col.sample_values[:5])
                    parts.append(f"samples: [{vals}]")
            lines.append("  - " + " | ".join(parts))

    if relationships:
        lines.append("\n<JOIN_PATHS>")
        for rel in relationships:
            status = "confirmed" if rel.confirmed else f"auto ({rel.confidence:.0%})"
            lines.append(
                f"  - {rel.from_table}.{rel.from_column} = {rel.to_table}.{rel.to_column} [{status}]"
            )
        lines.append("</JOIN_PATHS>")

    text = "\n".join(lines)
    if max_chars > 0 and len(text) > max_chars:
        text = text[: max_chars - 30] + "\n... (schema truncated for size)"
    return text


def build_schema_map(tables: list[TableProfile]) -> dict[str, set[str]]:
    """Return {table_name: {col_name, ...}} for identifier validation."""
    return {tbl.name: {col.name for col in tbl.columns} for tbl in tables}
