# Developer guide

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

These instructions are for developers who want to run or contribute to the source code **on their own computer**. They are not required for using the deployed application.

## Installation and local development

### Prerequisites

- Git
- Python **3.12** (matches CI and Docker)
- Node.js **22** and npm (matches CI)
- Optional: Google AI Studio key with eligible Gemini models for full AI generation.

The deterministic data tools, file extraction and source-based fallback can be exercised without a key.

### Windows PowerShell

Run from the directory where you want to clone the project:

```powershell
git clone https://github.com/saigawandi8055-dot/AskMyData.git
cd AskMyData
Copy-Item .env.example .env
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm --prefix frontend ci
```

If you are updating an existing project, **keep your existing private .env instead of overwriting it.** Edit the root environment file locally. Configure the model only if you want AI:

```powershell
notepad .env
.\backend\.venv\Scripts\python.exe scripts\check_gemini.py --list-models
.\backend\.venv\Scripts\python.exe scripts\check_gemini.py
```

Start the backend in one terminal:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In a separate terminal at the repository root:

```powershell
cd frontend
npm run dev
```

### Linux / macOS

```bash
git clone https://github.com/saigawandi8055-dot/AskMyData.git
cd AskMyData
cp .env.example .env
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
# First terminal (from the root):
cd backend
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
# Second terminal (from the root):
cd frontend
npm run dev
```

Local development addresses (available only while your own servers are running):

- Frontend: `http://localhost:3000`
- OpenAPI documentation: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`

### Docker Compose

After preparing the root `.env` if desired:

```bash
docker compose up --build
```

The Compose configuration launches backend and frontend containers locally and uses a named data volume. The standalone production Dockerfile uses the architecture described in the [deployment guide](DEPLOYMENT.md).

## Configuration reference

The root [`.env.example`](../.env.example) is the canonical local template. Defaults below are **template values**, not claims about production settings. The root `.env` takes precedence over legacy `backend/.env`; exported process variables can override file values.

### AI and budget configuration

| Variable | Template value | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Empty | Private backend credential; optional for non-AI mode. |
| `GEMINI_MODEL` | Empty | Primary model ID. |
| `GEMINI_FALLBACK_MODEL`, `GEMINI_FALLBACK_MODEL_2` | Empty | Optional fallback IDs. |
| `GEMINI_MAX_RETRIES` | 1 | Configured retry limit; routed calls also have an operation budget. |
| `GEMINI_TIMEOUT_SECONDS` | 18 | Configured request timeout. |
| `LLM_STARTUP_CHECK` | false | Optional model check during startup. |
| `LLM_AUTO_RECOVERY` | true | Bounded background recovery. |
| `LLM_CIRCUIT_FAILURE_THRESHOLD` | 2 | Failures before cooldown. |
| `LLM_CIRCUIT_COOLDOWN_SECONDS` | 60 | Cooldown interval. |
| `LLM_QUEUE_MAX_WAIT_SECONDS` | 0 | Maximum queue wait. |
| `LLM_RPM_PER_MODEL` | 15 | Local per-model rate budget. |
| `LLM_DAILY_QUOTA_PER_MODEL` | 100 | Local per-model daily budget. |
| `LLM_PROMPT_MAX_CHARS` | 12000 | Prompt size budget setting. |
| `DAILY_LLM_CALL_CAP_PER_SESSION` / `DAILY_CALL_CAP` | 100 / 100 | Per-session AI cap; positive `DAILY_CALL_CAP` overrides the other variable. |
| `DEMO_MODE` | false | Labeled sample-only example queries. |

### Storage, query and account configuration

| Variable | Template value | Purpose |
|---|---|---|
| `APP_ENV`, `APP_BASE_URL` | development, http://localhost:3000 | Runtime environment and application origin. |
| `SESSION_SECRET`, `AUTH_SECRET`, `SECRET_KEY` | Empty / placeholder | Cookie signing credentials; set a strong random secret for production. |
| `SESSION_COOKIE_NAME`, `SESSION_COOKIE_SECURE`, `SESSION_COOKIE_SAMESITE` | askmydata_session / false / lax | Session cookie settings; use secure cookies over production HTTPS. |
| `CORS_ORIGINS` | localhost and 127.0.0.1 port 3000 | Allowed frontend origins. |
| `AUTH_ENABLED`, `AUTH_RATE_LIMIT_RPM` | true / 15 | Account routes and request limit. |
| `GOOGLE_CLIENT_ID`, `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | Empty | Optional OAuth configuration. |
| `DATA_DIR` | ./data | SQLite data directory. |
| `MAX_UPLOAD_SIZE_MB`, `MAX_UPLOAD_ROWS`, `MAX_UPLOAD_FILES` | 10 / 100000 / 10 | Data Assistant upload limits. |
| `STUDY_MAX_UPLOAD_SIZE_MB` | 15 | Study upload limit. |
| `STUDY_MAX_PAGES`, `STUDY_MAX_CHARS` | 80 / 120000 | Maximum retained document sections/text. |
| `DATASET_TTL_HOURS`, `CLEANUP_INTERVAL_MINUTES` | 24 / 15 | Expiry and periodic cleanup. |
| `SQL_MAX_ROWS`, `SQL_TIMEOUT_SECONDS` | 500 / 5 | Result cap and query time limit. |
| `SQL_PROGRESS_HANDLER_STEPS` | 10000 | SQLite progress callback interval. |
| `SQL_MAX_REPAIR_ATTEMPTS`, `AMBIGUITY_MAX_RETRIES` | 2 / 2 | Bounded query repair and clarification retries. |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | 30 | Application request rate limit. |
| `NEXT_PUBLIC_API_URL` | http://localhost:8000/api/v1 | Frontend API base. |

### Gemini troubleshooting

Get a key at [Google AI Studio](https://aistudio.google.com/api-keys). Use the diagnostic's `--list-models` option to discover accessible model IDs and confirm that the specific models are eligible for free usage in AI Studio. Model listing alone does not guarantee free-tier quota or successful generation. See [provider pricing](https://ai.google.dev/gemini-api/docs/pricing) before enabling billing.

- **Invalid key:** verify the key and its project. Replace it only if invalid/revoked. Never paste it into an issue, README or chat.
- **HTTP 429:** quota or rate limit; respect cooldowns. **HTTP 503/timeout:** temporary unavailability; a healthy fallback can still serve requests.
- **AI not verified:** a model is configured, but no successful check has been recorded. Reconnect or enable startup checks if appropriate.
- **Wrong key loaded on Windows:** in the terminal that starts the backend, `Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue` removes a stale process override; it does not delete the root file. Restart after editing the file. If both root and legacy env files exist, consolidate privately.
- **Large document truncated:** increase `STUDY_MAX_PAGES` or `STUDY_MAX_CHARS` only within the host's capacity, then re-upload it. Larger extraction limits still do not guarantee full-document model coverage.
- **Partial practice set:** only valid source-supported questions are retained; choose a richer document or a focused topic and try again when quota permits.

Run the redacted configuration audit from the root:

```powershell
.\backend\.venv\Scripts\python.exe scripts\audit_ai_config.py
```

The audit checks environment-file paths, process overrides, ignore rules and recognizable key patterns in reachable Git history. It cannot prove no credential was ever exposed. Revoke leaked credentials at the provider immediately.
## Repository structure

```text
AskMyData/
├── backend/
│   ├── app/
│   │   ├── api/           # Dataset, query, study, practice, auth, system routes
│   │   ├── db/            # Application metadata and SQLite infrastructure
│   │   ├── llm/           # Gemini provider, routing, time budgets
│   │   ├── models/        # Validated request and response schemas
│   │   ├── services/      # Ingestion, SQL safety, tutoring, retrieval, practice
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/app/           # Home, workspace, glossary, history, study, practice
│   ├── src/components/    # Charts, answers, schema explorer, practice results
│   ├── src/hooks/
│   ├── src/lib/           # API client, formatting, types, local practice logic
│   └── src/__tests__/
├── eval/                  # Gold SQL, adversarial input, tutor test fixtures
├── scripts/               # Gemini diagnostics, configuration audit, smoke test
├── docs/                  # Architecture, design trade-offs and practice guide
├── .github/workflows/     # Automated backend and frontend CI
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── deploy.sh
└── render.yaml
```
