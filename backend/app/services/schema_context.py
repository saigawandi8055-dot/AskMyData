"""Compact schema prompt context builder with sample values and join paths."""

from __future__ import annotations

from app.models.schemas import Relationship, TableProfile


def build_schema_context(
    tables: list[TableProfile],
    relationships: list[Relationship] | None = None,
) -> str:
    """Build a compact, grounded representation of tables, columns, sample values, and joins."""
    lines: list[str] = ["SQLite Database Schema:"]
    for tbl in tables:
        lines.append(f"\nTable: {tbl.name} ({tbl.row_count} rows)")
        for col in tbl.columns:
            parts = [f"{col.name} ({col.sql_type}, {col.type})"]
            if col.is_primary_key_candidate:
                parts.append("PK")
            if col.null_pct > 0:
                parts.append(f"{col.null_pct:.1f}% null")
            if col.sample_values:
                if col.type == "date" and len(col.sample_values) == 2:
                    parts.append(f"range: {col.sample_values[0]} to {col.sample_values[1]}")
                else:
                    vals = ", ".join(repr(v) for v in col.sample_values[:8])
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

    return "\n".join(lines)


def build_schema_map(tables: list[TableProfile]) -> dict[str, set[str]]:
    """Return {table_name: {col_name, ...}} for identifier validation."""
    return {tbl.name: {col.name for col in tbl.columns} for tbl in tables}
