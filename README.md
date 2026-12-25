# AskMyData

![Backend Tests](https://img.shields.io/badge/backend-pytest%2054%20passed-16A34A?style=flat-square)
![Frontend](https://img.shields.io/badge/frontend-Next.js%2015-4338CA?style=flat-square)
![SQL Safety](https://img.shields.io/badge/safety-read--only%20AST%20gate-1E3A8A?style=flat-square)
![License](https://img.shields.io/badge/status-active%20development-5B21B6?style=flat-square)

> **Upload a spreadsheet, ask questions in plain English, and get verified answers — AskMyData asks back when a term is unclear.**

AskMyData lets anyone explore CSV or multi-sheet Excel files without writing SQL. Every query passes through a multi-layer read-only safety gate, runs against an isolated SQLite database, renders a neat table and auto-selected chart, and explains its work clearly. When a question uses a vague business term (like *"best customer"* or *"high value order"*), AskMyData offers tappable options, saves your choice to a **per-dataset business glossary**, and reuses it automatically.

---

## Key Features

- **Multi-file & multi-sheet upload**: Single CSV, multiple CSVs, or multi-sheet `.xlsx` workbooks with automatic column cleaning, type/date inference, and PK/FK relationship detection.
- **Learning business glossary**: Detects vague terms before generating SQL, asks quick clarification questions, saves your definition per dataset, and includes a full CRUD Glossary page.
- **Defense-in-depth read-only SQL safety gate**: Prompt-injection check, `sqlglot` AST validation, schema identifier verification, SQLite `mode=ro`, `PRAGMA query_only=ON`, authorizer, row cap, and 5-second progress-handler timeout.
- **Neat, trustworthy answers**: Plain-English explanation first, auto-selected bar/line/pie chart, formatted table (right-aligned numbers, currency & thousands formatting, sticky headers, readable column names), **Copy** and **Download CSV** / **PDF** exports, collapsible **View SQL**, confidence badge, and **Correct / Wrong** feedback buttons.
- **Multi-provider LLM fallback**: Primary `GEMINI_MODEL` → `GEMINI_FALLBACK_MODEL` → optional `OPENROUTER_MODEL` (strictly enforced `:free` suffix so paid models can never be called accidentally).
- **Optional accounts & privacy**: Guest mode works immediately (24-hour automatic TTL cleanup). Optional email/password accounts (or Google Sign-In when configured) persist datasets, plus a dedicated `/account` page with **Delete my data** and **Delete account**.
- **Study Corner *(Coming soon)***: Planned document study assistant for notes, slides, and syllabi with source page citations. Currently marked *Coming soon* in the UI until document extraction dependencies and tests are built.
- **Royal UI with dark mode**: Plus Jakarta Sans typography, lavender/indigo/royal-purple design tokens, accessible focus rings, responsive down to 360px, and `prefers-reduced-motion` support.

---

## Architecture

```mermaid
flowchart LR
  UI["Next.js 15 + Tailwind + Recharts\n(Royal theme + Dark mode)"] --> API["FastAPI (/api/v1)"]
  API --> Meta["Metadata SQLite\n(users, glossary, history, cache, metrics)"]
  API --> DB["Isolated Dataset SQLite\n(mode=ro + authorizer + timeout)"]
  API --> Router["RoutedLLMProvider\n(Gemini → Gemini Fallback → OpenRouter :free)"]
```

See [docs/architecture.md](docs/architecture.md) and [docs/AUDIT.md](docs/AUDIT.md) for detailed component notes and audit status.

---

## Quick Start (Local)

### Prerequisites
- Python 3.11+
- Node.js 20+
- Optional: Free Gemini API key from [Google AI Studio](https://aistudio.google.com/) (required for live plain-English → SQL generation; schema browsing, safety checks, and tests run without a key).

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env and add GEMINI_API_KEY and a random SECRET_KEY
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
Open `http://localhost:3000` and click **Try sample data**.

### 4. Docker Compose
```bash
docker compose up --build
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | Primary provider (`gemini` or `groq`) |
| `GEMINI_API_KEY` | *(empty)* | Google AI Studio free-tier API key |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Primary Gemini model |
| `GEMINI_FALLBACK_MODEL` | `gemini-2.0-flash` | Fallback Gemini model on 429/5xx |
| `GEMINI_MAX_RETRIES` | `3` | Retry count with exponential backoff |
| `OPENROUTER_API_KEY` | *(empty)* | Optional third fallback API key |
| `OPENROUTER_MODEL` | `meta-llama/llama-3.3-70b-instruct:free` | Must end with `:free` (paid IDs rejected) |
| `GROQ_API_KEY` | *(empty)* | Optional Groq key when `LLM_PROVIDER=groq` |
| `SECRET_KEY` | *(random if unset)* | Signs HTTP-only session cookies (set persistently in prod) |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed frontend origins |
| `DATA_DIR` | `./data` | Local directory for metadata and dataset SQLite files |
| `MAX_UPLOAD_SIZE_MB` | `10` | Per-file upload limit |
| `MAX_UPLOAD_ROWS` | `100000` | Per-table row limit |
| `DATASET_TTL_HOURS` | `24` | Auto-expiry for guest datasets |
| `SQL_MAX_ROWS` | `500` | Maximum rows returned per query |
| `SQL_TIMEOUT_SECONDS` | `5` | Progress-handler execution timeout |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `30` | Per-session RPM limit |
| `DAILY_LLM_CALL_CAP_PER_SESSION` | `100` | Per-session daily LLM quota cap |
| `AUTH_ENABLED` | `true` | Enable optional user accounts |
| `GOOGLE_CLIENT_ID` | *(empty)* | Optional Google OAuth client ID |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Backend API base URL for frontend |

---

## Evaluation & Results

Run the dry-mode harness (no API key required — validates gold SQL and adversarial safety blocks):
```bash
python eval/run_eval.py --dry
```

Run live evaluation (requires `GEMINI_API_KEY` or `OPENROUTER_API_KEY`):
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
| **Isolated SQLite per dataset** | Keeps user uploads strictly separated, enables instant `mode=ro` URI enforcement, and makes guest TTL deletion trivial (`unlink`). |
| **`sqlglot` AST + SQLite authorizer** | Regex-only filters are easy to bypass. Combining AST parsing, schema identifier validation, read-only connections, and progress-handler timeouts gives defense in depth. |
| **Strict `:free` guard on OpenRouter** | Prevents accidental paid API charges when using free-tier fallback models. |
| **Additive SQLite migrations on startup** | Existing `app_metadata.sqlite` files upgrade cleanly via `PRAGMA table_info` + `ALTER TABLE` without wiping user data. |
| **Honest *Coming soon* badge for Study Corner** | Avoids fake placeholders or implied functionality until document parsers (`pypdf`, `python-pptx`, `python-docx`), citation checks, and tests are implemented. |
| **Client-side table formatting & TSV Copy** | Keeps API responses raw and typed for charts/CSV exports while making displayed numbers human-readable (right-aligned, thousands, currency). |

---

## Free-Tier Deployment Notes

- **Backend (Render)**: Web Service pointing to `backend/` (Dockerfile or `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Set `GEMINI_API_KEY`, `SECRET_KEY`, and `CORS_ORIGINS=https://<your-vercel-app>.vercel.app`. Free instances spin down after ~15 min of inactivity (30–60s cold start) and use ephemeral disk.
- **Frontend (Vercel)**: Import repo with Root Directory `frontend`. Set `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com/api/v1`.
