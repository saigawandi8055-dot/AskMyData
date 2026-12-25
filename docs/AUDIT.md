# AskMyData Repository Audit (Final)

Date: 2026-12-25  

## Final Verification Results
- **Backend pytest**: `54 passed, 1 warning in 11s` (includes LLM router fallback, auth/isolation, delete-my-data/delete-account, SQL safety, ingestion, relationships, glossary, pipeline, exports).
- **Backend ruff**: `All checks passed!`
- **Eval dry mode**: `python eval/run_eval.py --dry` → **45/45 gold SQL valid**, **18/18 (100.0%) adversarial prompts blocked** (259.41 ms).
- **Frontend typecheck (`tsc --noEmit`)**: Passed (0 errors).
- **Frontend lint (`next lint`)**: Passed (0 ESLint warnings/errors).
- **Frontend tests (`vitest run`)**: `2 passed, 3 tests passed` in 6.26s.
- **Frontend production build (`next build`)**: Passed (compiled in 7.7s, all 7 routes generated cleanly).
- **Not verifiable without live credentials**: Live Gemini / OpenRouter HTTP calls, Google OAuth token verification, and live `eval/run_eval.py --mode both` accuracy numbers. (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, and `GOOGLE_CLIENT_ID` are not set in the shell environment.)

## Final Feature Checklist

| Feature | Status | Evidence |
|---|---|---|
| Upload CSV/XLSX (multi-file & multi-sheet), schema detection, sample dataset | **DONE** | `backend/app/services/ingest.py`, `relationships.py`, `routes_datasets.py`; `test_csv_ingestion_and_bad_file_rejection`, `test_multisheet_xlsx_and_relationship_detection`, `test_sample_retail_dataset_profile_and_relationships` |
| Question-to-SQL pipeline with read-only safety gate | **DONE** | `backend/app/services/pipeline.py`, `sql_safety.py`, `session_db.py`; `test_adversarial_sql_is_blocked`, `test_readonly_sqlite_blocks_writes_and_catalog`, `test_identifier_validation_catches_hallucinated_table_and_column`, `test_sql_self_repair_loop` |
| Clarification questions for vague terms & learning business glossary | **DONE** | `backend/app/services/glossary.py`, `ClarificationCard.tsx`; `test_clarification_loop_saves_glossary_and_reuses`, `ClarificationCard.test.tsx` |
| Results with table, auto-chosen chart, explanation, "View SQL", confidence label, Correct/Wrong | **DONE** | `ResultCard.tsx`, `frontend/src/lib/format.ts`, `InfoTooltip.tsx` — answer-first hierarchy, right-aligned numbers, currency & thousands formatting, sticky headers, humanized column names, Copy & Download CSV buttons, tooltips for glossary/confidence/assumptions. |
| Glossary page, history, stats page, CSV export | **DONE** | `glossary/[id]/page.tsx`, `history/[id]/page.tsx`, `stats/page.tsx`, `backend/app/services/exports.py`; plain-language subtitles and glossary info tooltip added. |
| LLM providers with fallback (Gemini primary, Gemini fallback model, OpenRouter `:free` guard) | **DONE** | `backend/app/llm/router.py`, `openrouter.py`, `gemini.py`, `factory.py`, `config.py`, `app_db.py` safe additive migrations; `test_llm_router.py` (4 tests passing). |
| Login & signup (email & Google), guest mode, account page, delete-my-data | **DONE** | Backend: `routes_auth.py` (rate limiting, `GET /auth/data-summary`, `DELETE /auth/data`, `DELETE /auth/me`), `test_data_summary_delete_data_and_delete_account`. Frontend: `/auth/page.tsx` and `/account/page.tsx` with data summary, delete-my-data, delete-account. Google Sign-In requires `GOOGLE_CLIENT_ID` configured manually. |
| Study Corner (document upload, summary, key points, key terms, revision questions with source citations) | **NOT DONE** | Honestly marked **Coming soon** on the home page. DB table schemas exist in `app_db.py`, but extraction dependencies (`pypdf`, `python-pptx`, `python-docx`), routes, UI, and tests are not built yet. |
| Royal home page redesign, dark mode, 3-panel workspace, mobile tabs, README | **DONE** | `tailwind.config.ts`, `globals.css`, `layout.tsx` (Plus Jakarta Sans), `ThemeToggle.tsx`, `HeroPreview.tsx`, `Navbar.tsx`, `page.tsx` (all 8 sections), `workspace/[id]/page.tsx` (3-panel desktop collapsing to tabs on mobile), polished `README.md`. |
| Tests, eval script, CI workflow, Docker files | **DONE** | 54 backend tests, 3 frontend tests, `eval/run_eval.py`, `.github/workflows/ci.yml`, Dockerfiles, `docker-compose.yml`. |
