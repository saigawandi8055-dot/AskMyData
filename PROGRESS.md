# AskMyData Upgrade Progress

| Phase | Status | Summary | Tested | Next Step |
|---|---|---|---|---|
| Audit (`docs/AUDIT.md`) | DONE | Full audit of backend, frontend, eval, ops, docs vs spec | File inspection + git status/diff | Phase 1: LLM provider fallback & hardening |
| Phase 1: Data Assistant & LLM Fallback | DONE | `GEMINI_FALLBACK_MODEL`, OpenRouter `:free` guard, `RoutedLLMProvider`, startup check, safe SQLite migrations, provider usage metrics, `eval/run_eval.py` lint fix | `pytest` (53 passed), `ruff` (clean) | Phase 2: Auth & delete-my-data |
| Phase 2: Royal Design Overhaul | IN_PROGRESS | Royal palette tokens, dark mode, animations, 8-section home page with preview & Study Corner card, 3-panel workspace | Pending | Build design tokens + components |
| Phase 3: Auth & Account Page | PARTIAL | Backend complete: auth rate limit, data summary, delete-my-data, delete-account endpoints + tests. Frontend `/account` page next. | `test_auth_and_isolation.py` (4 passed) | Build `/account` & Google button UI |
| Phase 4: Study Corner | NOT DONE | PDF/PPTX/DOCX/TXT/MD extraction, scanned PDF detection, map-reduce STUDY/WORK modes, grounded citations, UI, eval, tests | Pending | After Phase 3 |
| Phase 5: Eval, Security, Ops, Docs | NOT DONE | Metrics provider breakdown, README free-tier notice & Google OAuth guide, CI check, final acceptance report | Pending | After Phase 4 |
