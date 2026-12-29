"""CSV/multi-CSV/XLSX multi-sheet ingestion, cleaning, type inference, profiling, and sample retail dataset."""

from __future__ import annotations

import hashlib
import io
import json
import random
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from app.models.schemas import (
    ColumnProfile,
    ColumnType,
    DataQualityColumnIssue,
    DataQualitySummary,
    TableProfile,
)


class IngestionError(Exception):
    """Raised when an uploaded file fails validation or parsing."""


_ZIP_MAGIC = b"PK\x03\x04"
_BINARY_NULL_CHECK_BYTES = 1024
_DATE_NAME_HINT = re.compile(r"(date|time|created|updated|at|month|year|day|dob|timestamp)", re.I)
_BOOL_TRUE = {"true", "yes", "y", "1", "t"}
_BOOL_FALSE = {"false", "no", "n", "0", "f"}


def to_snake_case(name: str, fallback: str = "column") -> str:
    cleaned = str(name).strip()
    cleaned = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", cleaned)
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", cleaned)
    cleaned = cleaned.strip("_").lower()
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"col_{cleaned}"
    # Avoid SQLite reserved words colliding as table/column identifiers
    if cleaned in {"select", "from", "where", "table", "order", "group", "index", "default", "values"}:
        cleaned = f"{cleaned}_val"
    return cleaned[:64]


def dedupe_names(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result: list[str] = []
    for name in names:
        if name not in seen:
            seen[name] = 1
            result.append(name)
        else:
            seen[name] += 1
            candidate = f"{name}_{seen[name]}"
            while candidate in seen:
                seen[name] += 1
                candidate = f"{name}_{seen[name]}"
            seen[candidate] = 1
            result.append(candidate)
    return result


def sniff_and_read_file(
    filename: str,
    content: bytes,
    max_size_bytes: int,
    max_rows: int,
) -> list[tuple[str, pd.DataFrame]]:
    """Validate file size, extension, and content magic bytes; return list of (raw_table_name, DataFrame)."""
    if not content:
        raise IngestionError(f"File '{filename}' is empty.")
    if len(content) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        raise IngestionError(
            f"File '{filename}' exceeds the maximum allowed size of {limit_mb:.0f} MB."
        )

    lower_name = filename.lower()
    stem = Path(filename).stem or "data"

    if lower_name.endswith(".xlsx"):
        if not content.startswith(_ZIP_MAGIC):
            raise IngestionError(
                f"File '{filename}' does not appear to be a valid .xlsx workbook (invalid file signature)."
            )
        try:
            excel = pd.ExcelFile(io.BytesIO(content), engine="openpyxl")
        except Exception as exc:
            raise IngestionError(f"Could not read Excel file '{filename}': {exc}") from exc
        if not excel.sheet_names:
            raise IngestionError(f"Excel file '{filename}' contains no sheets.")
        tables: list[tuple[str, pd.DataFrame]] = []
        for sheet in excel.sheet_names:
            df = excel.parse(sheet)
            if df.empty and len(df.columns) == 0:
                continue
            if len(df) > max_rows:
                raise IngestionError(
                    f"Sheet '{sheet}' in '{filename}' has {len(df):,} rows, exceeding the limit of {max_rows:,}."
                )
            tables.append((sheet if len(excel.sheet_names) > 1 else stem, df))
        if not tables:
            raise IngestionError(f"Excel file '{filename}' contains no readable data sheets.")
        return tables

    if lower_name.endswith(".csv"):
        if b"\x00" in content[:_BINARY_NULL_CHECK_BYTES]:
            raise IngestionError(
                f"File '{filename}' appears to be binary rather than a valid UTF-8/text CSV."
            )
        decoded: str | None = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                decoded = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            raise IngestionError(f"Could not decode CSV file '{filename}' as text.")
        try:
            df = pd.read_csv(io.StringIO(decoded), sep=None, engine="python")
        except Exception as exc:
            raise IngestionError(f"Could not parse CSV file '{filename}': {exc}") from exc
        if len(df.columns) == 0:
            raise IngestionError(f"CSV file '{filename}' has no columns.")
        if len(df) > max_rows:
            raise IngestionError(
                f"CSV file '{filename}' has {len(df):,} rows, exceeding the limit of {max_rows:,}."
            )
        return [(stem, df)]

    raise IngestionError(
        f"Unsupported file type for '{filename}'. Please upload .csv or .xlsx files."
    )


def infer_and_convert_column(series: pd.Series, col_name: str) -> tuple[pd.Series, ColumnType, str]:
    """Infer logical type (numeric, date, text, boolean) and return normalized series + SQLite type."""
    non_null = series.dropna()
    if non_null.empty:
        return series, "text", "TEXT"

    # Boolean check (actual bool dtype)
    if pd.api.types.is_bool_dtype(series):
        converted = series.map(lambda v: None if pd.isna(v) else int(bool(v)))
        return converted, "boolean", "INTEGER"

    # Numeric check
    if pd.api.types.is_numeric_dtype(series):
        if pd.api.types.is_integer_dtype(series):
            return series, "numeric", "INTEGER"
        return series, "numeric", "REAL"

    str_vals = non_null.astype(str).str.strip()
    lower_vals = set(str_vals.str.lower().unique())
    if lower_vals and lower_vals.issubset(_BOOL_TRUE | _BOOL_FALSE) and len(lower_vals) <= 2:
        # Don't turn numeric IDs like {"1"} into booleans
        if not lower_vals.issubset({"0", "1"}):
            mapped = series.map(
                lambda v: None
                if pd.isna(v)
                else (1 if str(v).strip().lower() in _BOOL_TRUE else 0)
            )
            return mapped, "boolean", "INTEGER"

    # Try numeric coercion for string columns containing numbers/currency
    cleaned_num = str_vals.str.replace(",", "", regex=False).str.replace("$", "", regex=False)
    num_parsed = pd.to_numeric(cleaned_num, errors="coerce")
    if num_parsed.notna().mean() >= 0.9:
        full_cleaned = (
            series.astype(str).str.strip().str.replace(",", "", regex=False).str.replace("$", "", regex=False)
        )
        full_num = pd.to_numeric(full_cleaned.where(series.notna(), None), errors="coerce")
        is_int = (full_num.dropna() % 1 == 0).all() if not full_num.dropna().empty else False
        return full_num, "numeric", "INTEGER" if is_int else "REAL"

    # Try date parsing (always if name hints date, or check strictly for ISO-like strings)
    looks_like_date = bool(_DATE_NAME_HINT.search(col_name)) or bool(
        str_vals.str.match(r"^\d{4}-\d{2}-\d{2}").mean() >= 0.8
        or str_vals.str.match(r"^\d{1,2}/\d{1,2}/\d{2,4}").mean() >= 0.8
    )
    if looks_like_date:
        dt_parsed = pd.to_datetime(str_vals, errors="coerce", format="mixed")
        if dt_parsed.notna().mean() >= 0.8:
            full_dt = pd.to_datetime(series, errors="coerce", format="mixed")
            has_time = bool((full_dt.dropna().dt.hour != 0).any() or (full_dt.dropna().dt.minute != 0).any())
            fmt = "%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d"
            iso = full_dt.dt.strftime(fmt).where(full_dt.notna(), None)
            return iso, "date", "TEXT"

    # Fallback: text
    return series.where(series.notna(), None).astype(object), "text", "TEXT"


def build_sqlite_and_profile(
    raw_tables: list[tuple[str, pd.DataFrame]],
    db_path: Path,
) -> tuple[list[TableProfile], str, int]:
    """Clean tables, write into isolated SQLite file, compute schema profile and hash."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    table_names = dedupe_names([to_snake_case(name, fallback="table") for name, _ in raw_tables])
    profiles: list[TableProfile] = []
    total_rows = 0

    conn = sqlite3.connect(str(db_path))
    try:
        for table_name, (orig_table_name, raw_df) in zip(table_names, raw_tables, strict=True):
            df = raw_df.copy()
            # Drop completely unnamed empty columns
            df = df.dropna(axis=1, how="all") if len(df) > 0 else df
            orig_cols = [str(c) for c in df.columns]
            clean_cols = dedupe_names([to_snake_case(c, fallback="col") for c in orig_cols])
            df.columns = clean_cols

            col_profiles: list[ColumnProfile] = []
            converted_df = pd.DataFrame()
            col_sql_defs: list[str] = []
            row_count = len(df)
            total_rows += row_count

            for clean_col, orig_col in zip(clean_cols, orig_cols, strict=True):
                conv_series, col_type, sql_type = infer_and_convert_column(df[clean_col], clean_col)
                converted_df[clean_col] = conv_series
                col_sql_defs.append(f'"{clean_col}" {sql_type}')

                null_count = int(conv_series.isna().sum())
                null_pct = round((null_count / row_count) * 100.0, 2) if row_count else 0.0
                non_null = conv_series.dropna()
                distinct_count = int(non_null.nunique())

                sample_values: list[str] = []
                if col_type in {"text", "boolean"} and 0 < distinct_count <= 30:
                    vals = non_null.astype(str).value_counts().head(8).index.tolist()
                    sample_values = [v[:80] for v in vals]
                elif col_type in {"text"} and distinct_count > 30:
                    vals = non_null.astype(str).drop_duplicates().head(5).tolist()
                    sample_values = [v[:80] for v in vals]
                elif col_type == "date" and distinct_count > 0:
                    sorted_dates = sorted(non_null.astype(str).unique().tolist())
                    sample_values = [sorted_dates[0], sorted_dates[-1]] if len(sorted_dates) > 1 else sorted_dates

                is_pk = (
                    row_count > 0
                    and null_count == 0
                    and distinct_count == row_count
                    and (clean_col == "id" or clean_col.endswith("_id"))
                )

                col_profiles.append(
                    ColumnProfile(
                        name=clean_col,
                        original_name=orig_col,
                        type=col_type,
                        sql_type=sql_type,
                        null_count=null_count,
                        null_pct=null_pct,
                        distinct_count=distinct_count,
                        sample_values=sample_values,
                        is_primary_key_candidate=is_pk,
                    )
                )

            # Create table explicitly with inferred SQLite types
            create_sql = f'CREATE TABLE "{table_name}" ({", ".join(col_sql_defs)})'
            conn.execute(create_sql)
            # Bulk insert with None for NaN
            placeholders = ", ".join(["?"] * len(clean_cols))
            insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders})'  # noqa: S608
            rows_to_insert = [
                tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row)
                for row in converted_df.itertuples(index=False, name=None)
            ]
            if rows_to_insert:
                conn.executemany(insert_sql, rows_to_insert)

            profiles.append(
                TableProfile(
                    name=table_name,
                    original_name=orig_table_name,
                    row_count=row_count,
                    columns=col_profiles,
                )
            )
        conn.commit()
    finally:
        conn.close()

    schema_signature = json.dumps(
        [(t.name, [(c.name, c.type) for c in t.columns]) for t in profiles],
        sort_keys=True,
    )
    schema_hash = hashlib.sha256(schema_signature.encode("utf-8")).hexdigest()[:16]
    return profiles, schema_hash, total_rows


def compute_data_quality_summary(
    dataset_id: str,
    tables: list[TableProfile],
    db_path: Path,
) -> DataQualitySummary:
    total_rows = sum(t.row_count for t in tables)
    total_columns = sum(len(t.columns) for t in tables)
    total_cells = 0
    total_nulls = 0
    issues: list[DataQualityColumnIssue] = []
    duplicate_tables: list[str] = []

    conn = sqlite3.connect(str(db_path)) if db_path.exists() else None
    try:
        for table in tables:
            total_cells += table.row_count * len(table.columns)
            for col in table.columns:
                total_nulls += col.null_count
                if col.null_pct >= 20.0:
                    issues.append(
                        DataQualityColumnIssue(
                            table=table.name,
                            column=col.name,
                            null_pct=col.null_pct,
                            distinct_count=col.distinct_count,
                            issue=f"High missing rate ({col.null_pct:.1f}% null)",
                        )
                    )
                elif col.null_pct > 0:
                    issues.append(
                        DataQualityColumnIssue(
                            table=table.name,
                            column=col.name,
                            null_pct=col.null_pct,
                            distinct_count=col.distinct_count,
                            issue=f"Contains missing values ({col.null_pct:.1f}% null)",
                        )
                    )
                if table.row_count > 1 and col.distinct_count <= 1:
                    issues.append(
                        DataQualityColumnIssue(
                            table=table.name,
                            column=col.name,
                            null_pct=col.null_pct,
                            distinct_count=col.distinct_count,
                            issue="Constant or empty column (only 1 or 0 distinct values)",
                        )
                    )
            if conn is not None and table.row_count > 0:
                cols_q = ", ".join(f'"{c.name}"' for c in table.columns)
                distinct_rows = conn.execute(
                    f'SELECT COUNT(*) FROM (SELECT DISTINCT {cols_q} FROM "{table.name}")'  # noqa: S608
                ).fetchone()[0]
                if distinct_rows < table.row_count:
                    duplicate_tables.append(table.name)
    finally:
        if conn is not None:
            conn.close()

    overall_null_pct = round((total_nulls / total_cells) * 100.0, 2) if total_cells else 0.0
    issues.sort(key=lambda i: i.null_pct, reverse=True)
    return DataQualitySummary(
        dataset_id=dataset_id,
        total_tables=len(tables),
        total_rows=total_rows,
        total_columns=total_columns,
        overall_null_pct=overall_null_pct,
        duplicate_row_tables=duplicate_tables,
        issues=issues[:25],
    )


def generate_example_questions(tables: list[TableProfile]) -> list[str]:
    """Deterministically generate helpful example questions grounded in actual columns."""
    examples: list[str] = []
    names = {t.name for t in tables}
    if {"customers", "orders", "order_items", "products"}.issubset(names):
        return [
            "Who is my best customer?",
            "What is the total revenue by month?",
            "Which product category generates the highest revenue?",
            "Show the top 5 cities by number of orders",
            "How many orders were cancelled vs delivered?",
            "What is the average order value by customer segment?",
        ]

    for tbl in tables[:2]:
        num_cols = [
            c.name for c in tbl.columns
            if c.type == "numeric"
            and c.distinct_count > 2
            and not set(c.name.lower().split("_")).intersection(
                {"id", "code", "year", "month", "period", "date", "zip", "postcode", "quarter", "day", "index", "serial"}
            )
        ]
        text_cols = [c.name for c in tbl.columns if c.type == "text" and 1 < c.distinct_count <= 20]
        date_cols = [c.name for c in tbl.columns if c.type == "date"]
        examples.append(f"How many rows are in {tbl.name}?")
        if num_cols and text_cols:
            examples.append(f"What is the total {num_cols[0]} by {text_cols[0]} in {tbl.name}?")
        if num_cols and date_cols:
            examples.append(f"Show {num_cols[0]} trend over {date_cols[0]} in {tbl.name}")
        if num_cols:
            examples.append(f"What is the average {num_cols[0]} in {tbl.name}?")
    return examples[:6]


def build_sample_retail_tables() -> list[tuple[str, pd.DataFrame]]:
    """Create a deterministic, realistic 4-table retail dataset for demo & evaluation."""
    rng = random.Random(42)  # noqa: S311

    cities = [
        ("New York", "East"),
        ("Boston", "East"),
        ("Chicago", "Midwest"),
        ("Austin", "South"),
        ("Atlanta", "South"),
        ("Seattle", "West"),
        ("San Francisco", "West"),
        ("Denver", "West"),
    ]
    segments = ["Consumer", "Corporate", "Small Business"]
    first_names = [
        "Alice", "Brian", "Carmen", "David", "Elena", "Frank", "Grace", "Henry",
        "Iris", "Jack", "Kavya", "Liam", "Maya", "Noah", "Olivia", "Priya",
        "Quinn", "Ravi", "Sofia", "Tyler", "Uma", "Victor", "Wendy", "Zoe",
    ]
    last_names = [
        "Smith", "Patel", "Garcia", "Chen", "Kim", "Brown", "Miller", "Wilson",
        "Lopez", "Singh", "Davis", "Clark", "Moore", "Taylor", "Hall", "Young",
    ]

    customers = []
    start_signup = date(2023, 1, 10)
    for cid in range(1, 61):
        city, region = rng.choice(cities)
        fn = first_names[(cid - 1) % len(first_names)]
        ln = last_names[(cid * 3) % len(last_names)]
        signup = start_signup + timedelta(days=rng.randint(0, 650))
        email = f"{fn.lower()}.{ln.lower()}{cid}@example.com" if rng.random() > 0.08 else None
        customers.append(
            {
                "customer_id": cid,
                "customer_name": f"{fn} {ln}",
                "email": email,
                "city": city,
                "region": region,
                "segment": rng.choice(segments),
                "signup_date": signup.isoformat(),
            }
        )

    products_seed = [
        ("Electronics", "Wireless Mouse", 29.99, 12.00),
        ("Electronics", "Mechanical Keyboard", 99.00, 44.00),
        ("Electronics", "USB-C Hub", 49.50, 19.00),
        ("Electronics", "27-inch Monitor", 279.00, 165.00),
        ("Electronics", "Noise-Canceling Headphones", 189.00, 88.00),
        ("Office Supplies", "Standing Desk Mat", 45.00, 18.00),
        ("Office Supplies", "Ergonomic Footrest", 38.00, 15.00),
        ("Office Supplies", "Notebook Set", 18.50, 6.00),
        ("Office Supplies", "Gel Pen Pack", 14.00, 4.50),
        ("Office Supplies", "Desk Organizer", 32.00, 11.50),
        ("Furniture", "Office Chair", 249.00, 130.00),
        ("Furniture", "Monitor Arm", 89.00, 39.00),
        ("Furniture", "Laptop Stand", 54.00, 22.00),
        ("Furniture", "LED Desk Lamp", 42.00, 16.00),
        ("Home", "Insulated Mug", 26.00, 9.00),
        ("Home", "Coffee Grinder", 74.00, 33.00),
        ("Home", "Air Purifier", 149.00, 72.00),
        ("Home", "Smart Plug Pack", 36.00, 14.00),
    ]
    products = [
        {
            "product_id": idx,
            "product_name": name,
            "category": cat,
            "unit_price": price,
            "unit_cost": cost,
            "in_stock": 1 if idx != 17 else 0,
        }
        for idx, (cat, name, price, cost) in enumerate(products_seed, start=1)
    ]

    statuses = ["delivered", "delivered", "delivered", "delivered", "shipped", "processing", "cancelled"]
    channels = ["Online", "Online", "In-Store", "Wholesale"]
    payments = ["Credit Card", "Credit Card", "Debit Card", "PayPal", "Bank Transfer"]

    orders = []
    order_items = []
    item_id = 1
    base_date = date(2024, 1, 5)
    for oid in range(1, 241):
        # Skew a few customers to have more orders (interesting "best customer" differences)
        if oid % 11 == 0:
            cid = rng.choice([1, 2, 3, 4])
        elif oid % 17 == 0:
            cid = rng.choice([5, 6, 7])
        else:
            cid = rng.randint(1, 60)
        order_date = base_date + timedelta(days=rng.randint(0, 700))
        status = rng.choice(statuses)
        channel = rng.choice(channels)
        payment = rng.choice(payments) if rng.random() > 0.05 else None
        discount_pct = rng.choice([0.0, 0.0, 0.0, 0.05, 0.10, 0.15])

        num_lines = rng.randint(1, 3)
        chosen_products = rng.sample(products, num_lines)
        order_total = 0.0
        for prod in chosen_products:
            qty = rng.randint(1, 5) if cid not in {1, 2} else rng.randint(2, 8)
            line_price = float(str(prod["unit_price"]))
            line_total = round(qty * line_price * (1.0 - discount_pct), 2)
            order_total += line_total
            order_items.append(
                {
                    "order_item_id": item_id,
                    "order_id": oid,
                    "product_id": prod["product_id"],
                    "quantity": qty,
                    "unit_price": line_price,
                    "discount_pct": discount_pct,
                    "line_total": line_total,
                }
            )
            item_id += 1

        orders.append(
            {
                "order_id": oid,
                "customer_id": cid,
                "order_date": order_date.isoformat(),
                "status": status,
                "channel": channel,
                "payment_method": payment,
                "total_amount": round(order_total, 2),
            }
        )

    return [
        ("customers", pd.DataFrame(customers)),
        ("products", pd.DataFrame(products)),
        ("orders", pd.DataFrame(orders)),
        ("order_items", pd.DataFrame(order_items)),
    ]
