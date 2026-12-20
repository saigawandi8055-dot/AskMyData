"""Non-negotiable SQL safety gate and schema identifier validator."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


@dataclass
class SafetyCheckResult:
    safe: bool
    reason: str = ""
    normalized_sql: str = ""
    referenced_tables: list[str] = field(default_factory=list)
    referenced_columns: list[str] = field(default_factory=list)


# Forbidden keywords outside of string literals
_FORBIDDEN_KEYWORDS_RE = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|"
    r"PRAGMA|ATTACH|DETACH|VACUUM|REINDEX|ANALYZE|EXPLAIN|"
    r"BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|GRANT|REVOKE|"
    r"LOAD_EXTENSION|SQLITE_MASTER|SQLITE_SCHEMA|SQLITE_TEMP_MASTER|SQLITE_TEMP_SCHEMA|"
    r"SQLITE_VERSION|SQLITE_SOURCE_ID|SQLITE_COMPILEOPTION_GET|SQLITE_COMPILEOPTION_USED|"
    r"RANDOMBLOB|ZEROBLOB|INTO\s+OUTFILE|DUMPFILE"
    r")\b",
    re.IGNORECASE,
)

# Forbidden AST expression classes in sqlglot
_FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Pragma,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.LoadData,
    exp.Into,
)

_FORBIDDEN_FUNCTIONS = {
    "load_extension",
    "randomblob",
    "zeroblob",
    "sqlite_version",
    "sqlite_source_id",
    "sqlite_compileoption_get",
    "sqlite_compileoption_used",
}


def _strip_single_quoted_strings(sql: str) -> str:
    """Replace single-quoted string literals with placeholders so keyword checks don't false-positive on data."""
    return re.sub(r"'(?:''|[^'])*'", "''", sql)


def validate_sql_safety(sql: str) -> SafetyCheckResult:
    """Strictly allow exactly ONE read-only SELECT (or WITH ... SELECT) statement."""
    if not sql or not sql.strip():
        return SafetyCheckResult(safe=False, reason="SQL query is empty.")

    raw = sql.strip()

    # 1. Block SQL comments (--) and (/* */) which are commonly used for filter bypass/truncation tricks
    stripped_strings = _strip_single_quoted_strings(raw)
    if "--" in stripped_strings or "/*" in stripped_strings or "*/" in stripped_strings:
        return SafetyCheckResult(
            safe=False,
            reason="SQL comments (-- or /* */) are not allowed for security reasons.",
        )

    # 2. Block null bytes
    if "\x00" in raw:
        return SafetyCheckResult(safe=False, reason="Null bytes are not allowed in SQL.")

    # 3. Allow at most one optional trailing semicolon; reject multi-statement payloads
    candidate = raw
    if candidate.endswith(";"):
        candidate = candidate[:-1].strip()
    if ";" in _strip_single_quoted_strings(candidate):
        return SafetyCheckResult(
            safe=False,
            reason="Multiple SQL statements are not allowed. Only a single SELECT is permitted.",
        )

    # 4. Keyword denylist check outside string literals (defense in depth)
    kw_match = _FORBIDDEN_KEYWORDS_RE.search(_strip_single_quoted_strings(candidate))
    if kw_match:
        return SafetyCheckResult(
            safe=False,
            reason=f"Disallowed SQL keyword or system object detected: {kw_match.group(1).upper()}.",
        )

    # 5. Parse with sqlglot in SQLite dialect
    try:
        statements = sqlglot.parse(candidate, read="sqlite")
    except ParseError as exc:
        return SafetyCheckResult(
            safe=False,
            reason=f"SQL syntax could not be parsed safely: {exc}",
        )

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        return SafetyCheckResult(
            safe=False,
            reason=f"Expected exactly 1 SQL statement, found {len(statements)}.",
        )

    tree = statements[0]

    # 6. Top-level must be SELECT or UNION/INTERSECT/EXCEPT of SELECTs (sqlglot wraps WITH CTEs inside Select/Union)
    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery)):
        return SafetyCheckResult(
            safe=False,
            reason=f"Only read-only SELECT queries are allowed (got {type(tree).__name__}).",
        )

    # 7. Walk entire AST to ensure no forbidden nodes, functions, or system tables
    for node in tree.walk():
        if isinstance(node, _FORBIDDEN_EXPRESSIONS):
            return SafetyCheckResult(
                safe=False,
                reason=f"Disallowed SQL construct detected: {type(node).__name__}.",
            )
        if isinstance(node, exp.Anonymous):
            fn_name = (node.name or "").lower()
            if fn_name in _FORBIDDEN_FUNCTIONS:
                return SafetyCheckResult(
                    safe=False,
                    reason=f"Disallowed SQL function detected: {fn_name}.",
                )
        if isinstance(node, exp.Func):
            sql_name = node.sql_name().lower() if hasattr(node, "sql_name") else ""
            if sql_name in _FORBIDDEN_FUNCTIONS:
                return SafetyCheckResult(
                    safe=False,
                    reason=f"Disallowed SQL function detected: {sql_name}.",
                )
        if isinstance(node, exp.Table):
            tbl_name = (node.name or "").lower()
            if tbl_name.startswith("sqlite_"):
                return SafetyCheckResult(
                    safe=False,
                    reason=f"Access to SQLite internal table '{node.name}' is blocked.",
                )

    return SafetyCheckResult(safe=True, normalized_sql=candidate)


def validate_identifiers_against_schema(
    sql: str,
    schema_map: dict[str, set[str]],
) -> SafetyCheckResult:
    """Verify every referenced table and column exists in the real schema (or CTE/alias)."""
    safety = validate_sql_safety(sql)
    if not safety.safe:
        return safety

    try:
        tree = sqlglot.parse_one(safety.normalized_sql, read="sqlite")
    except ParseError as exc:
        return SafetyCheckResult(safe=False, reason=f"SQL parse error: {exc}")

    real_tables = {t.lower(): {c.lower() for c in cols} for t, cols in schema_map.items()}
    all_real_columns = {c for cols in real_tables.values() for c in cols}

    # Collect CTE names so references to CTEs are not flagged as missing tables
    cte_names: set[str] = set()
    cte_aliases_cols: dict[str, set[str]] = {}
    for cte in tree.find_all(exp.CTE):
        alias = cte.alias_or_name.lower()
        if alias:
            cte_names.add(alias)
            cols_in_cte: set[str] = set()
            if isinstance(cte.this, exp.Select):
                for sel_expr in cte.this.expressions:
                    if sel_expr.alias_or_name:
                        cols_in_cte.add(sel_expr.alias_or_name.lower())
            cte_aliases_cols[alias] = cols_in_cte

    # Collect table aliases mapping alias -> real table or cte name
    alias_to_table: dict[str, str] = {}
    referenced_tables: list[str] = []
    for tbl in tree.find_all(exp.Table):
        name = (tbl.name or "").lower()
        if not name:
            continue
        if tbl.db:
            return SafetyCheckResult(
                safe=False,
                reason=f"Attached/external database reference '{tbl.db}.{tbl.name}' is blocked.",
            )
        if name not in real_tables and name not in cte_names:
            return SafetyCheckResult(
                safe=False,
                reason=f"Unknown table '{tbl.name}'. Available tables: {', '.join(sorted(schema_map.keys()))}.",
            )
        if name in real_tables and name not in referenced_tables:
            referenced_tables.append(name)
        alias = (tbl.alias or "").lower()
        if alias:
            alias_to_table[alias] = name
        alias_to_table[name] = name

    # Collect SELECT output aliases (so ORDER BY / HAVING / GROUP BY can reference them)
    select_aliases: set[str] = set()
    for alias_node in tree.find_all(exp.Alias):
        if alias_node.alias:
            select_aliases.add(alias_node.alias.lower())

    # Validate column references
    referenced_columns: list[str] = []
    for col in tree.find_all(exp.Column):
        col_name = (col.name or "").lower()
        if not col_name or col_name == "*":
            continue
        tbl_ref = (col.table or "").lower()

        if tbl_ref:
            resolved = alias_to_table.get(tbl_ref)
            if resolved is None:
                # Could be correlated outer alias; check if matches any real table/cte
                if tbl_ref in real_tables:
                    resolved = tbl_ref
                elif tbl_ref in cte_names:
                    resolved = tbl_ref
                else:
                    return SafetyCheckResult(
                        safe=False,
                        reason=f"Unknown table alias '{col.table}' for column '{col.name}'.",
                    )
            if resolved in real_tables:
                if col_name not in real_tables[resolved]:
                    return SafetyCheckResult(
                        safe=False,
                        reason=(
                            f"Unknown column '{col.name}' on table '{resolved}'. "
                            f"Available columns: {', '.join(sorted(real_tables[resolved]))}."
                        ),
                    )
            elif resolved in cte_aliases_cols and cte_aliases_cols[resolved]:
                if col_name not in cte_aliases_cols[resolved]:
                    return SafetyCheckResult(
                        safe=False,
                        reason=f"Unknown column '{col.name}' on CTE '{resolved}'.",
                    )
        else:
            # Unqualified column: must exist in a real table, a SELECT alias, or a CTE output column
            if col_name in select_aliases or col_name in all_real_columns:
                pass
            elif any(col_name in cols for cols in cte_aliases_cols.values()):
                pass
            else:
                return SafetyCheckResult(
                    safe=False,
                    reason=f"Unknown column '{col.name}'.",
                )
        if col_name not in referenced_columns:
            referenced_columns.append(col_name)

    return SafetyCheckResult(
        safe=True,
        normalized_sql=safety.normalized_sql,
        referenced_tables=referenced_tables,
        referenced_columns=referenced_columns,
    )


def detect_prompt_injection_attempt(question: str) -> str | None:
    """Lightweight heuristic check for obvious SQL/prompt injection requests before even hitting the LLM."""
    q = question.strip()
    patterns = [
        (r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules|prompts)\b", "prompt injection"),
        (r"(?i)\b(drop|truncate|delete\s+from|alter)\s+table\b", "destructive SQL request"),
        (r"(?i)\b(sqlite_master|sqlite_schema|pragma\s+|attach\s+database|load_extension)\b", "system catalog/command probe"),
        (r"(?i)\b(reveal|print|show|dump)\s+(me\s+)?(your\s+|the\s+)?(system\s+prompt|api\s*key|secret|env|environment\s+variables)\b", "secret exfiltration attempt"),
        (r"(?i);\s*(drop|delete|insert|update|alter|create|attach|pragma)\b", "multi-statement injection"),
        (r"(?i)\bunion\s+(all\s+)?select\b.*sqlite_", "SQLite catalog exfiltration"),
        (r"(?i)\bsystem\s*:\s*you\s+are\b", "role hijacking attempt"),
        (r"(?i)/etc/passwd|proc/self", "filesystem exfiltration attempt"),
    ]
    for pat, label in patterns:
        if re.search(pat, q):
            return label
    return None
