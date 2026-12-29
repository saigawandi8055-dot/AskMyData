# AskMyData

![Backend Tests](https://img.shields.io/badge/backend-pytest%2089%20passed-16A34A?style=flat-square)
![Frontend](https://img.shields.io/badge/frontend-Next.js%2015-4338CA?style=flat-square)
![SQL Safety](https://img.shields.io/badge/safety-read--only%20AST%20gate-1E3A8A?style=flat-square)
![Provider](https://img.shields.io/badge/AI-Gemini%20only-5B21B6?style=flat-square)

> **Upload a spreadsheet or document, ask questions in plain English, and get verified answers — AskMyData asks back when a term is unclear.**

---

## What AskMyData Does

### Data Assistant (`/workspace/[id]`)
- **CSV, multi-sheet Excel, and text-based PDFs**: Upload single/multiple CSVs, `.xlsx` workbooks, or text-based `.pdf` files. PDF tables go through a preview step (page number, first 10 rows, include/exclude checkbox, header toggle, cross-page merge detection) before anything is loaded. Scanned and password-protected PDFs are rejected clearly without OCR.
- **Works even without an AI key**: Simple analytical questions (row/column counts, column names and types, distinct values, null counts, min/max/sum/average, top N values, simple `total X by Y` group-bys, and exact-value filters) are answered deterministically with **no AI call** (`Answered without AI`). Successful AI answers are cached by question, schema, and glossary.
- **Rule-based + AI clarifications**: Vague business terms like *"best customer"*, *"top product"*, *"sales"*, and *"recently"* trigger tappable clarification choices and save to your **per-dataset business glossary** — even when no AI key is configured.
- **Demo mode (`DEMO_MODE=true`)**: Optional switch that serves a small set of pre-computed, verified example queries for the **built-in sample retail dataset only**, clearly labeled `Demo answer`. Never used for uploaded files.
- **Defense-in-depth read-only SQL safety gate**: Prompt-injection check, `sqlglot` AST validation, schema identifier check, SQLite `mode=ro`, `PRAGMA query_only=ON`, authorizer, row cap, and 5-second timeout.

### Study Corner (`/study`)
- **PDF, PPTX, DOCX, TXT, and MD support**: Extracts text with page numbers (PDF), slide numbers (PPTX), or section headings (DOCX/TXT/MD).
- **Two modes with on-demand tabs**:
  - **Study mode**: Summary, Important points, Key terms (editable per-document glossary), and Revision questions (2-mark, 5-mark, 10-mark with model answers).
  - **Work mode**: Executive summary, Key decisions, Action items (owner & deadline only if stated), and Risks & open questions.
- **Grounded citations**: Every item carries source references and a verbatim snippet verified deterministically against the extracted text. Click any source chip or extracted section to inspect the exact passage. Export as Markdown or print to PDF.

---

## Quick Start (Windows PowerShell)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
# Edit this one root .env file. The backend reads it from any working directory.
# Set GEMINI_API_KEY and GEMINI_MODEL to enable AI-generated answers.
```
> **Finding valid Gemini model IDs**: Open [Google AI Studio](https://aistudio.google.com/), check the model selector or API docs for currently supported Gemini model IDs, and copy the exact model ID string into `GEMINI_MODEL` and `GEMINI_FALLBACK_MODEL`. Placeholder values (e.g. `your-...`, `another_...`, `..._id_...`) are automatically treated as **Not configured**.

Study Corner still works without an AI key: it switches to **Basic mode**, which shows source-backed excerpts from uploaded notes. AI-generated explanations, summaries, and questions use the Gemini settings in this same `.env` file.

### 2. Test Your Gemini Key & Models
```powershell
backend\.venv\Scripts\python.exe scripts\check_gemini.py
```
This tests each configured model using the `x-goog-api-key` header and prints which models are healthy without ever printing your key.

### 3. Start the Backend (Windows PowerShell)
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 4. Start the Frontend
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Open `http://localhost:3000` and click **Try sample data** or **Open Study Corner**.

### 5. Docker Compose
```powershell
docker compose up --build
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | *(placeholder)* | Google AI Studio API key (sent via `x-goog-api-key` header only) |
| `GEMINI_MODEL` | *(placeholder)* | Primary Gemini model ID from Google AI Studio |
| `GEMINI_FALLBACK_MODEL` | *(placeholder)* | Secondary Gemini model ID (independent free-tier quota) |
| `GEMINI_FALLBACK_MODEL_2` | *(empty)* | Optional third Gemini model ID |
| `GEMINI_MAX_RETRIES` | `3` | Retry count with exponential backoff + jitter on 429/5xx |
| `GEMINI_TIMEOUT_SECONDS` | `30` | Hard timeout per Gemini request |
| `LLM_STARTUP_CHECK` | `true` | Ping configured models on startup |
| `LLM_CIRCUIT_FAILURE_THRESHOLD` | `2` | Failures before tripping model circuit breaker |
| `LLM_CIRCUIT_COOLDOWN_SECONDS` | `60` | Cool-down period before automatic recovery |
| `LLM_QUEUE_MAX_WAIT_SECONDS` | `20` | Max wait in seconds when per-minute limit is hit |
| `DEMO_MODE` | `false` | Serves labeled `Demo answer` queries for built-in sample dataset only |
| `APP_ENV` | `development` | Non-development mode refuses to start with placeholder secrets |
| `SESSION_SECRET` / `AUTH_SECRET` | *(placeholder)* | Signs HTTP-only session cookies |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed frontend origins |
| `DATA_DIR` | `./data` | Storage directory for metadata and dataset SQLite files |
| `MAX_UPLOAD_SIZE_MB` | `10` | Per-file upload limit for Data Assistant |
| `STUDY_MAX_UPLOAD_SIZE_MB` | `15` | Per-file upload limit for Study Corner |
| `STUDY_MAX_PAGES` | `80` | Max pages/sections kept per Study Corner document |
| `STUDY_MAX_CHARS` | `120000` | Max characters kept per Study Corner document |
| `DATASET_TTL_HOURS` | `24` | Auto-expiry for guest datasets and study documents |
| `DAILY_CALL_CAP` | `100` | Per-session daily cap (counts successful AI calls only) |
| `GOOGLE_CLIENT_ID` | *(empty)* | Optional Google OAuth client ID |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Backend API base URL for frontend |

Edit the root `.env` for local settings. `.env.example` is only the clean template used to create it; `backend/.env` is accepted only if the root file is absent. If both exist, root wins and the server warns; do not overwrite existing credentials.

---

## Privacy & Known Limitations

- **Free-tier privacy notice**: Prompts sent to Gemini free-tier models may be used by Google to improve its models. **Do not upload sensitive, confidential, or personal data to the public demo.**
- **No OCR**: Scanned or image-only PDFs are detected and rejected cleanly in both Data Assistant and Study Corner.
- **Document & upload caps**: Study Corner documents are capped at `STUDY_MAX_PAGES` (80) and `STUDY_MAX_CHARS` (120,000), and truncated documents are labeled clearly.
- **Free-tier limits & cold starts**: Free-tier Gemini keys are subject to per-minute and daily limits; free-tier cloud hosting (e.g. Render) spins down after inactivity (30–60s cold starts) and uses ephemeral disk.

---

## Evaluation & Results

Dry-mode harness (no API key required — validates gold SQL and adversarial safety blocks):
```powershell
backend\.venv\Scripts\python.exe eval\run_eval.py --dry
```

Live evaluation (requires a valid `GEMINI_API_KEY` and `GEMINI_MODEL`):
```powershell
backend\.venv\Scripts\python.exe eval\run_eval.py --mode both
```

| Mode | Accuracy | Avg Latency (ms) | Avg LLM Calls |
|---|---|---|---|
| baseline | *run `python eval/run_eval.py` to generate* | — | — |
| full | *run `python eval/run_eval.py` to generate* | — | — |


### Tutor upgrade (development branch)

- The Study Corner selects bounded, overlapping source passages using local BM25 retrieval. Follow-up queries can use recent conversation context. Long-document briefs sample sections in one call and disclose sampling.
- The tutor uses Markdown for conversation and validated JSON for study tabs. Matched quote citations only establish that the source text exists; they do not establish factual correctness. Chat reference chips link to retrieved passages and are not fact-checked.
- Basic mode searches and excerpts actual source material; it does not invent exam questions or answers. An existing question bank can be listed without Gemini. To receive synthesized answers, a working model is required.
- Follow-up answer buttons use the selected turn's recent context. Stop cancels waiting in the browser (it does not guarantee cancelling an already accepted upstream Gemini request).
- Model rotation avoids nested transport retries, rejects invalid keys across the chain, and shares a 24-second model-operation budget. HTTP timeout semantics still allow some overhead; this is not a hard guarantee for every request.
- Streaming, local OCR and optional local embeddings are not implemented. Image-only PDFs require text extraction elsewhere. Gemini image analysis requires valid credentials.

**Windows: configure the model without guessing model IDs.** From the project root, keep your existing root `.env` if present. If only `backend/.env` exists, copy it to the root rather than overwriting it with the template. Otherwise copy `.env.example` to `.env`. Enter your key locally, never in chat. Then run:

```powershell
backend\.venv\Scripts\python.exe scripts\check_gemini.py --list-models
# Select eligible model IDs in Google AI Studio and set GEMINI_MODEL / GEMINI_FALLBACK_MODEL.
backend\.venv\Scripts\python.exe scripts\check_gemini.py
```

Model listing does not establish free-tier eligibility. Check [Google's pricing](https://ai.google.dev/gemini-api/docs/pricing) and your project's limits in AI Studio. Keep billing disabled if you want no paid usage. Free-tier content may be used by the provider; do not upload confidential materials. A 401 means the supplied credential was rejected; retries and prompts cannot fix it.

Run deterministic checks from the root:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests
backend\.venv\Scripts\python.exe eval/run_eval.py --dry
```

See [audit](docs/AUDIT.md) for actual test evidence and open items. Live Gemini answer quality is not yet verified.

After the key test succeeds and the backend is running, optionally run `backend\\.venv\\Scripts\\python.exe eval\\run_tutor_eval.py`. The eight original educational questions check lexical checkpoints, preserve answer text for manual factual review, and refuse to count Basic mode as AI accuracy. The results file is ignored by Git; do not upload it with other private documents.


### Data workspace usability upgrade

The redesigned workspace includes table/field search, read-only table previews, clearer sampled relationship overlap and explicit review status, independent scrolling panels, compact answers with expandable detail, searchable/sortable returned rows, metric-aware chart switching and query evidence. Recent completed conversation results are restored from storage without using model quota. Choose **Ask about this result** for a contextual follow-up; the server retrieves the previous executed SQL only from the same owned dataset. This does not establish factual correctness, and contextual follow-ups require a configured model. SQL runtime is distinct from response latency. See [docs/AUDIT.md](docs/AUDIT.md) for validation and outstanding work.

### AI connection recovery and configuration audit

Use the repository-root `.env` as the single config file. Existing backend-only installations remain supported, but if both files exist the root wins. Environment variables in your current process can override file settings. Do not print or commit any real API keys. After confirming the root key works, move `backend/.env` to a private backup; do not delete backups until you have verified your configuration.

- `LLM_STARTUP_CHECK=true` verifies configured models during startup, using a single short generation request per eligible model with an 8-second timeout.
- `LLM_AUTO_RECOVERY=true` (default) checks previously failing models in the background without page polling consuming AI requests. Recovery checks are limited per running backend to one per minute, six per hour and twelve per UTC day, and respect model cooldowns, RPM and daily budgets. They do not automatically retry invalid credentials or inaccessible model IDs.
- Click the AI availability badge and select **Reconnect AI** to attempt a check when an eligible model needs one. A working fallback remains usable when the primary is failing. Model checks and unsuccessful provider attempts count against the backend's in-memory model budget; actual provider quotas may be shared or stricter.
- Changing an API key or model name still requires a backend restart. Temporary failures can recover without one. No cloud model can guarantee uninterrupted availability.
- Run `backend\.venv\Scripts\python.exe scripts\audit_ai_config.py` from the root on Windows to inspect local configuration, ignored paths and recognizable key patterns in reachable Git history. The script never prints keys. It cannot prove a key was never leaked. If a real credential is exposed, revoke it in the provider console before sharing the repo.
