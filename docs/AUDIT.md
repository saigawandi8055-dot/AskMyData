# AskMyData Repository Audit

Date: 2026-12-25  
Audited at commit: `591fc49` (+ uncommitted Phase 1 LLM router edits in working tree)

## Baseline Verification Results
- **Backend pytest**: `53 passed, 1 warning in 14s` (including `test_llm_router.py` covering Gemini fallback, OpenRouter `:free` guard, and startup check).
- **Backend ruff**: `eval/run_eval.py` had 1 `BLE001` warning (fixed).
- **Eval dry mode**: `python eval/run_eval.py --dry` → **45/45 gold SQL valid**, **18/18 (100.0%) adversarial prompts blocked** (259.41 ms).
- **Frontend typecheck (`tsc --noEmit`)**: Passed (0 errors).
- **Frontend lint (`next lint`)**: Passed (0 ESLint warnings/errors).
- **Frontend tests (`vitest run`)**: `2 passed, 3 tests passed` in 7.44s.
- **Not verifiable without live credentials**: Live Gemini / OpenRouter HTTP calls, Google OAuth token verification, and live `eval/run_eval.py --mode both` accuracy numbers. (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, and `GOOGLE_CLIENT_ID` are not set in the shell environment.)

## Feature Checklist

| Feature | Status | Evidence |
|---|---|---|
| Upload CSV/XLSX (multi-file & multi-sheet), schema detection, sample dataset | **DONE** | `backend/app/services/ingest.py`, `backend/app/services/relationships.py`, `backend/app/api/routes_datasets.py`; `test_csv_ingestion_and_bad_file_rejection`, `test_multisheet_xlsx_and_relationship_detection`, `test_sample_retail_dataset_profile_and_relationships` |
| Question-to-SQL pipeline with read-only safety gate | **DONE** | `backend/app/services/pipeline.py`, `backend/app/services/sql_safety.py`, `backend/app/db/session_db.py`; `test_adversarial_sql_is_blocked`, `test_readonly_sqlite_blocks_writes_and_catalog`, `test_identifier_validation_catches_hallucinated_table_and_column`, `test_sql_self_repair_loop` |
| Clarification questions for vague terms & learning business glossary | **DONE** | `backend/app/services/glossary.py`, `backend/app/services/pipeline.py`, `frontend/src/components/ClarificationCard.tsx`; `test_clarification_loop_saves_glossary_and_reuses`, `ClarificationCard.test.tsx` |
| Results with table, auto-chosen chart, explanation, "View SQL", confidence label, Correct/Wrong | **PARTIAL** | `backend/app/services/chart_selector.py`, `frontend/src/components/ResultCard.tsx`, `frontend/src/components/ChartView.tsx`; `ResultCard.test.tsx`. Missing neat number/currency formatting, right-aligned numbers, sticky table headers, readable column names, and Copy button. |
| Glossary page, history, stats page, CSV export | **DONE** | `frontend/src/app/glossary/[id]/page.tsx`, `history/[id]/page.tsx`, `stats/page.tsx`, `backend/app/services/exports.py`; `test_exports_csv_html_pdf`, `test_full_api_flow_upload_feedback_export_metrics` |
| LLM providers with fallback (Gemini primary, Gemini fallback model, OpenRouter `:free` guard) | **DONE** | `backend/app/llm/router.py`, `openrouter.py`, `gemini.py`, `factory.py`, `config.py`, `app_db.py` safe additive migrations (`_ensure_column`); `test_llm_router.py` (4 tests passing). |
| Login & signup (email & Google), guest mode, account page, delete-my-data | **PARTIAL** | Email/password & guest work (`backend/app/services/auth.py`, `routes_auth.py`, `test_register_login_and_persisted_datasets`). Missing: auth endpoint rate limiting, Google Sign-In button UI, dedicated `/account` page with saved datasets / glossary / "delete my data" / "delete account", and email verify / password reset endpoints. |
| Study Corner (document upload, summary, key points, key terms, revision questions with source citations) | **MISSING** | DB tables drafted in `app_db.py` only; no extraction service, API routes, frontend `/study` page, citation validator, or tests exist yet. |
| Tests, eval script, CI workflow, Docker files, README | **PARTIAL** | Backend tests (49), frontend tests (3), `eval/run_eval.py`, `.github/workflows/ci.yml`, Dockerfiles, `docker-compose.yml`, and `README.md` exist. Need tests for LLM fallback router, Study Corner, auth delete-data; update README with badges, updated mermaid diagram, and free-tier notice; remove stray `package-lock.json` and `backend/agroverse`. |

## Issues Found in Working Tree
1. Stray empty file `backend/agroverse` (untracked).
2. Stray root `package-lock.json` (untracked) causing Next.js multiple-lockfile warning.
3. Uncommitted Phase 1 changes in `backend/app/llm/*`, `config.py`, `main.py`, `db/app_db.py`, `models/schemas.py`, `services/metrics.py`, `.env.example` (note: `.env.example` is now clean with no secrets).
4. Existing `app_metadata.sqlite` databases created before adding `provider_label` to `metrics_events` or `email_verified` to `users` would need safe `ALTER TABLE` migrations on init.
5. `eval/run_eval.py` has minor ruff warnings (unused `noqa: E402` and `BLE001`).
