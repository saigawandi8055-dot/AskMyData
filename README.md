# AskMyData

![Backend Tests](https://img.shields.io/badge/backend-pytest%2071%20passed-16A34A?style=flat-square)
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

Edit the root `.env` for local settings. `.env.example` is only the clean template used to create it; `backend/.env` files are no longer used.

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
