"""Deterministic template-based SQL answers that work with NO AI call and NO API key."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.schemas import TableProfile


@dataclass
class NoAiPlan:
    sql: str | None
    explanation: str
    assumptions: list[str]
    direct_columns: list[str] | None = None
    direct_rows: list[dict[str, object]] | None = None


def _match_table(question_lower: str, tables: list[TableProfile]) -> TableProfile:
    for tbl in tables:
        tname = tbl.name.lower()
        twords = tname.replace("_", " ")
        if re.search(rf"\b{re.escape(tname)}\b", question_lower) or re.search(
            rf"\b{re.escape(twords)}\b", question_lower
        ):
            return tbl
    return tables[0]


def _match_column(
    question_lower: str,
    tables: list[TableProfile],
    preferred_table: TableProfile | None = None,
    *,
    numeric_only: bool = False,
) -> tuple[TableProfile, str] | None:
    search_order = [preferred_table] + [t for t in tables if t != preferred_table] if preferred_table else tables
    candidates: list[tuple[int, TableProfile, str]] = []
    for tbl in search_order:
        for col in tbl.columns:
            if numeric_only and col.type != "numeric":
                continue
            cname = col.name.lower()
            cwords = cname.replace("_", " ")
            if re.search(rf"\b{re.escape(cname)}\b", question_lower):
                candidates.append((len(cname), tbl, col.name))
            elif len(cwords) >= 3 and re.search(rf"\b{re.escape(cwords)}\b", question_lower):
                candidates.append((len(cwords), tbl, col.name))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def _q(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def plan_no_ai_answer(question: str, tables: list[TableProfile]) -> NoAiPlan | None:
    """Match simple analytical questions to safe template SQL or schema metadata.

    Returns None for complex/ambiguous questions that need the LLM.
    """
    if not tables:
        return None
    ql = question.strip().lower()
    if not ql:
        return None

    # Avoid intercepting ambiguous business questions (e.g. "best customer", "top customer by spend")
    if any(w in ql for w in ("best ", "worst ", "high value", "vip", "churn", "active ", "loyal", "compare", "trend", "month", "year", "week", "quarter", "by ", "per ", "join", "group")):
        # Allow explicit "group" / "by" only for simple "top N" or "distinct" patterns
        if not re.search(r"\b(distinct|unique|null|missing)\b", ql):
            return None

    target_tbl = _match_table(ql, tables)

    # 1. Column count
    if re.search(r"\b(how many|number of|count of)\s+columns?\b|\bcolumn\s+count\b", ql):
        count = len(target_tbl.columns)
        return NoAiPlan(
            sql=None,
            explanation=f"Table '{target_tbl.name}' has {count} column{'s' if count != 1 else ''}.",
            assumptions=["Answered directly from the detected schema."],
            direct_columns=["table_name", "column_count"],
            direct_rows=[{"table_name": target_tbl.name, "column_count": count}],
        )

    # 2. Column names and types
    if re.search(r"\b(what|list|show)\s+(are\s+)?(the\s+)?columns?\b|\bcolumn\s+names?\b|\bcolumn\s+types?\b", ql):
        rows = [
            {
                "table": t.name,
                "column": c.name,
                "type": c.type,
                "sql_type": c.sql_type,
                "null_count": c.null_count,
                "distinct_count": c.distinct_count,
            }
            for t in (tables if len(tables) > 1 and target_tbl.name.lower() not in ql else [target_tbl])
            for c in t.columns
        ]
        return NoAiPlan(
            sql=None,
            explanation=f"Here are the {len(rows)} column{'s' if len(rows) != 1 else ''} and detected types.",
            assumptions=["Answered directly from the detected schema."],
            direct_columns=["table", "column", "type", "sql_type", "null_count", "distinct_count"],
            direct_rows=rows,
        )

    # 3. Row count
    if re.search(r"\b(how many|number of|count of|total)\s+(rows?|records?|entries?)\b|\brow\s+count\b", ql):
        sql = f"SELECT COUNT(*) AS row_count FROM {_q(target_tbl.name)}"  # noqa: S608
        return NoAiPlan(
            sql=sql,
            explanation=f"Total number of rows in table '{target_tbl.name}'.",
            assumptions=[f"Counted all rows in '{target_tbl.name}'."],
        )

    # 4. Null counts (whole table or specific column)
    if re.search(r"\b(nulls?|missing|empty)\s*(counts?|values?)?\b", ql):
        col_match = _match_column(ql, tables, target_tbl)
        if col_match:
            tbl, col = col_match
            sql = (
                f"SELECT COUNT(*) AS null_count FROM {_q(tbl.name)} "  # noqa: S608
                f"WHERE {_q(col)} IS NULL OR TRIM(CAST({_q(col)} AS TEXT)) = ''"
            )
            return NoAiPlan(
                sql=sql,
                explanation=f"Count of null or blank values in '{tbl.name}.{col}'.",
                assumptions=["Treats NULL and empty strings as missing."],
            )
        rows = [
            {"table": target_tbl.name, "column": c.name, "null_count": c.null_count, "null_pct": c.null_pct}
            for c in target_tbl.columns
        ]
        return NoAiPlan(
            sql=None,
            explanation=f"Null counts for every column in '{target_tbl.name}'.",
            assumptions=["Answered directly from the schema profile."],
            direct_columns=["table", "column", "null_count", "null_pct"],
            direct_rows=rows,
        )

    # 5. Distinct values of a column
    if re.search(r"\b(distinct|unique)\s+(values?|items?|entries?)?\b", ql):
        col_match = _match_column(ql, tables, target_tbl)
        if col_match:
            tbl, col = col_match
            sql = (
                f"SELECT DISTINCT {_q(col)} AS {_q(col)} FROM {_q(tbl.name)} "  # noqa: S608
                f"WHERE {_q(col)} IS NOT NULL ORDER BY {_q(col)} LIMIT 100"
            )
            return NoAiPlan(
                sql=sql,
                explanation=f"Distinct non-null values in '{tbl.name}.{col}' (up to 100).",
                assumptions=["Excludes NULL values; capped at 100 distinct values."],
            )

    # 6. Top N values of a column
    top_m = re.search(r"\btop\s+(\d{1,3})\s+(?:most\s+common\s+|frequent\s+|values?\s+(?:of|in|for)\s+)?(.+)", ql)
    if top_m:
        n = max(1, min(50, int(top_m.group(1))))
        col_match = _match_column(top_m.group(2), tables, target_tbl)
        if col_match:
            tbl, col = col_match
            sql = (
                f"SELECT {_q(col)} AS {_q(col)}, COUNT(*) AS value_count "  # noqa: S608
                f"FROM {_q(tbl.name)} WHERE {_q(col)} IS NOT NULL "
                f"GROUP BY {_q(col)} ORDER BY value_count DESC LIMIT {n}"
            )
            return NoAiPlan(
                sql=sql,
                explanation=f"Top {n} most frequent values in '{tbl.name}.{col}'.",
                assumptions=["Ranked by row count, excluding NULL values."],
            )

    # 7. Min / Max / Sum / Average of a numeric column
    agg_patterns = [
        (r"\b(average|avg|mean)\b", "AVG", "Average"),
        (r"\b(sum|total)\b", "SUM", "Sum"),
        (r"\b(minimum|min|lowest|smallest)\b", "MIN", "Minimum"),
        (r"\b(maximum|max|highest|largest)\b", "MAX", "Maximum"),
    ]
    for pat, func, label in agg_patterns:
        if re.search(pat, ql):
            col_match = _match_column(ql, tables, target_tbl, numeric_only=True)
            if col_match:
                tbl, col = col_match
                alias = f"{func.lower()}_{col}"
                sql = f"SELECT ROUND({func}({_q(col)}), 2) AS {_q(alias)} FROM {_q(tbl.name)}"  # noqa: S608
                return NoAiPlan(
                    sql=sql,
                    explanation=f"{label} of '{tbl.name}.{col}'.",
                    assumptions=[f"Computed {func} across all non-null rows in '{tbl.name}'."],
                )

    return None
