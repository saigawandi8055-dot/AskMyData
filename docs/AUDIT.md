# Tutor quality and reliability audit

Base: study-tutor-wip, GitHub commit 3fe2dd39dbfbe317a03e7f6a01df042ba54f33a8. Original 121 source files downloaded and checked against Git blob hashes. Main and existing WIP preserved.

## Baseline
- Backend: 77 passed, 1 failed (encrypted PDF exception classification).
- Frontend: 8 existing component tests passed; TypeScript and production build passed.

## Implemented and verified
| Area | Evidence |
|---|---|
| Configuration | Root env canonical, legacy backend env if root missing, warning if both; restored template; diagnostic model listing / real ping script |
| Data and study uploads | Real FastAPI HTTP smoke run: text PDF, short PDF, PPTX, DOCX, TXT, MD, scanned PDF rejection, sales CSV, 37,183-row CSV, multi-sheet Excel, multiple CSVs and PDF preview + explicit confirmation |
| SQL | Existing tests cover read-only gate, clarification, glossary, calculations, exports, ownership; dry evaluation: 45/45 gold queries valid, 18/18 safety cases blocked |
| Retrieval | Paragraph-aware overlapping BM25 ranked passages, budget, recent context, six synthetic educational ranking checks |
| Citation handling | Full quote must match exact reference; inline tags reference retrieved pages only, not factual verification |
| Offline mode | No artificial revision prompts; question bank questions listed explicitly without generated answers; unrelated searches return no matching evidence |
| Reliability | Shared 24s model-operation budget, one HTTP attempt per routed model, circuit state, invalid shared key skips entire chain, bounded JSON retry, async routes offload model/file reading |
| Tutor UX | Selected chat answer follow-up actions, client cancellation, cache version bump, retry Basic tabs, Markdown/table/math/diagram components retained |
| Security | No real credentials added; existing ownership and SQL gate retained |

## Test evidence
- Current backend suite: 87 passed (including 9 new retrieval/reliability cases). Ruff and mypy passed; measured coverage 85.39%.
- Current frontend: TypeScript, lint, 8 component tests and production build passed; final citation drawer change subsequently type-checked.
- Real HTTP smoke: study uploads about 4–55 ms, no-key summary requests 3–4 ms, large CSV upload 233 ms, deterministic row count 12 ms in this environment. These are a single local smoke run on synthetic files, not production latency claims.
- All six retrieval fixture prompts selected the expected top page. This is not a live model accuracy benchmark.
- No user's Gemini key was available here. Live tutoring, numerical answer correctness, question generation, follow-up quality and account-specific free-tier availability remain **unverified**.
- No generated live accuracy numbers are claimed.

## Remaining
- Real Gemini model verification with user's account/key; compare responses against educational factual checkpoints.
- Genuine token streaming, server-side cancellation of upstream generation, optional OCR/local embeddings, background processing and full browser interactive/mobile QA are not implemented/verified.
- On-demand per-question revision answer generation is not a separate feature; chat follow-ups provide the user-controlled mechanism. Long document briefs may sample instead of process every sentence; the app discloses this.
- Shared time budget bounds transport attempts, but HTTP per-operation timeouts do not guarantee strict total wall latency. Stop aborts client waiting, not provider billing.
- Git history secret scanning could not be completed from a content-only snapshot; rotate any key previously exposed. GitHub Actions remote results remain to be checked on the new branch.
- Added optional live educational checkpoint runner `eval/run_tutor_eval.py` with eight original questions and follow-ups. Not executed with a live model because no credential was available.

## Workspace polish (follow-up upgrade)
- Replaced the schema list with searchable, collapsible table cards, expandable field metadata, and a read-only preview (up to 20 rows, owned dataset only).
- Relationship cards use human-readable names and display sampled distinct-key overlap separately from heuristic confidence. Automatically enabled joins remain enabled; they are not labeled user-confirmed. User review is explicit.
- The workspace has independent scrolling panels, collapsible desktop sidebars, responsive mobile tabs, a fixed composer, and a compact evidence panel. SQL execution time is separate from browser-observed response time.
- Result cards expose the brief answer first, detailed analysis on request, clickable suggested questions, searchable/sortable/paged returned rows, errors with retry, and saved feedback on restored answers. The last 30 completed history entries can be restored without model calls. Pending clarifications are not restored; re-ask after a reload.
- Explicit "Ask about this result" and common follow-up phrases pass a bounded, server-loaded prior executed query from the same owned dataset. The SQL guard is unchanged. Follow-ups requesting previous-query context use the AI path rather than the standalone deterministic templates. Unit tests verify context delivery and same-dataset enforcement with mocked models; live follow-up accuracy still needs a real evaluation.
- Chart selection preserves missing values, orders ISO dates chronologically, shows row limits, and allows column, horizontal bar, line, and eligible donut charts. Choose one metric at a time to avoid mixing scales. Currency symbols require an explicit currency code in the column name.
- Query cache keys now preserve case/whitespace and use a version prefix; older cache entries are bypassed, not history data.
- History and stats have improved navigation, theme consistency, and load errors. Authentication, Study Corner generation, provider configuration, and API keys were left intact.
- Validation: 89 passing backend tests, Ruff check on changed backend files, mypy, 11 passing frontend tests, TypeScript, production build. Real chromium smoke of sample upload, preview, query, history reload, follow-up selection, left-panel toggle, and mobile tabs; no page errors or horizontal viewport overflow at 390px. No private Gemini key was used; sample demo answers explicitly identified. Stop aborts client waiting, not necessarily server computation.

Still planned: saved report/dashboard, full data-quality remediation, OCR, study flashcards/quizzes/on-demand revision answers, authentication recovery/verification, live AI benchmark, and broader accessibility/performance/deployment checks. These are not marked complete.
