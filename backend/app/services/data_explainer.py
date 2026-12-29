"""Post-execution, strictly row-grounded Data Assistant explanation synthesizer."""

from __future__ import annotations

import re
from typing import Any, TypeGuard

from app.models.schemas import TableProfile

_CONCISE_RE = re.compile(
    r"\b("
    r"one\s+word|one\s+line|single\s+line|just\s+the\s+number|only\s+the\s+number|"
    r"just\s+give\s+(?:me\s+)?the\s+number|number\s+only|short\s+answer(?:\s+only)?|"
    r"briefly|in\s+one\s+sentence|tl;?dr"
    r")\b",
    re.IGNORECASE,
)


def is_concise_request(question: str) -> bool:
    """Detect explicit user requests for a terse/one-line Data Assistant answer."""
    return bool(_CONCISE_RE.search(question or ""))


def _humanize(col: str) -> str:
    return col.replace("_", " ").strip().title()


def _is_number(val: Any) -> TypeGuard[int | float]:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _fmt_num(val: float | int) -> str:
    if isinstance(val, int) or (isinstance(val, float) and val.is_integer()):
        return f"{int(val):,}"
    return f"{val:,.2f}"


def _extract_mermaid_block(text: str) -> tuple[str, str]:
    """Split an optional ```mermaid ... ``` block out of text so it isn't duplicated."""
    m = re.search(r"```mermaid\s*\n([\s\S]*?)```", text, re.IGNORECASE)
    if not m:
        return text.strip(), ""
    block = f"```mermaid\n{m.group(1).strip()}\n```"
    cleaned = (text[: m.start()] + text[m.end() :]).strip()
    return cleaned, block


def _build_sql_logic_mermaid(
    sql: str,
    applied_glossary: list[dict[str, str]],
    columns: list[str],
) -> str:
    """Build a compact, valid Mermaid flowchart only when query has joins, grouping, or filtering."""
    upper = sql.upper()
    has_join = " JOIN " in upper
    has_where = " WHERE " in upper
    has_group = " GROUP BY " in upper
    if not (has_join or has_group or (has_where and len(columns) > 0)):
        return ""

    tables = re.findall(r'(?:FROM|JOIN)\s+"?([a-zA-Z_][a-zA-Z0-9_]*)"?', sql, re.IGNORECASE)
    unique_tables: list[str] = []
    for t in tables:
        if t not in unique_tables:
            unique_tables.append(t)
    src_label = " + ".join(unique_tables[:3]) if unique_tables else "Dataset"

    nodes: list[str] = [f'    A["Source: {src_label}"]']
    prev = "A"
    if has_join and len(unique_tables) >= 2:
        nodes.append('    B["Join matching keys"]')
        nodes.append(f"    {prev} --> B")
        prev = "B"
    if has_where or applied_glossary:
        rule_txt = (
            f"Apply filter & glossary ({applied_glossary[0]['term']})"
            if applied_glossary
            else "Apply WHERE filters"
        )
        nodes.append(f'    C["{rule_txt}"]')
        nodes.append(f"    {prev} --> C")
        prev = "C"
    if has_group:
        nodes.append('    D["Group & aggregate rows"]')
        nodes.append(f"    {prev} --> D")
        prev = "D"
    out_cols = ", ".join(_humanize(c) for c in columns[:3]) or "Result rows"
    nodes.append(f'    E["Output: {out_cols}"]')
    nodes.append(f"    {prev} --> E")
    return "```mermaid\nflowchart LR\n" + "\n".join(nodes) + "\n```"


def _suggest_followups(
    question: str,
    columns: list[str],
    tables: list[TableProfile],
) -> list[str]:
    """Generate 1-2 schema-grounded follow-up questions using real columns."""
    q_low = question.lower()
    col_set = {c.lower() for c in columns}
    suggestions: list[str] = []

    for tbl in tables:
        cat_cols = [c.name for c in tbl.columns if c.type == "text" and c.name.lower() not in col_set and not c.is_primary_key_candidate]
        date_cols = [c.name for c in tbl.columns if c.type == "date" and c.name.lower() not in col_set]
        num_cols = [c.name for c in tbl.columns if c.type == "numeric" and not c.is_primary_key_candidate]
        if cat_cols and num_cols and len(suggestions) < 2 and "by " + cat_cols[0].lower() not in q_low:
            suggestions.append(f"Break down {_humanize(num_cols[0]).lower()} by `{cat_cols[0]}` in `{tbl.name}`.")
        if date_cols and len(suggestions) < 2 and "trend" not in q_low and "month" not in q_low:
            suggestions.append(f"Show the trend over `{date_cols[0]}` in `{tbl.name}`.")
        if len(suggestions) >= 2:
            break

    if not suggestions and tables:
        suggestions.append(f"Show the top 10 rows or breakdown for `{tables[0].name}`.")
    return suggestions[:2]


def build_data_explanation(
    *,
    question: str,
    columns: list[str],
    rows: list[dict[str, Any]],
    sql: str | None,
    base_explanation: str,
    assumptions: list[str],
    applied_glossary: list[dict[str, str]],
    tables: list[TableProfile],
    truncated: bool = False,
    answered_without_ai: bool = False,
) -> str:
    """Build either a crisp 1-line answer (if requested) or a structured, row-grounded Markdown briefing."""
    clean_base, llm_mermaid = _extract_mermaid_block(base_explanation or "")

    # 1. Concise override
    if is_concise_request(question):
        if not rows:
            return "No matching rows were found for that filter."
        if len(rows) == 1 and len(columns) == 1:
            col = columns[0]
            val = rows[0].get(col)
            fmt = _fmt_num(val) if _is_number(val) else str(val if val is not None else "—")
            return f"**{_humanize(col)}:** {fmt}"
        if len(rows) == 1:
            pairs = []
            for c in columns[:3]:
                cell_val = rows[0].get(c)
                cell_str = _fmt_num(cell_val) if _is_number(cell_val) else str(cell_val)
                pairs.append(f"**{_humanize(c)}:** {cell_str}")
            return " · ".join(pairs)
        first_col = columns[0]
        num_cols = [c for c in columns if _is_number(rows[0].get(c))]
        if num_cols:
            m = num_cols[0]
            first_metric = rows[0].get(m)
            metric_str = _fmt_num(first_metric) if _is_number(first_metric) else str(first_metric)
            return (
                f"**First returned {_humanize(first_col)}:** {rows[0].get(first_col)} "
                f"({_humanize(m)}: {metric_str}); {len(rows):,} returned rows."
            )
        return f"Returned **{len(rows):,} rows** (top result: {rows[0].get(first_col)})."

    # 2. Default: Structured, thorough, strictly row-grounded explanation
    sections: list[str] = []

    # --- Direct Answer ---
    if not rows:
        direct = (
            "### Direct Answer\n"
            "No matching records were returned from the dataset for this query. "
            "Check whether the filter values or date range exist in your tables."
        )
        sections.append(direct)
    elif len(rows) == 1 and len(columns) <= 2:
        parts = []
        for col in columns:
            val = rows[0].get(col)
            fmt = _fmt_num(val) if _is_number(val) else str(val if val is not None else "—")
            parts.append(f"**{_humanize(col)}** is **{fmt}**")
        headline = " and ".join(parts) + "."
        if clean_base and clean_base.lower() not in headline.lower():
            headline += f" {clean_base}"
        sections.append(f"### Direct Answer\n{headline}")
    else:
        label_col = columns[0] if columns else ""
        num_cols = [c for c in columns if any(_is_number(r.get(c)) for r in rows)]
        if num_cols and label_col and label_col not in num_cols:
            metric = num_cols[0]
            valid_rows = [r for r in rows if _is_number(r.get(metric))]
            lowest = bool(re.search(r"\b(bottom|lowest|least|smallest|minimum|worst)\b", question, re.IGNORECASE))
            extremum = min if lowest else max
            top_row = extremum(valid_rows, key=lambda r: float(r[metric]))
            top_lbl = top_row.get(label_col)
            top_val = top_row.get(metric)
            top_val_str = _fmt_num(top_val) if _is_number(top_val) else str(top_val)
            descriptor = "lowest" if lowest else "highest"
            direct_line = (
                f"**{top_lbl}** has the {descriptor} {_humanize(metric).lower()} at **{top_val_str}** "
                f"among the {len(rows):,} returned rows."
            )
        else:
            direct_line = f"Returned **{len(rows):,} row{'s' if len(rows) == 1 else ''}** across **{len(columns)} column{'s' if len(columns) == 1 else ''}**."
            if clean_base:
                direct_line = f"{clean_base} ({direct_line})"
        sections.append(f"### Direct Answer\n{direct_line}")

    # --- Key Insights & Breakdown ---
    insights: list[str] = []
    if len(rows) >= 2 and columns:
        label_col = columns[0]
        num_cols = [c for c in columns if c != label_col and all(r.get(c) is None or _is_number(r.get(c)) for r in rows)]
        if not num_cols:
            num_cols = [c for c in columns if all(r.get(c) is None or _is_number(r.get(c)) for r in rows)]

        for m in num_cols[:2]:
            vals = [float(val) for r in rows for val in [r.get(m)] if _is_number(val)]
            if not vals:
                continue
            total_val = sum(vals)
            avg_val = total_val / len(vals)
            max_idx = max(range(len(rows)), key=lambda i: float(rows[i][m]) if _is_number(rows[i].get(m)) else float("-inf"))
            min_idx = min(range(len(rows)), key=lambda i: float(rows[i][m]) if _is_number(rows[i].get(m)) else float("inf"))
            max_lbl = rows[max_idx].get(label_col, f"Row {max_idx + 1}")
            min_lbl = rows[min_idx].get(label_col, f"Row {min_idx + 1}")
            max_v = float(rows[max_idx][m])
            min_v = float(rows[min_idx][m])

            if total_val > 0 and all(v >= 0 for v in vals) and not re.search(r"avg|average|rate|ratio|percent|pct|median|price", m, re.IGNORECASE):
                share = (max_v / total_val) * 100.0
                insights.append(
                    f"- **Top {_humanize(m)}:** **{max_lbl}** at **{_fmt_num(max_v)}** "
                    f"({share:.1f}% of the sum of returned values, {_fmt_num(total_val)})."
                )
            else:
                insights.append(
                    f"- **Highest {_humanize(m)}:** **{max_lbl}** at **{_fmt_num(max_v)}**."
                )

            if max_idx != min_idx:
                gap = max_v - min_v
                insights.append(
                    f"- **Lowest returned value:** **{min_lbl}** at **{_fmt_num(min_v)}** "
                    f"(a spread of **{_fmt_num(gap)}**; returned average is **{_fmt_num(avg_val)}**)."
                )

            # Time-series trend check if first column looks chronological (YYYY-MM or YYYY-MM-DD)
            first_lbl = str(rows[0].get(label_col) or "")
            last_lbl = str(rows[-1].get(label_col) or "")
            if (
                re.match(r"^\d{4}-\d{2}", first_lbl)
                and re.match(r"^\d{4}-\d{2}", last_lbl)
                and first_lbl < last_lbl
                and all(str(rows[i].get(label_col) or "") <= str(rows[i + 1].get(label_col) or "") for i in range(len(rows) - 1))
                and _is_number(rows[0].get(m))
                and _is_number(rows[-1].get(m))
                and float(rows[0][m]) != 0
            ):
                start_v = float(rows[0][m])
                end_v = float(rows[-1][m])
                pct_chg = ((end_v - start_v) / abs(start_v)) * 100.0
                direction = "up" if pct_chg >= 0 else "down"
                insights.append(
                    f"- **Period trend ({first_lbl} to {last_lbl}):** {_humanize(m)} moved {direction} "
                    f"**{abs(pct_chg):.1f}%** (from {_fmt_num(start_v)} to {_fmt_num(end_v)})."
                )

    if truncated:
        insights.append("- *Note:* Output rows were capped at the query limit, so totals reflect the returned rows.")

    if insights:
        sections.append("### Key Insights & Breakdown\n" + "\n".join(insights))

    # --- Plain-English Business Meaning & Follow-ups ---
    followups = _suggest_followups(question, columns, tables)
    meaning_lines: list[str] = []
    if clean_base and len(rows) > 1:
        meaning_lines.append(clean_base)
    if followups:
        meaning_lines.append("**Suggested next questions:**")
        meaning_lines.extend(f"- {q}" for q in followups)
    if meaning_lines:
        sections.append("### Business Meaning & Next Steps\n" + "\n".join(meaning_lines))

    # --- How It Was Computed ---
    how_lines: list[str] = []
    if answered_without_ai:
        how_lines.append("- **Execution mode:** Fast deterministic template query (no AI call used).")
    if applied_glossary:
        g_txt = "; ".join(f"`{g['term']}` = {g['definition']}" for g in applied_glossary)
        how_lines.append(f"- **Applied glossary rules:** {g_txt}")
    if assumptions:
        how_lines.append(f"- **Assumptions:** {'; '.join(assumptions)}")
    if not how_lines and clean_base:
        how_lines.append(f"- {clean_base}")

    diagram = llm_mermaid or (_build_sql_logic_mermaid(sql, applied_glossary, columns) if sql else "")
    if how_lines or diagram:
        how_body = "\n".join(how_lines)
        if diagram:
            how_body = f"{how_body}\n\n{diagram}".strip()
        sections.append(f"### How It Was Computed\n{how_body}")

    return "\n\n".join(sections)
