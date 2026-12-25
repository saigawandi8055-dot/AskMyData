# AskMyData Upgrade Progress

| Phase | Status | Summary | Tested | Next Step |
|---|---|---|---|---|
| Phase 1: Gemini-Only Chain & Status | DONE | Removed OpenRouter, added `GEMINI_FALLBACK_MODEL_2`, per-model quota/cooldown tracking, startup ping checks, `GET /api/v1/providers/status`, production secret validation | `test_llm_router.py` (6 passed) | Committed (`ddd3266`) |
| Phase 2: No-AI Fallback & Resilience | DONE | Template-based `Answered without AI`, answer cache, circuit breaker + recovery, brief RPM queue + UI wait banner, compact schema, successful-calls-only cap, specific error messages | `test_no_ai_and_resilience.py` (3 passed), `test_pipeline.py` | Committed (`1df52eb`, `b09bdf5`) |
| Phase 3: PDF Support (Data Assistant) | DONE | `pdfplumber` table extraction, preview/confirm UI, cross-page merge, scanned/no-table/password-protected detection | `test_pdf_tables.py` (3 passed) | Committed (`a228876`) |
| Study Corner (`/study`) | DONE | PDF/PPTX/DOCX/TXT/MD extraction, scanned/encrypted/truncation handling, Study & Work modes, on-demand generation + caching, map-reduce batching, deterministic citation verification, source passage drawer, per-doc glossary, Markdown export & print CSS | `test_study_corner.py` (5 passed), `next build`, `vitest` | Committing now |
