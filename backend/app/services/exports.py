"""Exports: CSV download, one-page HTML report, and genuine one-page PDF report via ReportLab."""

from __future__ import annotations

import csv
import html
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def export_csv(columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({c: "" if row.get(c) is None else row.get(c) for c in columns})
    return buf.getvalue().encode("utf-8-sig")


def _build_svg_bar_chart(
    columns: list[str],
    rows: list[dict[str, Any]],
    chart: dict[str, Any] | None,
) -> str:
    if not chart or chart.get("type") not in {"bar", "line", "pie"}:
        return ""
    x_key = chart.get("x_key")
    y_keys = chart.get("y_keys") or []
    if not x_key or not y_keys or x_key not in columns:
        return ""
    y_key = y_keys[0]
    subset = rows[:12]
    vals = [float(r.get(y_key) or 0) for r in subset if isinstance(r.get(y_key), (int, float))]
    if not vals:
        return ""
    max_val = max(vals) or 1.0
    bar_w = max(20, int(460 / max(1, len(subset))) - 8)
    bars = []
    for i, r in enumerate(subset):
        val = float(r.get(y_key) or 0) if isinstance(r.get(y_key), (int, float)) else 0.0
        h = max(2, int((max(val, 0) / max_val) * 110))
        x = 40 + i * (bar_w + 8)
        y = 130 - h
        lbl = html.escape(str(r.get(x_key, ""))[:10])
        bars.append(
            f'<rect x="{x}" y="{y}" width="{bar_w}" height="{h}" fill="#168C83" rx="3" />'
            f'<text x="{x + bar_w / 2}" y="145" font-size="9" text-anchor="middle" fill="#40577F">{lbl}</text>'
        )
    return (
        f'<svg width="560" height="160" xmlns="http://www.w3.org/2000/svg" '
        f'style="background:#F7F8FC;border:1px solid #E9EEF6;border-radius:8px;">'
        f'<line x1="34" y1="130" x2="540" y2="130" stroke="#6479A6" stroke-width="1"/>'
        f'{"".join(bars)}'
        f'<text x="40" y="16" font-size="11" font-weight="bold" fill="#172554">'
        f'{html.escape(y_key)} by {html.escape(x_key)}</text></svg>'
    )


def export_html_report(history_row: dict[str, Any], dataset_name: str) -> bytes:
    question = html.escape(str(history_row.get("question", "")))
    explanation = html.escape(str(history_row.get("explanation") or ""))
    sql = html.escape(str(history_row.get("sql") or ""))
    conf = html.escape(str(history_row.get("confidence_label") or "Medium"))
    columns: list[str] = history_row.get("columns") or []
    rows: list[dict[str, Any]] = history_row.get("rows") or []
    assumptions: list[str] = history_row.get("assumptions") or []
    chart = history_row.get("chart")
    svg_chart = _build_svg_bar_chart(columns, rows, chart)

    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in columns)
    trs = "".join(
        "<tr>" + "".join(f"<td>{html.escape('' if r.get(c) is None else str(r.get(c)))}</td>" for c in columns) + "</tr>"
        for r in rows[:25]
    )
    assumptions_html = (
        "<ul>" + "".join(f"<li>{html.escape(a)}</li>" for a in assumptions) + "</ul>"
        if assumptions
        else "<p>None noted.</p>"
    )

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>AskMyData Report — {html.escape(dataset_name)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #172554; max-width: 780px; margin: 24px auto; padding: 0 20px; }}
  h1 {{ font-size: 20px; margin-bottom: 4px; }}
  .meta {{ color: #6479A6; font-size: 12px; margin-bottom: 18px; }}
  .card {{ background: #F7F8FC; border: 1px solid #E9EEF6; border-radius: 8px; padding: 14px; margin-bottom: 14px; }}
  pre {{ background: #172554; color: #F7F8FC; padding: 12px; border-radius: 6px; overflow-x: auto; font-size: 12px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 8px; }}
  th, td {{ border: 1px solid #E9EEF6; padding: 6px 8px; text-align: left; }}
  th {{ background: #E9EEF6; color: #172554; }}
  .badge {{ display: inline-block; background: #168C83; color: white; padding: 2px 8px; border-radius: 99px; font-size: 11px; }}
</style>
</head>
<body>
  <h1>AskMyData Analysis Report</h1>
  <div class="meta">Dataset: {html.escape(dataset_name)} &middot; Generated: {html.escape(str(history_row.get("created_at", "")))} &middot; Confidence: <span class="badge">{conf}</span></div>
  <div class="card"><strong>Question</strong><p>{question}</p><strong>Answer</strong><p>{explanation}</p></div>
  {f'<div class="card"><strong>Chart Preview</strong><div style="margin-top:8px">{svg_chart}</div></div>' if svg_chart else ''}
  <div class="card"><strong>SQL Query</strong><pre>{sql}</pre></div>
  <div class="card"><strong>Assumptions</strong>{assumptions_html}</div>
  <div class="card"><strong>Results (showing {min(len(rows), 25)} of {len(rows)} rows)</strong>
    <table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>
  </div>
</body>
</html>"""
    return doc.encode("utf-8")


def export_pdf_report(history_row: dict[str, Any], dataset_name: str) -> bytes:
    """Generate a clean one-page PDF report using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AMDTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#172554"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "AMDSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#6479A6"),
        spaceAfter=12,
    )
    heading_style = ParagraphStyle(
        "AMDHeading",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=colors.HexColor("#172554"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "AMDBody",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#172554"),
        leading=13,
    )
    code_style = ParagraphStyle(
        "AMDCode",
        parent=styles["Code"],
        fontSize=8,
        textColor=colors.HexColor("#172554"),
        backColor=colors.HexColor("#E9EEF6"),
        leading=11,
        leftIndent=6,
        rightIndent=6,
        spaceBefore=4,
        spaceAfter=6,
    )

    story = [
        Paragraph("AskMyData — Analysis Report", title_style),
        Paragraph(
            f"Dataset: {html.escape(dataset_name)} | "
            f"Confidence: {html.escape(str(history_row.get('confidence_label') or 'Medium'))} | "
            f"Date: {html.escape(str(history_row.get('created_at', ''))[:19])}",
            sub_style,
        ),
        Paragraph("Question", heading_style),
        Paragraph(html.escape(str(history_row.get("question", ""))), body_style),
        Paragraph("Explanation", heading_style),
        Paragraph(html.escape(str(history_row.get("explanation") or "No explanation provided.")), body_style),
        Paragraph("SQL Query", heading_style),
        Paragraph(html.escape(str(history_row.get("sql") or "")).replace("\n", "<br/>"), code_style),
    ]

    assumptions: list[str] = history_row.get("assumptions") or []
    if assumptions:
        story.append(Paragraph("Assumptions", heading_style))
        for a in assumptions[:5]:
            story.append(Paragraph(f"&bull; {html.escape(a)}", body_style))

    columns: list[str] = history_row.get("columns") or []
    rows: list[dict[str, Any]] = history_row.get("rows") or []
    if columns and rows:
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"Results (showing {min(len(rows), 15)} of {len(rows)} rows)", heading_style))
        max_cols = min(len(columns), 6)
        disp_cols = columns[:max_cols]
        table_data = [[str(c)[:18] for c in disp_cols]]
        for r in rows[:15]:
            table_data.append(["" if r.get(c) is None else str(r.get(c))[:22] for c in disp_cols])
        col_width = (7.3 * inch) / max_cols
        t = Table(table_data, colWidths=[col_width] * max_cols, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#172554")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F8FC")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E9EEF6")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t)

    doc.build(story)
    return buf.getvalue()
