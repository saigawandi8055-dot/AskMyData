"""Deterministic template-based SQL answers & rule-based ambiguity detection (works with NO AI)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.schemas import AmbiguityOption, AmbiguousTerm, Relationship, TableProfile


@dataclass
class NoAiPlan:
    sql: str | None
    explanation: str
    assumptions: list[str]
    direct_columns: list[str] | None = None
    direct_rows: list[dict[str, object]] | None = None


def _q(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def _sql_lit(val: str) -> str:
    return "'" + val.replace("'", "''") + "'"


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
    text_lower: str,
    tables: list[TableProfile],
    preferred_table: TableProfile | None = None,
    *,
    numeric_only: bool = False,
    category_only: bool = False,
) -> tuple[TableProfile, str] | None:
    search_order = [preferred_table] + [t for t in tables if t != preferred_table] if preferred_table else tables
    candidates: list[tuple[int, TableProfile, str]] = []
    for tbl in search_order:
        for col in tbl.columns:
            if numeric_only and col.type != "numeric":
                continue
            if category_only and col.type not in ("text", "boolean", "date"):
                continue
            cname = col.name.lower()
            cwords = cname.replace("_", " ")
            if re.search(rf"\b{re.escape(cname)}\b", text_lower):
                candidates.append((len(cname), tbl, col.name))
            elif len(cwords) >= 3 and re.search(rf"\b{re.escape(cwords)}\b", text_lower):
                candidates.append((len(cwords), tbl, col.name))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def detect_rule_based_ambiguity(
    question: str,
    tables: list[TableProfile],
    glossary_entries: list[dict[str, str]],
) -> list[AmbiguousTerm]:
    """Detect known vague business terms (best customer, top product, sales, recently) without AI."""
    ql = question.strip().lower()
    defined = {e["term"].strip().lower() for e in glossary_entries}
    table_names = {t.name.lower() for t in tables}
    terms: list[AmbiguousTerm] = []

    if "best customer" in ql and "best customer" not in defined and "customers" in table_names:
        terms.append(
            AmbiguousTerm(
                term="best customer",
                reason="“Best” can be measured by total spending, number of orders, or most recent order.",
                options=[
                    AmbiguityOption(
                        id="revenue",
                        label="Highest total spend",
                        definition="Customer with the highest SUM(total_amount) across completed orders",
                    ),
                    AmbiguityOption(
                        id="orders",
                        label="Most orders placed",
                        definition="Customer with the highest COUNT(*) of orders",
                    ),
                    AmbiguityOption(
                        id="recent",
                        label="Most recent buyer",
                        definition="Customer with the most recent order_date",
                    ),
                ],
            )
        )

    if "top product" in ql and "top product" not in defined and "products" in table_names:
        terms.append(
            AmbiguousTerm(
                term="top product",
                reason="“Top product” can mean highest revenue, most units sold, or highest unit price.",
                options=[
                    AmbiguityOption(
                        id="revenue",
                        label="Highest revenue",
                        definition="Product with the highest total sales revenue",
                    ),
                    AmbiguityOption(
                        id="units",
                        label="Most units sold",
                        definition="Product with the highest total quantity sold",
                    ),
                    AmbiguityOption(
                        id="price",
                        label="Highest unit price",
                        definition="Product with the highest unit_price",
                    ),
                ],
            )
        )

    if re.search(r"\bsales\b", ql) and "sales" not in defined and "orders" in table_names:
        terms.append(
            AmbiguousTerm(
                term="sales",
                reason="“Sales” can include all orders or only completed (non-cancelled/non-refunded) orders.",
                options=[
                    AmbiguityOption(
                        id="completed",
                        label="Completed orders only",
                        definition="SUM(total_amount) where status = 'completed'",
                    ),
                    AmbiguityOption(
                        id="all_orders",
                        label="All orders",
                        definition="SUM(total_amount) across all order statuses",
                    ),
                ],
            )
        )

    if re.search(r"\brecent(ly)?\b", ql) and "recently" not in defined and "recent" not in defined and "orders" in table_names:
        terms.append(
            AmbiguousTerm(
                term="recently",
                reason="“Recently” depends on the time window you want to look at.",
                options=[
                    AmbiguityOption(
                        id="30d",
                        label="Last 30 days",
                        definition="Orders in the last 30 days relative to the latest order_date",
                    ),
                    AmbiguityOption(
                        id="90d",
                        label="Last 90 days",
                        definition="Orders in the last 90 days relative to the latest order_date",
                    ),
                ],
            )
        )

    return terms


def resolve_rule_based_clarification(
    question: str,
    tables: list[TableProfile],
    glossary_entries: list[dict[str, str]],
) -> NoAiPlan | None:
    """Resolve known clarified terms on the sample retail schema without needing an LLM."""
    ql = question.strip().lower()
    table_names = {t.name.lower() for t in tables}
    gmap = {e["term"].strip().lower(): e["definition"].lower() for e in glossary_entries}

    if "best customer" in ql and "best customer" in gmap and {"customers", "orders"}.issubset(table_names):
        defn = gmap["best customer"]
        if "count" in defn or "most orders" in defn:
            return NoAiPlan(
                sql=(
                    "SELECT c.customer_name, c.city, COUNT(o.order_id) AS order_count "
                    "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                    "GROUP BY c.customer_id, c.customer_name, c.city ORDER BY order_count DESC LIMIT 10"
                ),
                explanation="Top customers ranked by number of orders placed (using your glossary definition).",
                assumptions=["Used your saved 'best customer' definition: most orders placed."],
            )
        if "recent" in defn:
            return NoAiPlan(
                sql=(
                    "SELECT c.customer_name, c.city, MAX(o.order_date) AS latest_order "
                    "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                    "GROUP BY c.customer_id, c.customer_name, c.city ORDER BY latest_order DESC LIMIT 10"
                ),
                explanation="Top customers ranked by most recent order date (using your glossary definition).",
                assumptions=["Used your saved 'best customer' definition: most recent buyer."],
            )
        return NoAiPlan(
            sql=(
                "SELECT c.customer_name, c.city, ROUND(SUM(o.total_amount), 2) AS total_spend "
                "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                "GROUP BY c.customer_id, c.customer_name, c.city ORDER BY total_spend DESC LIMIT 10"
            ),
            explanation="Top customers ranked by highest total spend (using your glossary definition).",
            assumptions=["Used your saved 'best customer' definition: highest total spend."],
        )

    if "top product" in ql and "top product" in gmap and {"products", "order_items"}.issubset(table_names):
        defn = gmap["top product"]
        if "quantity" in defn or "units" in defn:
            return NoAiPlan(
                sql=(
                    "SELECT p.product_name, p.category, SUM(oi.quantity) AS units_sold "
                    "FROM products p JOIN order_items oi ON p.product_id = oi.product_id "
                    "GROUP BY p.product_id, p.product_name, p.category ORDER BY units_sold DESC LIMIT 10"
                ),
                explanation="Top products ranked by total units sold (using your glossary definition).",
                assumptions=["Used your saved 'top product' definition: most units sold."],
            )
        if "unit_price" in defn or "price" in defn:
            return NoAiPlan(
                sql="SELECT product_name, category, unit_price FROM products ORDER BY unit_price DESC LIMIT 10",
                explanation="Top products ranked by unit price (using your glossary definition).",
                assumptions=["Used your saved 'top product' definition: highest unit price."],
            )
        return NoAiPlan(
            sql=(
                "SELECT p.product_name, p.category, ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue "
                "FROM products p JOIN order_items oi ON p.product_id = oi.product_id "
                "GROUP BY p.product_id, p.product_name, p.category ORDER BY revenue DESC LIMIT 10"
            ),
            explanation="Top products ranked by total revenue (using your glossary definition).",
            assumptions=["Used your saved 'top product' definition: highest revenue."],
        )

    if re.search(r"\bsales\b", ql) and "sales" in gmap and "orders" in table_names:
        defn = gmap["sales"]
        if "completed" in defn or "delivered" in defn:
            return NoAiPlan(
                sql="SELECT ROUND(SUM(total_amount), 2) AS total_sales, COUNT(*) AS order_count FROM orders WHERE status = 'delivered'",
                explanation="Total sales across delivered orders (using your glossary definition).",
                assumptions=["Filtered to status = 'delivered' per your saved glossary."],
            )
        return NoAiPlan(
            sql="SELECT ROUND(SUM(total_amount), 2) AS total_sales, COUNT(*) AS order_count FROM orders",
            explanation="Total sales across all orders (using your glossary definition).",
            assumptions=["Included all order statuses per your saved glossary."],
        )

    return None


def plan_no_ai_answer(
    question: str,
    tables: list[TableProfile],
    relationships: list[Relationship] | None = None,
) -> NoAiPlan | None:
    """Match simple analytical questions to safe template SQL or schema metadata.

    Returns None for complex/ambiguous questions that need the LLM or clarification.
    """
    if not tables:
        return None
    ql = question.strip().lower()
    if not ql:
        return None

    # Never intercept known ambiguous terms so clarification runs first
    if any(w in ql for w in ("best ", "worst ", "high value", "vip", "churn", "loyal", "top product", "recently")):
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

    # 4. Null counts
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

    # 7. Simple group-by totals: "total X by Y" / "sum of X by Y"
    grp_m = re.search(r"(?:total|sum(?:\s+of)?)\s+(.+?)\s+by\s+(.+)", ql)
    if grp_m:
        num_match = _match_column(grp_m.group(1), tables, target_tbl, numeric_only=True)
        cat_match = _match_column(grp_m.group(2), tables, num_match[0] if num_match else target_tbl, category_only=True)
        if num_match and cat_match:
            ntbl, ncol = num_match
            ctbl, ccol = cat_match
            alias = f"total_{ncol}"
            if ntbl.name == ctbl.name:
                sql = (
                    f"SELECT {_q(ccol)} AS {_q(ccol)}, ROUND(SUM({_q(ncol)}), 2) AS {_q(alias)} "  # noqa: S608
                    f"FROM {_q(ntbl.name)} GROUP BY {_q(ccol)} ORDER BY {_q(alias)} DESC LIMIT 100"
                )
                return NoAiPlan(
                    sql=sql,
                    explanation=f"Total '{ncol}' grouped by '{ccol}' in '{ntbl.name}'.",
                    assumptions=[f"Summed '{ncol}' per '{ccol}', sorted highest first."],
                )
            if relationships:
                for rel in relationships:
                    if rel.from_table == ntbl.name and rel.to_table == ctbl.name:
                        sql = (
                            f"SELECT b.{_q(ccol)} AS {_q(ccol)}, ROUND(SUM(a.{_q(ncol)}), 2) AS {_q(alias)} "  # noqa: S608
                            f"FROM {_q(ntbl.name)} a JOIN {_q(ctbl.name)} b ON a.{_q(rel.from_column)} = b.{_q(rel.to_column)} "
                            f"GROUP BY b.{_q(ccol)} ORDER BY {_q(alias)} DESC LIMIT 100"
                        )
                        return NoAiPlan(
                            sql=sql,
                            explanation=f"Total '{ntbl.name}.{ncol}' grouped by '{ctbl.name}.{ccol}'.",
                            assumptions=[f"Joined {ntbl.name} and {ctbl.name} on {rel.from_column} = {rel.to_column}."],
                        )
                    if rel.to_table == ntbl.name and rel.from_table == ctbl.name:
                        sql = (
                            f"SELECT b.{_q(ccol)} AS {_q(ccol)}, ROUND(SUM(a.{_q(ncol)}), 2) AS {_q(alias)} "  # noqa: S608
                            f"FROM {_q(ntbl.name)} a JOIN {_q(ctbl.name)} b ON a.{_q(rel.to_column)} = b.{_q(rel.from_column)} "
                            f"GROUP BY b.{_q(ccol)} ORDER BY {_q(alias)} DESC LIMIT 100"
                        )
                        return NoAiPlan(
                            sql=sql,
                            explanation=f"Total '{ntbl.name}.{ncol}' grouped by '{ctbl.name}.{ccol}'.",
                            assumptions=[f"Joined {ntbl.name} and {ctbl.name} on {rel.to_column} = {rel.from_column}."],
                        )

    # 8. Simple filter on an exact value: "where <col> is/= <val>" or "<col> = <val>"
    flt_m = re.search(r"\bwhere\s+([a-z0-9_ ]+?)\s+(?:is|=|equals)\s+['\"]?([a-z0-9_ .-]+)['\"]?", ql)
    if flt_m:
        col_match = _match_column(flt_m.group(1), tables, target_tbl)
        val = flt_m.group(2).strip().rstrip("?.")
        if col_match and val:
            tbl, col = col_match
            sql = (
                f"SELECT * FROM {_q(tbl.name)} "  # noqa: S608
                f"WHERE LOWER(CAST({_q(col)} AS TEXT)) = LOWER({_sql_lit(val)}) LIMIT 100"
            )
            return NoAiPlan(
                sql=sql,
                explanation=f"Rows in '{tbl.name}' where '{col}' matches '{val}'.",
                assumptions=[f"Case-insensitive exact match on '{tbl.name}.{col}', capped at 100 rows."],
            )

    # 9. Min / Max / Sum / Average of a numeric column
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
