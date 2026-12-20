"""Auto-detect likely primary/foreign key relationships across multiple tables."""

from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

from app.models.schemas import Relationship, TableProfile


def detect_relationships(tables: list[TableProfile], db_path: Path) -> list[Relationship]:
    """Detect FK -> PK relationships using column naming conventions + distinct value overlap."""
    if len(tables) < 2 or not db_path.exists():
        return []

    relationships: list[Relationship] = []
    seen_pairs: set[tuple[str, str, str, str]] = set()

    # Collect PK candidates per table
    pk_candidates: dict[str, list[str]] = {}
    for table in tables:
        pks: list[str] = []
        singular = table.name[:-1] if table.name.endswith("s") else table.name
        for col in table.columns:
            if col.is_primary_key_candidate or (
                col.null_count == 0
                and col.distinct_count == table.row_count
                and table.row_count > 0
                and (col.name == "id" or col.name == f"{singular}_id")
            ):
                pks.append(col.name)
        pk_candidates[table.name] = pks

    conn = sqlite3.connect(str(db_path))
    try:
        # Cache distinct non-null values for candidate columns (capped to keep fast)
        value_cache: dict[tuple[str, str], set[str]] = {}

        def get_vals(tname: str, cname: str) -> set[str]:
            key = (tname, cname)
            if key not in value_cache:
                rows = conn.execute(
                    f'SELECT DISTINCT CAST("{cname}" AS TEXT) FROM "{tname}" WHERE "{cname}" IS NOT NULL LIMIT 5000'  # noqa: S608
                ).fetchall()
                value_cache[key] = {r[0] for r in rows if r[0] is not None}
            return value_cache[key]

        for src_table in tables:
            for src_col in src_table.columns:
                col_lower = src_col.name.lower()
                if src_col.type not in {"numeric", "text"}:
                    continue
                if not (col_lower.endswith("_id") or col_lower.endswith("id")):
                    continue

                for tgt_table in tables:
                    if tgt_table.name == src_table.name:
                        continue
                    tgt_singular = tgt_table.name[:-1] if tgt_table.name.endswith("s") else tgt_table.name
                    for tgt_col_name in pk_candidates.get(tgt_table.name, []):
                        pair = (src_table.name, src_col.name, tgt_table.name, tgt_col_name)
                        if pair in seen_pairs:
                            continue

                        name_match = False
                        if col_lower == tgt_col_name.lower() and col_lower != "id":
                            name_match = True
                        elif col_lower == f"{tgt_singular}_id" and tgt_col_name.lower() in {"id", f"{tgt_singular}_id"}:
                            name_match = True
                        elif col_lower == f"{tgt_table.name}_id":
                            name_match = True

                        if not name_match:
                            continue

                        src_vals = get_vals(src_table.name, src_col.name)
                        tgt_vals = get_vals(tgt_table.name, tgt_col_name)
                        if not src_vals or not tgt_vals:
                            continue
                        overlap = len(src_vals & tgt_vals) / len(src_vals)
                        if overlap < 0.5:
                            continue

                        seen_pairs.add(pair)
                        confidence = round(min(0.99, 0.5 + 0.49 * overlap), 2)
                        relationships.append(
                            Relationship(
                                id=f"rel_{uuid.uuid4().hex[:8]}",
                                from_table=src_table.name,
                                from_column=src_col.name,
                                to_table=tgt_table.name,
                                to_column=tgt_col_name,
                                confidence=confidence,
                                overlap_ratio=round(overlap, 3),
                                confirmed=overlap >= 0.9,
                                source="auto",
                            )
                        )
    finally:
        conn.close()

    relationships.sort(key=lambda r: r.confidence, reverse=True)
    return relationships
