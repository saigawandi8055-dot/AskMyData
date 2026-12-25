# AskMyData

![Backend Tests](https://img.shields.io/badge/backend-pytest%2068%20passed-16A34A?style=flat-square)
![Frontend](https://img.shields.io/badge/frontend-Next.js%2015-4338CA?style=flat-square)
![SQL Safety](https://img.shields.io/badge/safety-read--only%20AST%20gate-1E3A8A?style=flat-square)
![Provider](https://img.shields.io/badge/AI-Gemini%20only-5B21B6?style=flat-square)

> **Upload a spreadsheet or document, ask questions in plain English, and get verified answers — AskMyData asks back when a term is unclear.**

---

## Key Features

### Data Assistant (`/workspace/[id]`)
- **CSV, multi-sheet Excel, and text-based PDFs**: Upload single/multiple CSVs, `.xlsx` workbooks, or text-based `.pdf` files. PDF tables go through a preview step (page number, first 10 rows, include/exclude checkbox, header toggle, cross-page merge detection) before loading. Scanned and password-protected PDFs are rejected clearly without OCR.
- **Works even when AI is unavailable**: Simple analytical questions (row count, column count, column names/types, distinct values, null counts, min/max/sum/average, top N values) are answered deterministically with **no AI call** (`Answered without AI`). Successful AI answers are cached by question, schema, and glossary.
- **Learning business glossary**: Detects vague terms before generating SQL, asks quick clarification questions, and saves definitions per dataset.
- **Defense-in-depth read-only SQL safety gate**: Prompt-injection check, `sqlglot` AST validation, schema identifier check, SQLite `mode=ro`, `PRAGMA query_only=ON`, authorizer, row cap, and 5-second timeout.
- **Neat, trustworthy answers**: Plain-English explanation first, auto-selected chart, formatted table (right-aligned numbers, currency & thousands formatting, sticky headers, humanized column names), **Copy** & **Download CSV** / **PDF**, collapsible **View SQL**, confidence badge, and **Correct / Wrong** feedback.

### Study Corner (`/study`)
- **PDF, PPTX, DOCX, TXT, and MD support**: Extracts text with page numbers (PDF), slide numbers (PPTX), or section headings (DOCX/TXT/MD).
- **Two modes with on-demand tabs**:
  - **Study mode**: Summary, Important points, Key terms (editable per-document glossary), and Revision questions (2-mark, 5-mark, 10-mark with model answers).
  - **Work mode**: Executive summary, Key decisions, Action items (owner & deadline only if stated), and Risks & open questions.
- **Grounded citations**: Every item carries source references and a verbatim snippet verified deterministically against the extracted text. Click any source chip to inspect the exact passage. Export as Markdown or print to PDF.
- **Document limits**: Scanned/image-only PDFs are not supported (no OCR). Long documents are capped at `STUDY_MAX_PAGES` (default 80 pages) or `STUDY_MAX_CHARS` (default 120,000 characters) and clearly labeled if truncated.

### Gemini-Only Reliability & Privacy
- **Gemini model chain**: `GEMINI_MODEL` → `GEMINI_FALLBACK_MODEL` → optional `GEMINI_FALLBACK_MODEL_2`, with per-model quota tracking, startup validation, hard timeouts, exponential backoff + jitter, circuit breaker with automatic recovery, brief RPM request queuing, and `GET /api/v1/providers/status`.
- **Daily cap accuracy**: Only successful AI model calls count toward `DAILY_CALL_CAP`.
- **Free-tier privacy notice**: Gemini free-tier prompts may be used by Google to improve its models. **Do not upload sensitive, confidential, or personal data to the public demo.**

---

## Architecture

```mermaid
flowchart LR
  UI["Next.js 15 + Tailwind + Recharts\n(Data Assistant + Study Corner)"] --> API["FastAPI (/api/v1)"]
  API --> Meta["Metadata SQLite\n(users, glossary, study_documents, cache, metrics)"]
  API --> DB["Isolated Dataset SQLite\n(mode=ro + authorizer + timeout)"]
  API --> Router["Gemini RoutedLLMProvider\n(Primary → Fallback → Fallback 2 + Circuit Breaker)"]
```

See [docs/architecture.md](docs/architecture.md) and [docs/AUDIT.md](docs/AUDIT.md) for detailed component notes and audit status.

---

## Quick Start (Local)

### Prerequisites
- Python 3.11+
- Node.js 20+
- Optional: Free Gemini API key from [Google AI Studio](https://aistudio.google.com/) (required for live AI generation; simple data questions, schema browsing, safety checks, and tests run without a key).

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY, GEMINI_MODEL, GEMINI_FALLBACK_MODEL, and a random SESSION_SECRET
```

### 2. Start the Backend
```bash
python -m venv backend/.venv
# Windows PowerShell:
backend\.venv\Scripts\pip install -r backend\requirements.txt
backend\.venv\Scripts\uvicorn app.main:app --app-dir backend --reload --port 8000
# macOS / Linux:
# backend/.venv/bin/pip install -r backend/requirements.txt
# backend/.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 3. Start the Frontend
```bash
npm --prefix frontend install
npm --prefix frontend run dev
```
Open `http://localhost:3000` and click **Try sample data** or **Open Study Corner**.

### 4. Docker Compose
```bash
docker compose up --build
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | *(placeholder)* | Google AI Studio API key |
| `GEMINI_MODEL` | *(placeholder)* | Primary Gemini model ID from Google AI Studio |
| `GEMINI_FALLBACK_MODEL` | *(placeholder)* | Secondary Gemini model ID (independent free-tier quota) |
| `GEMINI_FALLBACK_MODEL_2` | *(empty)* | Optional third Gemini model ID |
| `GEMINI_MAX_RETRIES` | `3` | Retry count with backoff + jitter on 429/5xx |
| `GEMINI_TIMEOUT_SECONDS` | `30` | Hard timeout per Gemini request |
| `LLM_STARTUP_CHECK` | `true` | Ping configured models on startup |
| `LLM_CIRCUIT_FAILURE_THRESHOLD` | `2` | Failures before tripping model circuit breaker |
| `LLM_CIRCUIT_COOLDOWN_SECONDS` | `60` | Cool-down period before automatic recovery |
| `LLM_QUEUE_MAX_WAIT_SECONDS` | `20` | Max wait in seconds when per-minute limit is hit |
| `SESSION_SECRET` / `AUTH_SECRET` | *(placeholder)* | Signs HTTP-only cookies (non-dev startup refuses placeholders) |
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

---

## Evaluation & Results

Run the dry-mode harness (no API key required — validates gold SQL and adversarial safety blocks):
```bash
python eval/run_eval.py --dry
```

Run live evaluation (requires `GEMINI_API_KEY` and `GEMINI_MODEL`):
```bash
python eval/run_eval.py --mode both
```

| Mode | Accuracy | Avg Latency (ms) | Avg LLM Calls |
|---|---|---|---|
| baseline | *run `python eval/run_eval.py` to generate* | — | — |
| full | *run `python eval/run_eval.py` to generate* | — | — |

---

## Decision Log

| Decision | Rationale |
|---|---|
| **Gemini-only model chain** | Removes unused third-party adapters and routes across distinct Gemini model IDs configured via env vars, each with independent free-tier quotas and circuit breakers. |
| **Template-based `Answered without AI`** | Keeps common schema and summary questions working instantaneously even with no API key configured or when Gemini is rate-limited. |
| **Preview step before loading PDF tables** | PDF table extraction can misalign cells; requiring user confirmation prevents bad schemas from entering SQLite. |
| **Deterministic citation verification in Study Corner** | Verifies every cited snippet against the extracted text of the cited page/slide/section before showing it to the user. |
| **Honest limits for Study Corner** | Scanned PDFs (no OCR) and oversized documents (80 pages / 120k chars) are detected and surfaced clearly. |
