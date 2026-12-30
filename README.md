# AskMyData

**AI-powered data analysis, document tutoring and active revision, with answers you can inspect.**

AskMyData is a full-stack application that helps users understand spreadsheets, business datasets and study materials in natural language. It combines a clarification-first Text-to-SQL engine, a source-grounded Study Corner and a Practice Centre with progress analytics. Instead of making users learn SQL or manually turn lengthy notes into practice tests, it gives them a conversational workspace with inspectable results.

[**Live application**](https://askmydata-app.vercel.app/) · [Study Corner](https://askmydata-app.vercel.app/study) · [Practice Centre](https://askmydata-app.vercel.app/study/practice) · [API health](https://askmydata-sai.onrender.com/api/v1/health) · [Architecture](docs/architecture.md) · [Technical audit](docs/AUDIT.md)

[![CI](https://github.com/saigawandi8055-dot/AskMyData/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/saigawandi8055-dot/AskMyData/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Next.js 15](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs)
![TypeScript](https://img.shields.io/badge/TypeScript-frontend-3178C6?logo=typescript&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-read--only%20queries-003B57?logo=sqlite&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Gemini-6750A4)

> **Portfolio project by Sai Gawandi, TY BCA.** The public demo is hosted on free infrastructure. The first request after inactivity may take time while the backend wakes. AI generation depends on available model quota and connectivity; non-AI functions remain useful.

## Contents

- [Problem and approach](#problem-and-approach)
- [Try it in a few minutes](#try-it-in-a-few-minutes)
- [Data Assistant](#1-data-assistant)
- [Study Corner](#2-study-corner)
- [Practice Centre](#3-practice-centre)
- [Reliability and user experience](#reliability-and-user-experience)
- [System architecture](#system-architecture)
- [Technology stack](#technology-stack)
- [Security, privacy and trust](#security-privacy-and-trust)
- [Installation and local development](#installation-and-local-development)
- [Configuration reference](#configuration-reference)
- [API reference](#api-reference)
- [Evaluation and quality assurance](#evaluation-and-quality-assurance)
- [Deployment](#deployment)
- [Repository structure](#repository-structure)
- [Known limitations and roadmap](#known-limitations-and-roadmap)

## Problem and approach

Traditional BI tools require familiarity with spreadsheets, query languages and data models. Generic AI chatbots can give confident answers while silently choosing the wrong definition of a business term, and simple document chatbots often return excerpts without helping students understand, practise and improve.

AskMyData addresses these problems through three connected workflows:

| Module | Problem addressed | Approach |
|---|---|---|
| Data & Business Assistant | Users have data but don't know how to query it reliably. | Schema-aware SQL generation, reusable clarification glossary, read-only execution and visual results. |
| Study Corner | Students have long notes but need understandable explanations, exam preparation and traceable sources. | Document extraction, local passage retrieval, structured study/work outputs and conversational tutoring. |
| Practice Centre | Reading answers is passive; learners need to identify and revisit mistakes. | Source-supported MCQs, instant explanations, topic-level progress and mistakes-only retakes. |

### What makes the project different?

1. **Clarification before execution.** Ambiguous business terms are resolved by asking the user, rather than silently guessing. The chosen definition is stored per dataset and reused. This is a persistent semantic glossary, not model fine-tuning.
2. **Numerical answers come from the database.** The model proposes SQL; SQLite computes the results only after validation. Users can inspect the actual query, assumptions, rows and chart.
3. **Study-to-practice feedback loop.** Learners can move from reading their material to testing their understanding, inspecting the supporting passage and revising weak topics.
4. **Graceful degradation.** Deterministic analysis, cached results and source-excerpt/recall modes provide useful functionality when the cloud model is unavailable.
5. **Evidence over claims.** A reproducible SQL evaluation harness, adversarial cases, automated tests and a tutor evaluation runner distinguish tested behavior from unmeasured AI quality.

## Try it in a few minutes

### Demo A: data analysis and a learning glossary

1. Open the [live application](https://askmydata-app.vercel.app/) and choose the sample retail dataset.
2. Ask **"Show the top 5 cities by number of orders."** Inspect the resulting table, chart and SQL.
3. Ask **"Who is my best customer?"** If clarification is needed, pick a definition such as revenue or number of orders from the offered options.
4. Open the glossary to see the saved business definition. Ask a related question to see the definition reused.
5. Explore the schema, relationships, quality panel, query history and export options. The sample is synthetic, not real customer data.

### Demo B: a source-grounded study session

1. Open [Study Corner](https://askmydata-app.vercel.app/study), upload a text-based PDF or paste non-sensitive notes.
2. Select Summary, Slide-by-Slide Key Points, Key Terms or Revision Questions.
3. Ask a follow-up such as **"Explain this in simpler words with one example."** Inspect the source references and passages where available.
4. Switch to Work mode to extract decisions, actions and risks from a document.

### Demo C: practise, review and improve

1. From Study Corner, open **Practice Centre** and select the uploaded material.
2. Choose 5 or 10 questions; optionally enter a focus topic and select a difficulty.
3. Answer the questions, check the explanations and inspect the supporting excerpts.
4. Finish the set to see **Your progress**, the attempt accuracy chart, topics revised and topic-level results.
5. Retry only mistakes or retake the full set. These retakes and scoring require no new model requests.

## 1. Data Assistant

**Route:** `/workspace/[id]`

### Data ingestion and exploration

- Single or multiple CSV files, multi-sheet Excel workbooks (`.xlsx`) and text-based PDF tables.
- File validation, normalized and deduplicated column names, type inference, missing-value profiling and sample values.
- PDF table preview before import: page reference, sample rows, include/exclude selection, header adjustment and cross-page merge detection. Image-only/scanned or encrypted documents are not supported by this text-extraction workflow.
- Built-in synthetic retail dataset with customers, products, orders and order items for a reproducible demo without uploading private data.
- Per-dataset SQLite storage and relational schema discovery.
- Searchable and collapsible table explorer, field metadata and read-only preview of table rows.
- Suggested relationships from matching names and sampled key overlap. The interface separates overlap from heuristic confidence and lets the user review the relationship rather than presenting every inferred join as manually confirmed.
- Data quality summary with missing data, duplicates and other profiling information. It does not automatically repair the original file.

### Natural-language query pipeline

The assistant supports simple aggregations and more complex SQL questions grounded in the uploaded schema. The query path checks existing cached answers and deterministic templates before using the model.

- Simple operations such as counts, schema questions, distinct values, null counts, min/max/sum/average, top values, simple grouping and exact-value filtering can work without an API key when supported.
- Rule-based and AI-assisted ambiguity detection presents schema-grounded clarification choices.
- Saved glossary definitions can be viewed, edited and deleted per dataset.
- Relevant previously user-verified queries can be retrieved as examples for SQL generation. Feedback is not a guarantee that a SQL statement is semantically correct.
- Structured model outputs, real-schema identifier checks and bounded repair attempts for recoverable query errors.
- One read-only query at a time, with an execution row cap and timeout.
- Explicit unsuccessful, unsupported and unanswerable responses rather than invented data.
- Contextual follow-ups via **Ask about this result** use bounded previous-query context from the same owned dataset. Such follow-ups require a working model.

### Analysis and presentation

- Direct answer, expandable insights, suggested follow-up questions, assumptions and SQL evidence.
- Deterministic chart recommendations, with appropriate column, horizontal bar, line and donut alternatives; metric selection avoids mixing unlike scales.
- Chronological ordering for recognized dates, preserved missing values and visible row limits.
- Searchable, sortable and paginated returned rows; copy and data/report export (CSV, HTML or PDF through the export API).
- Query history, restoration of recent completed results, glossary management and correct/wrong feedback.
- Stats page with operational metrics. SQL execution time is separate from end-to-end response latency.
- Confidence and safety indicators describe the system's checks, not calibrated accuracy or independent factual verification.

## 2. Study Corner

**Route:** `/study`

Designed for students who need understandable explanations, and for users who want to extract useful information from work documents.

### Supported inputs and preparation

| Format | Extraction |
|---|---|
| PDF | Text with stable page references (no embedded-image OCR). |
| PowerPoint (`.pptx`) | Slide text with slide references. |
| Word (`.docx`) | Text and section references. |
| Plain text / Markdown | Text sections. |
| Pasted notes or syllabus | Text input without a file. |
| Supported chat image attachment | Gemini-based image explanation when a capable configured model is available. |

Uploaded text is cleaned and stored with source references. Local BM25 ranking selects relevant overlapping passages under a context budget, without a paid embedding service or external vector database. Broad document analysis may sample passages; focused queries retrieve relevant sections. The interface reports extraction truncation and sampled coverage.

### Study mode

| Tool | What it provides |
|---|---|
| Summary | Organized overview of major concepts and relationships. |
| Slide-by-Slide Key Points | Important points from selected sections with source references. |
| Key Terms | Definitions and a per-document glossary. |
| Revision Questions | 2-, 5- and 10-mark exam-style questions with model answers when AI is working. |
| Conversational tutor | Follow-ups, simpler or more detailed explanations, examples and context-aware questions. |
| Sources | Inspect the extracted passage linked to an answer where available. |

The tutor uses structured JSON for study tools and Markdown for conversational answers. Rich rendering supports headings, lists, tables, mathematical notation and supported diagram syntax. Tutor instructions aim for clear educational explanations, not just copied slide titles; the quality of actual explanations remains model-dependent. Added general explanations should be distinguished from cited document content.

**Revision generation recovery:** incomplete or malformed individual questions are filtered. An empty AI revision result can trigger one bounded recovery attempt, and unsupported empty results are not cached as successful question sets. Broad requests for important questions in chat can use the structured revision path. With no working model, Basic mode can surface an existing question bank and excerpts, but it does not fabricate model answers.

### Work mode

- Executive summary of the material.
- Key decisions and supporting references.
- Action items, with owners/deadlines only when stated.
- Risks and open questions.

### Study tools and usability

- Recent files, document switching and owned document access.
- Focus a response on a topic or section; inspect sources alongside the answer.
- Follow-up and regeneration controls, Markdown copy/export and print/PDF.
- Existing successful analyses can be reused to save AI calls. Basic outputs do not permanently block regeneration when AI is restored.
- Stop cancels waiting in the browser, not necessarily upstream model processing.

## 3. Practice Centre

**Route:** `/study/practice` | [Implementation and storage details](docs/PRACTICE_CENTRE.md)

An active-learning module that turns existing study documents into practice and revision, instead of simply providing notes or answers.

### Create a test

- Select an existing Study Corner document.
- Choose **5 or 10** questions and an optional focus topic (for example, digital logic or Python loops).
- Three difficulty levels: foundation (basic meaning), standard (understanding and use), and challenge (application or comparison).
- Each AI MCQ has four distinct choices, one correct index, a concise explanation, topic label, source reference and excerpt. A memory tip is included when available.
- Source quote and answer-option checks, normalized duplicate detection and shuffled option order.
- Uses one logical model generation request when enough questions are returned, with at most one targeted additional generation to fill missing slots if time and quota allow.
- Preserves valid questions from the first response. Shows the actual count when a full set cannot be generated. It never pads a test with fabricated questions.

### Learn from every answer

Check an answer immediately, see the correct option, read the explanation, review a memory tip and inspect the passage. Practice uses selected passages, not guaranteed coverage of every chapter. A matching source excerpt does not prove the generated question, distractors or explanation are factually correct.

### Progress and topic revision

At the end of a round, the results dashboard contains:

| Metric | Meaning |
|---|---|
| Round score | Correct answers out of the actual questions attempted in that round. |
| Latest full-set accuracy | Latest recorded answer outcomes across the entire current set, including corrected answers. |
| Accuracy by attempt | A bar chart of completed rounds with their actual scores and denominators. |
| Topics revised | Topics attempted in the current practice set. |
| Topic-level progress | Correct, needs revision, in progress or not attempted based on recorded answers. |
| Mistakes corrected | Previously missed answers that have subsequently been corrected. |

A mistakes-only retake has a smaller denominator than a full test, so it is labeled separately. These results describe performance on the current set, not grades or mastery of the entire syllabus.

### Retakes, fallback and storage

- **Retry mistakes** targets only missed questions; **Retake full set** reuses the same questions. Both are scored locally with no AI calls.
- If AI is unavailable, the app may offer definition-based recall cards extracted from the document. Recall is self-assessed, not auto-graded. If no suitable material is found, it says so.
- An existing usable test is preserved when a new generation fails or can only return recall mode.
- Progress is stored in browser `sessionStorage`, per document and tab, with a 24-hour expiry policy. Up to 30 completed rounds are retained for the current set; the most recent eight are displayed in the chart.
- Refresh can restore the current set in that tab. Starting a new set replaces the old one. This is not permanent, cross-device, account-wide or cross-set progress tracking.
- The generation endpoint reuses document ownership, quota, retrieval and provider infrastructure. No extra API key, paid service or database migration is required.

## Reliability and user experience

- **AI status:** availability, unverified configuration, recovery/cooldown and outage states; status polling does not itself generate answers.
- **Model routing:** one configured primary Gemini model and up to two optional fallback model IDs; a single shared Gemini key is used. Model access and quotas are determined by the provider.
- **Circuit breaker and bounded recovery:** handles rate limits, timeouts and temporary failures with constrained attempts and cooldowns. Invalid shared credentials are not fixed by rotating model IDs.
- **Reconnect AI** attempts an eligible connection check while respecting recovery budgets. Successful startup checks and actual AI operations inform availability.
- **Free-tier protection:** per-session caps, per-model request budgets, caching, deterministic analysis and a Practice Centre quota reserve. Actual provider limits may be stricter or shared.
- **Basic mode:** honest local results when generation is unavailable; no claim of full AI tutoring offline. Optional `DEMO_MODE` applies only to selected built-in sample dataset queries and is visibly labeled.
- **Responsive interface:** desktop schema/details panels, mobile tabs, theme switching, accessible labels, loading/empty/error states, independent scrolling and a fixed composer.
- **Guest and account flows:** session-isolated data, account registration/login/logout, optional Google sign-in configuration, data/account deletion and expiry cleanup. Hosting storage limitations still apply to accounts.

## System architecture

```mermaid
flowchart TD
    U["Browser: Next.js / React"] --> API["FastAPI REST API"]
    API --> OWN["Session, ownership and request budgets"]
    OWN --> DATA["Data Assistant"]
    OWN --> STUDY["Study Corner"]
    OWN --> PRACTICE["Practice Centre"]
    DATA --> ING["Spreadsheet and PDF table ingestion"]
    ING --> DB[("Per-dataset SQLite")]
    DATA --> ASK["Cache / deterministic queries / clarification glossary"]
    ASK --> SQL["Schema-aware SQL generation"]
    SQL --> GATE["AST + schema validation + read-only execution"]
    GATE --> DB
    GATE --> RESULT["Tables, charts and query evidence"]
    STUDY --> EXTRACT["Document text extraction"]
    EXTRACT --> RET["Local BM25 passage retrieval"]
    PRACTICE --> RET
    RET --> TUTOR["Structured study tools / chat / MCQs"]
    SQL --> ROUTER["Shared Gemini router and budgets"]
    TUTOR --> ROUTER
    ROUTER --> GEM["Primary / optional fallback Gemini models"]
    OWN --> META[("SQLite metadata: users, glossary, history, documents, cache")]
    TUTOR --> UI["Answers, citations and practice questions"]
    UI --> LOCAL["Local scoring and sessionStorage progress"]
```

### Trustworthy SQL execution

```mermaid
flowchart LR
    Q["Question"] --> A["Clarify ambiguous terms"]
    A --> S["Ground SQL in schema and glossary"]
    S --> V{"Safety checks pass?"}
    V -->|No| R["Reject / explain"]
    V -->|Yes| E["Read-only SQLite"]
    E --> T["Actual result rows"]
    T --> C["Deterministic charts and evidence"]
```

The model is not the database executor. The backend validates generated queries against a parsed SQL AST and actual schema, then executes against a read-only connection. The result is returned to the UI for deterministic formatting with an explanation. Query safety and result correctness are separate concerns.

### Design decisions

- **SQLite instead of managed databases:** isolated dataset files, simple local development and zero database service cost; at the expense of horizontal scaling and cloud durability.
- **Clarification glossary instead of silent guesses:** repeatable meanings and visible user control.
- **BM25 instead of hosted embeddings:** local retrieval with no embedding charges; keyword retrieval can miss some paraphrases.
- **Structured responses and validation:** Pydantic bounds output shapes, with deterministic source checks and bounded repair.
- **Provider interface and router:** separates model calls from the rest of the system and allows deterministic mocked tests. The currently implemented/configured cloud provider is Gemini only; Groq/Ollama/OpenAI are not shipped alternatives.
- **Client-side practice scoring:** inexpensive instant feedback and no extra infrastructure; deliberately limited to the browser's current session.

See [architecture](docs/architecture.md) and [technical decisions](docs/decisions.md) for further detail.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 15 App Router, React 19, TypeScript, Tailwind CSS |
| Visualizations | Recharts, Lucide icons, KaTeX, Mermaid, Markdown rendering |
| API | Python 3.12, FastAPI, Uvicorn, Pydantic v2 |
| Data processing | pandas, openpyxl, SQLite, sqlglot |
| Documents | pdfplumber, python-pptx, python-docx |
| AI | Gemini REST API through a provider interface, local BM25 retrieval, structured generation |
| Exports | CSV, HTML, ReportLab-generated PDF, Markdown |
| Testing | pytest, pytest-cov, Ruff, mypy; Vitest, React Testing Library, TypeScript/lint |
| Infrastructure | Git, GitHub Actions, Docker, Render, Vercel |

## Security, privacy and trust

- Signed HTTP-only session cookies, scoped data access and per-dataset storage.
- Password hashing with PBKDF2 and session signature verification; optional Google authentication must be separately configured.
- Validated upload size/type and limits; no arbitrary filesystem path access is intended.
- SQL defense in depth: heuristic prompt-injection screening, exactly one allowed read-only SELECT (including supported CTEs), parsed AST and schema identifier checks, SQLite read-only URI, query-only pragma, authorizer, row cap and progress-handler timeout.
- Treat document passages and user input as untrusted data in prompts; prompt injection remains an ongoing risk.
- Source quote matching checks that the referenced text exists. Chat reference chips may point to retrieved passages without independently verifying each generated claim.
- Guest uploads have a configurable TTL and periodic cleanup. Users can delete datasets/documents or account data. A free-host restart may remove data sooner.
- API keys stay in backend environment variables; no real keys should be committed or sent to the frontend. Production requires non-placeholder session secrets and secure cookie settings.

**Public demo privacy:** the AI service receives relevant questions, schema/sample values or selected document passages when AI is used. Google free-tier data handling may differ from paid-service terms. Do not upload confidential, medical, financial, personally identifying or proprietary material to the public demo. This is an educational portfolio project, not a compliance-certified data platform.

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

- App: [localhost:3000](http://localhost:3000)
- Interactive API docs: [localhost:8000/docs](http://localhost:8000/docs)
- API health: [localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

### Docker Compose

After preparing the root `.env` if desired:

```bash
docker compose up --build
```

The Compose configuration launches backend and frontend containers locally and uses a named data volume. The standalone production Dockerfile uses a different bundled same-origin architecture described under Deployment.

## Configuration reference

The root [`.env.example`](.env.example) is the canonical local template. Defaults below are **template values**, not claims about production settings. The root `.env` takes precedence over legacy `backend/.env`; exported process variables can override file values.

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

## API reference

All routes below are relative to `/api/v1`. See FastAPI's interactive OpenAPI docs locally for exact inputs/outputs. Authenticated/guest session cookies must be retained for owned resources.

| Area | Routes |
|---|---|
| System | GET `/health`, `/providers/status`, `/metrics`, `/quota`, `/feedback/wrong`; POST `/providers/reconnect` |
| Datasets | GET `/datasets`; POST `/datasets/upload`, `/datasets/sample`, `/datasets/pdf/preview`, `/datasets/pdf/confirm` |
| Schema and data | GET `/datasets/{dataset_id}/schema`, `/preview`, `/quality`; PUT `/relationships`; DELETE `/datasets/{dataset_id}` |
| Queries | POST `/datasets/{dataset_id}/ask`, `/clarify`, `/feedback`; GET `/history`, `/conversation`, `/export/{history_id}` |
| Data glossary | GET/POST `/datasets/{dataset_id}/glossary`; PUT/DELETE `/datasets/{dataset_id}/glossary/{entry_id}` |
| Study documents | GET `/study`; POST `/study/upload`; GET/DELETE `/study/{doc_id}` |
| Study tools | POST `/study/{doc_id}/generate`; GET/POST `/study/{doc_id}/glossary`; DELETE `/study/{doc_id}/glossary/{entry_id}`; GET `/study/{doc_id}/export` |
| Tutor | POST `/study/chat`; GET/POST/DELETE `/study/{doc_id}/chat` |
| Practice | POST `/practice/{doc_id}/generate` |
| Accounts | POST `/auth/register`, `/login`, `/google`, `/logout`; GET `/auth/me`, `/data-summary`; DELETE `/auth/data`, `/auth/me` |

For example, with a valid owned document ID, the practice generation endpoint accepts:

```json
{
  "count": 10,
  "difficulty": "standard",
  "topic": "Boolean algebra"
}
```

The response identifies MCQ or recall mode, requested count, actual questions, selected section count and a notice about coverage or fallback. Actual scoring is local, not a proctored exam service.

## Evaluation and quality assurance

### Measured dry-run evidence

The checked-in [dry-mode report](eval/results/dry_run_latest.md) records the following results on **28 December 2026**:

| Check | Recorded outcome |
|---|---:|
| Gold SQL validity | 45 / 45 |
| Adversarial safety cases blocked | 18 / 18 |
| Simple questions | 9 / 9 gold SQL valid |
| Aggregation questions | 10 / 10 gold SQL valid |
| Join questions | 10 / 10 gold SQL valid |
| Date questions | 8 / 8 gold SQL valid |
| Ambiguous questions | 8 / 8 gold SQL valid |

These are deterministic harness results on the sample fixtures, **not live AI answer accuracy, proof of all possible injection defenses or production latency**. The dynamic CI badge reports GitHub Actions status rather than a hardcoded test count. Historical test and smoke evidence is documented in [AUDIT.md](docs/AUDIT.md); current results should be read from [Actions](https://github.com/saigawandi8055-dot/AskMyData/actions).

### Run checks yourself

From the repository root (Windows):

```powershell
.\backend\.venv\Scripts\python.exe -m ruff check backend/app backend/tests
.\backend\.venv\Scripts\python.exe -m mypy --config-file backend/pyproject.toml --explicit-package-bases backend/app
.\backend\.venv\Scripts\python.exe -m pytest backend/tests --cov=backend/app/services --cov=backend/app/db --cov-report=term-missing --cov-fail-under=80
.\backend\.venv\Scripts\python.exe eval\run_eval.py --dry
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
```

On Linux/macOS, use `backend/.venv/bin/python` and forward slashes. CI runs on Python 3.12 and Node.js 22 for main/master pushes and pull requests into those branches.

Tests cover file ingestion, SQL validation and execution, deterministic answers, glossary and clarification, authentication/ownership, request limits, provider routing, caching, study extraction and citations, retrieval, revision recovery, practice generation/fallback, local scoring, progress and frontend components.

### Live AI evaluation

With an eligible working Gemini model and sufficient quota:

```powershell
.\backend\.venv\Scripts\python.exe eval\run_eval.py --mode both
.\backend\.venv\Scripts\python.exe eval\run_tutor_eval.py
```

The SQL harness compares generated result sets with gold SQL, with baseline and full-pipeline modes. The tutor runner uses educational factual checkpoints; it preserves answers for manual review and does not count Basic mode as AI accuracy. Inspect the runner and output before sharing any evaluation that contains actual answers or data.

| Live metric | Status |
|---|---|
| Baseline vs clarification/glossary execution accuracy | Run the live SQL evaluation; no publishable percentage claimed here. |
| Model latency and logical calls | Measured by the live runner when executed; no universal performance claim. |
| Tutor factual accuracy and pedagogical quality | Requires real-model evaluation and manual review. |
| Practice quality / learning improvement | Requires user testing; the in-app progress dashboard is not a population-level study. |

Do not mistake mocked-model tests, gold-query validity or quote matching for end-to-end model accuracy.

## Deployment

The project is designed for a low-cost or free-tier portfolio demo, with no paid database or embedding service required.

| Component | URL / configuration |
|---|---|
| Public frontend | [askmydata-app.vercel.app](https://askmydata-app.vercel.app/) |
| Render bundled web/API service | [askmydata-sai.onrender.com](https://askmydata-sai.onrender.com/) |
| Deployment branch | `deploy-askmydata` |
| Repository default branch | `main` |
| Infrastructure definitions | [render.yaml](render.yaml), [Dockerfile](Dockerfile), [deploy.sh](deploy.sh) |

### Render

The Blueprint uses a free Docker web service. The multi-stage Docker build compiles the Next.js UI and packages the Python API. The startup script launches FastAPI on loopback and Next.js on the public service port, with same-origin `/api/v1` rewriting. Configure the Gemini key and a strong session secret as backend-only environment values. The service health check is `/api/v1/health`.

The checked-in Blueprint disables startup AI pings to avoid startup delays, enables background recovery and sets conservative free-tier model/session budgets. Actual environment settings may be adjusted in the Render dashboard; do not commit real credentials. Free hosting may sleep, has resource constraints and does not provide durable local SQLite storage across restarts/redeploys.

### Vercel

Import the repository with root directory `frontend`, Next.js framework and production branch `deploy-askmydata`. Set:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | /api/v1 |
| `BACKEND_URL` | https://askmydata-sai.onrender.com |

The [Next.js configuration](frontend/next.config.ts) proxies API calls to Render through a same-origin frontend path, so the browser does not require an API key. The local environment uses the localhost API by default. Do not include credentials in `NEXT_PUBLIC_*` values.

After deployment, check the health endpoint, sample data upload/query, glossary reuse, Study Corner source-based upload, practice and account/session behavior. Check the deployed commit in the hosting dashboard when diagnosing stale features. A successful build alone does not guarantee Gemini or every live interaction works.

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

## Known limitations and roadmap

| Current limitation | Possible future improvement |
|---|---|
| No OCR or handwritten-answer recognition; scanned documents need external text extraction. | Evaluate feasible local OCR separately, not as a promised capability. |
| Context and extraction limits; citations do not guarantee every statement is correct. | Expand retrieval evaluation, coverage tracking and factual checks. |
| Gemini free-tier outages, quotas and variable generation quality. | Benchmark eligible models and improve routing using measured results. |
| Practice only tracks the current set in a browser session; not a proctored assessment. | Optional persistent, account-based revision history and spaced repetition. |
| Free Render storage is ephemeral; sessions and saved resources can be lost. | Durable storage if a suitable budget and privacy design become available. |
| Browser stop does not guarantee upstream cancellation; no true token streaming. | Further latency/cancellation and streaming work. |
| SQL safety checks do not guarantee correct business interpretation in all cases. | Expand real-world datasets, gold questions and join/ambiguity evaluations. |
| Live model accuracy and large-scale user improvement are not yet measured. | Conduct representative student/user testing and publish genuine metrics. |

These items are intentionally marked as limitations or future work, not implemented features.

## Author

**Sai Gawandi** · BCA student, Pune, India.

[GitHub profile](https://github.com/saigawandi8055-dot) · [AskMyData repository](https://github.com/saigawandi8055-dot/AskMyData) · [Live application](https://askmydata-app.vercel.app/)

For bugs or reproducible improvements, use the repository's [Issues](https://github.com/saigawandi8055-dot/AskMyData/issues). Do not include API keys, private uploaded data or personal information.
