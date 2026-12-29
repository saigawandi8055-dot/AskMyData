# AskMyData Upgrade Progress

| Phase | Status | Summary | Tested | Next Step |
|---|---|---|---|---|
| Phase 1: Gemini-Only Chain & Diagnostics | DONE | Gemini-only `RoutedLLMProvider`, `x-goog-api-key` header only, placeholder model detection (`Not configured`), 401/`ACCESS_TOKEN_TYPE_UNSUPPORTED`/404/429/timeout error mapping, `scripts/check_gemini.py`, `GET /api/v1/providers/status`, production secret guard | `test_llm_router.py` (7 passed) | Complete |
| Phase 2: No-Key, Demo Mode & Resilience | DONE | Template-based `Answered without AI` (counts, types, distinct, nulls, aggs, top N, `total X by Y` group-by, exact-value filters), rule-based clarifications for sample vague terms, `DEMO_MODE=true` sample-only `Demo answer`, cache, circuit breaker, RPM queue, successful-calls-only cap | `test_no_ai_and_resilience.py` (4 passed), `test_pipeline.py` | Complete |
| Phase 3: PDF Support (Data Assistant) | DONE | `pdfplumber` table extraction, preview/confirm UI, cross-page merge, scanned/no-table/password-protected detection | `test_pdf_tables.py` (3 passed) | Complete |
| Phase 4: Study Corner (`/study`) | DONE | PDF/PPTX/DOCX/TXT/MD extraction, scanned/encrypted/truncation handling, Study & Work modes, on-demand generation + caching, map-reduce batching, deterministic citation verification, extracted section browser for no-key mode, Markdown export | `test_study_corner.py` (6 passed), `next build`, `vitest` | Complete |
| Phase 5: Security, Cleanup & Docs | DONE | Verified `.gitignore` covers `.env`, `venv`, `.venv`, `node_modules`, `*.db`, `.coverage`, `.pytest_cache`, `.ruff_cache`; 0 leaked keys; removed leftover OpenRouter refs; updated `README.md`, `PROGRESS.md`, `docs/AUDIT.md` | 71 backend tests, `ruff`, `tsc`, `next lint`, `vitest`, `next build` | Complete |

## Tutor quality and reliability upgrade
See docs/AUDIT.md for the audited baseline, checked regression tests, real HTTP uploads and remaining live model checks. The root .env is canonical; old backend/.env remains a fallback when root has no file. Use scripts/check_gemini.py --list-models and scripts/check_gemini.py before testing live AI. No live Gemini quality numbers are claimed.

## Workspace usability upgrade
Implemented the workspace redesign and first functional-polish pass described in docs/AUDIT.md. The prior tutor implementation and Gemini settings were preserved. Backend schema changes are additive migrations only. Apply the upgrade patch to the existing tutor-quality-reliability code, run backend tests and the frontend build, then restart both servers. Next: test real Gemini follow-ups with the student's own valid key, then consider saved analysis reports and expanded Study Corner tools.
