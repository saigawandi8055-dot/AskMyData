"""Pre-computed, verified demo answers for the built-in sample dataset ONLY when DEMO_MODE=true."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DemoAnswerSpec:
    sql: str
    explanation: str
    assumptions: list[str]


_SAMPLE_DEMO_QUERIES: list[tuple[tuple[str, ...], DemoAnswerSpec]] = [
    (
        ("monthly revenue", "revenue trend", "sales trend", "revenue by month"),
        DemoAnswerSpec(
            sql=(
                "SELECT strftime('%Y-%m', order_date) AS month, ROUND(SUM(total_amount), 2) AS revenue, "
                "COUNT(*) AS orders FROM orders WHERE status = 'delivered' GROUP BY month ORDER BY month"
            ),
            explanation="Monthly revenue and delivered order volume for the sample retail store.",
            assumptions=["Filtered to delivered orders; grouped by calendar month."],
        ),
    ),
    (
        ("top 5 products", "top products", "best selling products"),
        DemoAnswerSpec(
            sql=(
                "SELECT p.product_name, p.category, SUM(oi.quantity) AS units_sold, "
                "ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue "
                "FROM products p JOIN order_items oi ON p.product_id = oi.product_id "
                "GROUP BY p.product_id, p.product_name, p.category ORDER BY revenue DESC LIMIT 5"
            ),
            explanation="Top 5 products in the sample store ranked by total revenue.",
            assumptions=["Calculated revenue as quantity * unit_price across order items."],
        ),
    ),
    (
        ("order status", "status breakdown", "orders by status"),
        DemoAnswerSpec(
            sql="SELECT status, COUNT(*) AS order_count, ROUND(SUM(total_amount), 2) AS total_amount FROM orders GROUP BY status ORDER BY order_count DESC",
            explanation="Breakdown of orders and total amount by order status.",
            assumptions=["Included all rows in the orders table."],
        ),
    ),
]


def match_demo_answer(question: str, is_sample: bool, demo_mode: bool) -> DemoAnswerSpec | None:
    """Return a pre-verified demo query ONLY when DEMO_MODE=true and dataset is the built-in sample."""
    if not demo_mode or not is_sample:
        return None
    ql = question.strip().lower()
    for triggers, spec in _SAMPLE_DEMO_QUERIES:
        if any(t in ql for t in triggers):
            return spec
    return None
