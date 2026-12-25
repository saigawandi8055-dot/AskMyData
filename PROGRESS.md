# AskMyData Upgrade Progress

| Phase | Status | Summary | Tested | Next Step |
|---|---|---|---|---|
| Audit (`docs/AUDIT.md`) | DONE | Full audit of backend, frontend, eval, ops, docs vs spec | Baseline checks run | Completed |
| Phase 1: Data Assistant & LLM Fallback | DONE | `GEMINI_FALLBACK_MODEL`, OpenRouter `:free` guard, `RoutedLLMProvider`, startup check, safe SQLite migrations, provider usage metrics, `eval/run_eval.py` lint fix | `pytest` (53 passed), `ruff` (clean) | Committed (`36722d7`) |
| Phase 2: Auth & Account Page | DONE | Backend auth rate limit, data summary, delete-my-data, delete-account + `/account` & upgraded `/auth` pages | `test_auth_and_isolation.py` (4 passed) | Backend committed (`d43829e`); frontend committing next |
| Phase 3: Royal Design Overhaul & Polish | DONE | Royal palette tokens, dark mode, Plus Jakarta Sans, 8-section home page with animated preview & honest Study Corner "Coming soon" badge, 3-panel workspace collapsing to mobile tabs, formatted tables with Copy & Download CSV, info tooltips, polished README | `typecheck`, `lint`, `vitest`, `next build` | Commit frontend + README |
| Phase 4: Study Corner | NOT DONE | DB tables exist in `app_db.py`; needs `pypdf`/`python-pptx`/`python-docx`, extraction service, routes, UI, citation checks, tests | Not started | Optional future phase |
