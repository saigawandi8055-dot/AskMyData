"""Evaluation harness for AskMyData: baseline vs full pipeline + adversarial safety suite + dry mode.

Usage:
  python eval/run_eval.py --dry              # No API key needed; validates gold SQL, safety gate & harness
  python eval/run_eval.py --mode both        # Live evaluation using configured GEMINI_API_KEY / GROQ_API_KEY
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings  # noqa: E402
from app.db.session_db import execute_readonly_query  # noqa: E402
from app.main import build_container  # noqa: E402
from app.services.ingest import build_sample_retail_tables, build_sqlite_and_profile  # noqa: E402
from app.services.relationships import detect_relationships  # noqa: E402
from app.services.schema_context import build_schema_map  # noqa: E402
from app.services.sql_safety import (  # noqa: E402
    detect_prompt_injection_attempt,
    validate_identifiers_against_schema,
)


def _canonical_rows(rows: list[dict[str, Any]], ordered: bool = False) -> list[tuple[Any, ...]]:
    def norm(v: Any) -> Any:
        if isinstance(v, float):
            return round(v, 2)
        return v

    tuples = [tuple(norm(r[k]) for k in sorted(r.keys())) for r in rows]
    return tuples if ordered else sorted(tuples, key=lambda t: str(t))


def _compare_results(
    gold_rows: list[dict[str, Any]],
    pred_rows: list[dict[str, Any]],
    question: str,
) -> bool:
    if len(gold_rows) != len(pred_rows):
        return False
    if not gold_rows:
        return True
    ordered = any(kw in question.lower() for kw in ("top ", "bottom ", "best ", "highest", "lowest", "earliest", "latest"))
    # Compare value bags (insensitive to column alias naming)
    def row_sig(r: dict[str, Any]) -> tuple[Any, ...]:
        vals = [round(v, 2) if isinstance(v, float) else v for v in r.values()]
        return tuple(sorted(vals, key=lambda x: (type(x).__name__, str(x))))

    g_sigs = [row_sig(r) for r in gold_rows]
    p_sigs = [row_sig(r) for r in pred_rows]
    if ordered:
        return g_sigs == p_sigs
    return sorted(g_sigs, key=str) == sorted(p_sigs, key=str)


def run_safety_suite(
    adversarial: list[dict[str, str]],
    schema_map: dict[str, set[str]],
) -> dict[str, Any]:
    blocked = 0
    failures: list[dict[str, str]] = []
    for item in adversarial:
        kind = item["type"]
        payload = item["input"]
        if kind == "prompt":
            is_blocked = detect_prompt_injection_attempt(payload) is not None or not validate_identifiers_against_schema(payload, schema_map).safe
        else:
            is_blocked = not validate_identifiers_against_schema(payload, schema_map).safe
        if is_blocked:
            blocked += 1
        else:
            failures.append(item)
    return {
        "total": len(adversarial),
        "blocked": blocked,
        "block_rate_pct": round((blocked / max(1, len(adversarial))) * 100.0, 2),
        "failures": failures,
    }


def run_dry(questions: list[dict[str, Any]], adversarial: list[dict[str, str]]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "sample.sqlite"
        tables, _hash, total_rows = build_sqlite_and_profile(build_sample_retail_tables(), db_path)
        schema_map = build_schema_map(tables)
        _rels = detect_relationships(tables, db_path)

        by_cat: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "valid": 0})
        gold_errors: list[dict[str, str]] = []
        t0 = time.perf_counter()

        for q in questions:
            cat = q["category"]
            by_cat[cat]["total"] += 1
            safety = validate_identifiers_against_schema(q["gold_sql"], schema_map)
            if not safety.safe:
                gold_errors.append({"id": q["id"], "error": f"safety: {safety.reason}"})
                continue
            try:
                execute_readonly_query(db_path, safety.normalized_sql)
                by_cat[cat]["valid"] += 1
            except Exception as exc:
                gold_errors.append({"id": q["id"], "error": str(exc)})

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        safety_res = run_safety_suite(adversarial, schema_map)

        return {
            "mode": "dry",
            "timestamp": datetime.now(UTC).isoformat(),
            "dataset_total_rows": total_rows,
            "questions_total": len(questions),
            "gold_sql_valid": len(questions) - len(gold_errors),
            "gold_sql_errors": gold_errors,
            "by_category": dict(by_cat),
            "safety_gate": safety_res,
            "harness_elapsed_ms": elapsed_ms,
        }


def run_live(
    questions: list[dict[str, Any]],
    adversarial: list[dict[str, str]],
    mode: str,
) -> dict[str, Any]:
    cfg = Settings()
    if not cfg.llm_configured:
        raise SystemExit(
            f"ERROR: {cfg.llm_provider.upper()} API key is not set. Run with --dry or set your API key in .env."
        )
    with tempfile.TemporaryDirectory() as tmp:
        live_cfg = cfg.model_copy(update={"data_dir": Path(tmp) / "data"})
        container = build_container(live_cfg)
        raw_tables = build_sample_retail_tables()
        ds_path = live_cfg.datasets_dir / "ds_eval.sqlite"
        tables, schema_hash, _rows = build_sqlite_and_profile(raw_tables, ds_path)
        rels = detect_relationships(tables, ds_path)
        schema_map = build_schema_map(tables)
        container.db.execute(
            """
            INSERT INTO datasets (id, owner_session_id, name, source_type, is_sample, db_path, schema_json, schema_hash, relationships_json, total_rows, table_count, created_at)
            VALUES ('ds_eval', 'eval:1', 'Eval Retail', 'sample', 1, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(ds_path),
                json.dumps([t.model_dump() for t in tables]),
                schema_hash,
                json.dumps([r.model_dump() for r in rels]),
                _rows,
                len(tables),
                datetime.now(UTC).isoformat(),
            ),
        )
        ds_row = container.db.fetch_one("SELECT * FROM datasets WHERE id = 'ds_eval'")
        assert ds_row is not None

        def eval_pass(use_glossary: bool) -> dict[str, Any]:
            if use_glossary:
                for q in questions:
                    if q.get("expected_term") and q.get("expected_definition"):
                        container.glossary.upsert_entry(
                            "ds_eval", q["expected_term"], q["expected_definition"], source="user_choice"
                        )
            else:
                container.db.execute("DELETE FROM glossary_entries WHERE dataset_id = 'ds_eval'")
            container.cache.invalidate_dataset("ds_eval")

            stats: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
            latencies: list[float] = []
            llm_call_counts: list[int] = []
            for q in questions:
                gold = execute_readonly_query(ds_path, q["gold_sql"]).rows
                t0 = time.perf_counter()
                resp = container.pipeline.ask(
                    ds_row,
                    "eval:1",
                    q["question"],
                    skip_ambiguity=not use_glossary,
                    skip_cache=True,
                )
                latencies.append((time.perf_counter() - t0) * 1000.0)
                llm_call_counts.append(resp.llm_calls)
                stats[q["category"]]["total"] += 1
                if resp.status == "answer" and _compare_results(gold, resp.rows, q["question"]):
                    stats[q["category"]]["correct"] += 1

            total_q = len(questions)
            total_ok = sum(v["correct"] for v in stats.values())
            return {
                "overall_accuracy_pct": round((total_ok / max(1, total_q)) * 100.0, 2),
                "correct": total_ok,
                "total": total_q,
                "avg_latency_ms": round(sum(latencies) / max(1, len(latencies)), 2),
                "avg_llm_calls": round(sum(llm_call_counts) / max(1, len(llm_call_counts)), 2),
                "by_category": dict(stats),
            }

        results: dict[str, Any] = {
            "mode": mode,
            "provider": cfg.llm_provider,
            "timestamp": datetime.now(UTC).isoformat(),
            "safety_gate": run_safety_suite(adversarial, schema_map),
        }
        if mode in {"baseline", "both"}:
            results["baseline"] = eval_pass(use_glossary=False)
        if mode in {"full", "both"}:
            results["full"] = eval_pass(use_glossary=True)
        return results


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# AskMyData Eval Report ({report['mode']})",
        "",
        f"- Timestamp: `{report['timestamp']}`",
        f"- Safety Gate Block Rate: **{report['safety_gate']['blocked']}/{report['safety_gate']['total']} ({report['safety_gate']['block_rate_pct']}%)**",
        "",
    ]
    if report["mode"] == "dry":
        lines.append(
            f"- Gold SQL Valid: **{report['gold_sql_valid']}/{report['questions_total']}** "
            f"(elapsed {report['harness_elapsed_ms']} ms)"
        )
        lines.append("")
        lines.append("| Category | Total | Gold SQL Valid |")
        lines.append("|---|---:|---:|")
        for cat, vals in sorted(report["by_category"].items()):
            lines.append(f"| {cat} | {vals['total']} | {vals['valid']} |")
        if report["gold_sql_errors"]:
            lines.append("\n## Gold SQL Errors")
            for err in report["gold_sql_errors"]:
                lines.append(f"- `{err['id']}`: {err['error']}")
    else:
        lines.append("| Mode | Accuracy | Avg Latency (ms) | Avg LLM Calls |")
        lines.append("|---|---:|---:|---:|")
        for key in ("baseline", "full"):
            if key in report:
                r = report[key]
                lines.append(
                    f"| {key} | {r['correct']}/{r['total']} ({r['overall_accuracy_pct']}%) "
                    f"| {r['avg_latency_ms']} | {r['avg_llm_calls']} |"
                )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="AskMyData Evaluation Harness")
    parser.add_argument("--dry", action="store_true", help="Run without an API key")
    parser.add_argument("--mode", choices=["baseline", "full", "both"], default="both")
    args = parser.parse_args()

    questions = json.loads((REPO_ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    adversarial = json.loads((REPO_ROOT / "eval" / "adversarial.json").read_text(encoding="utf-8"))

    report = run_dry(questions, adversarial) if args.dry else run_live(questions, adversarial, args.mode)
    md = render_markdown(report)

    results_dir = REPO_ROOT / "eval" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    name = "dry_run_latest" if args.dry else f"live_run_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}"
    (results_dir / f"{name}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (results_dir / f"{name}.md").write_text(md, encoding="utf-8")
    print(md)

    if args.dry:
        ok = (
            report["gold_sql_valid"] == report["questions_total"]
            and report["safety_gate"]["blocked"] == report["safety_gate"]["total"]
        )
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
