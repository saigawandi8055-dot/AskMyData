# AskMyData

> **Ask your data. It asks back when it's unsure.**

Upload one or more CSV/XLSX files (or load the built-in 4-table sample retail dataset) and ask questions in plain English. AskMyData validates every generated SQL query through a multi-layer read-only safety gate, executes it against an isolated SQLite database, selects an appropriate chart deterministically, and returns a plain-English explanation.

When a question contains a vague business term (like *"best customer"* or *"high value order"*), AskMyData **does not guess**: it offers 2–4 concrete, schema-grounded options, saves your choice to a **per-dataset business glossary**, and applies it automatically in all future questions.

---

## Architecture

See [docs/architecture.md](docs/architecture.md) and [docs/decisions.md](docs/decisions.md) for full Mermaid diagrams and technical rationale.

```mermaid
flowchart LR
  UI["Next.js 15 + Tailwind + Recharts"] --> API["FastAPI (/api/v1)"]
  API --> Meta["Metadata SQLite\n(glossary, verified queries, cache, metrics)"]
  API --> DB["Isolated Dataset SQLite\n(mode=ro + authorizer)"]
  API --> LLM["LLMProvider\n(Gemini / Groq)"]
```

## Key Features
- **Multi-table ingestion**: Single CSV, multiple CSVs, or multi-sheet `.xlsx` workbooks; automatic `snake_case`, deduplication, type/date inference, PK/FK relationship detection with user confirmation.
- **Learning business glossary**: Ambiguity check before SQL generation, tappable clarification cards, automatic glossary persistence and CRUD UI.
- **Verified queries (few-shot learning)**: Thumbs-up stores verified question–SQL pairs retrieved via TF-IDF similarity; thumbs-down logs notes to an eval review queue.
- **Defense-in-depth SQL safety**: Pre-LLM injection check, `sqlglot` AST validation, schema identifier check, SQLite `mode=ro` + `set_authorizer` + row cap + 5s progress-handler timeout.
- **Self-repair loop**: Up to 2 automatic LLM repair attempts on execution/identifier errors.
- **Deterministic charts & exports**: Bar / line / pie / table selection, sanity warnings, CSV download, HTML report, and one-page PDF report.
- **Caching, quotas & observability**: Question+schema+glossary caching, per-session daily LLM call cap, request IDs in structured JSON logs, `/api/v1/metrics`, and an in-app stats page.
- **Optional accounts**: Guest mode works immediately (24h auto-expiry TTL); optional email/password (or Google) sign-in persists datasets and glossaries.

---

## Quick Start (Local)

### Prerequisites
- Python 3.11+
- Node.js 20+ (tested on v26)
- Free Gemini API key from [Google AI Studio](https://aistudio.google.com/) *(optional to explore schema/UI/safety tests; required for live NL→SQL generation)*

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env and add GEMINI_API_KEY and a random SECRET_KEY
```

### 2. Run Backend
```bash
python -m venv backend/.venv
# Windows:
backend/.venv/Scripts/pip install -r backend/requirements.txt
backend/.venv/Scripts/uvicorn app.main:app --app-dir backend --reload --port 8000
# macOS/Linux:
# backend/.venv/bin/pip install -r backend/requirements.txt
# backend/.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000
```
OpenAPI docs: `http://localhost:8000/docs`

### 3. Run Frontend
```bash
npm --prefix frontend install
npm --prefix frontend run dev
```
Open `http://localhost:3000` and click **Try sample retail data**.

### 4. One-Command Docker Compose
```bash
docker compose up --build
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` or `groq` |
| `GEMINI_API_KEY` | *(empty)* | Gemini free-tier API key |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model name |
| `GEMINI_MAX_RETRIES` | `3` | Retry count with backoff on 429/5xx |
| `GROQ_API_KEY` | *(empty)* | Optional Groq key when `LLM_PROVIDER=groq` |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model name |
| `SECRET_KEY` | *(random if unset)* | Signs session cookies (set persistently in prod) |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allowed frontend origins |
| `DATA_DIR` | `./data` | Storage directory for metadata & dataset SQLite files |
| `MAX_UPLOAD_SIZE_MB` | `10` | Per-file upload limit |
| `MAX_UPLOAD_ROWS` | `100000` | Per-table row limit |
| `DATASET_TTL_HOURS` | `24` | Auto-expiry for guest datasets |
| `SQL_MAX_ROWS` | `500` | Max rows returned per query |
| `SQL_TIMEOUT_SECONDS` | `5` | Progress-handler execution timeout |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `30` | Per-session RPM limit |
| `DAILY_LLM_CALL_CAP_PER_SESSION` | `100` | Per-session daily LLM quota cap |
| `AUTH_ENABLED` | `true` | Enable optional user accounts |
| `GOOGLE_CLIENT_ID` | *(empty)* | Optional Google OAuth client ID |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Backend API base URL for frontend |

---

## Evaluation

Run the dry-mode harness (no API key required — validates gold SQL, adversarial safety gate, and harness):
```bash
python eval/run_eval.py --dry
```

Live evaluation (requires `GEMINI_API_KEY` or `GROQ_API_KEY`):
```bash
python eval/run_eval.py --mode both
```

### Live Accuracy Results
| Mode | Accuracy | Avg Latency (ms) | Avg LLM Calls |
|---|---|---|---|
| baseline | *run `python eval/run_eval.py` to generate* | — | — |
| full | *run `python eval/run_eval.py` to generate* | — | — |

Dry-mode safety & gold-SQL verification results are saved to `eval/results/dry_run_latest.md`.

---

## Security Notes
- No hardcoded secrets; `.env.example` only.
- Strict CORS limited to `CORS_ORIGINS`.
- File uploads validated by extension, size, null-byte sniffing (CSV), and ZIP magic bytes (XLSX).
- SQL safety gate enforces a single read-only SELECT (CTEs allowed), blocks comments/DDL/DML/PRAGMA/ATTACH/`sqlite_master`/`load_extension`, validates all identifiers against the real schema, and executes via `mode=ro` URI + `PRAGMA query_only=ON` + SQLite `set_authorizer` + 5s timeout + row cap.
- Prompt-injection boundaries wrap untrusted user questions, schema context, and sample values.
- Per-session dataset isolation via HTTP-only signed cookies.
- Centralized exception handlers never expose raw stack traces.
- Automatic background TTL cleanup for guest datasets.

## Known Limitations
- SQLite SQL dialect only (no PostgreSQL-specific functions).
- Ephemeral local disk storage on free-tier hosts (Render free instances reset disk on restart/redeploy and spin down after ~15 min of inactivity, causing 30–60s cold starts).
- Gemini free-tier rate limits apply; 429 errors back off and return a friendly message.
- Live LLM accuracy evaluation has not yet been run without an API key.

## Free-Tier Deployment Guide
- **Backend (Render)**: Create a Web Service pointing to `backend/` (Dockerfile or Python runtime `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Set `GEMINI_API_KEY`, `SECRET_KEY`, and `CORS_ORIGINS=https://<your-vercel-app>.vercel.app`. Expect ~30–60s cold start after inactivity.
- **Frontend (Vercel)**: Import repo with Root Directory `frontend`. Set `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com/api/v1`.
