<div align="center">

# AskMyData

**Turn data and documents into answers, insights and active learning.**

A deployed AI-powered analytics and study platform built with FastAPI, Next.js and Gemini.

[![Open AskMyData](https://img.shields.io/badge/OPEN%20APPLICATION-askmydata--app.vercel.app-4338CA?style=for-the-badge&logo=vercel&logoColor=white)](https://askmydata-app.vercel.app/)

[![CI](https://github.com/saigawandi8055-dot/AskMyData/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/saigawandi8055-dot/AskMyData/actions/workflows/ci.yml) ![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white) ![Gemini](https://img.shields.io/badge/Gemini-AI-6750A4)

[Live application](https://askmydata-app.vercel.app/) · [Study Corner](https://askmydata-app.vercel.app/study) · [Practice Centre](https://askmydata-app.vercel.app/study/practice) · [Documentation](#documentation)

</div>

## Overview

AskMyData brings natural-language data analysis and document-based learning into one application. It helps analysts, small businesses and students work with information without requiring SQL knowledge or manually turning notes into revision resources.

A key design choice is to **ask for clarification before guessing**. For example, when someone asks for the “best customer”, AskMyData can distinguish revenue from order frequency, remember the selected business definition and execute a validated SQL query against the dataset.

The learning workspace extends the same principle of inspectable answers into document tutoring and practice: students can review citations, test their understanding and revisit mistakes.

## Experience the application

No installation or personal API key is needed to use the hosted application. Open **[askmydata-app.vercel.app](https://askmydata-app.vercel.app/)** and choose a workspace.

| Workspace | Try this |
|---|---|
| **[Data & Business Assistant](https://askmydata-app.vercel.app/)** | Load the sample retail dataset. Ask “Show the top 5 cities by number of orders”, then ask “Who is my best customer?” Inspect the chart, SQL and saved glossary definition. |
| **[Study Corner](https://askmydata-app.vercel.app/study)** | Upload non-sensitive notes or paste a syllabus. Generate a summary or exam questions, ask follow-up questions and inspect source passages. |
| **[Practice Centre](https://askmydata-app.vercel.app/study/practice)** | Select a study document, generate a 5- or 10-question test, review explanations, finish the round and retry mistakes. |

The sample retail dataset is synthetic and can be used without uploading personal information. The hosted service uses free infrastructure, so the first request may take longer after inactivity. Model availability and quota affect AI generation.

## Product capabilities

### Data & Business Assistant

- Upload CSV, multi-sheet Excel and text-based PDF tables, with schema discovery and PDF import preview.
- Explore tables, column types, inferred relationships, missing values and data quality in an interactive workspace.
- Ask natural-language questions, resolve ambiguous terms through a **reusable per-dataset business glossary**, and inspect generated SQL.
- See query results as interactive charts and sortable tables; review assumptions, filter returned rows, export reports and revisit query history.
- Use deterministic supported queries, cached answers and clearly labeled fallback behavior when AI is unavailable.

### Study Corner

- Upload PDF, PPTX, DOCX, TXT or Markdown, or paste study material.
- Generate summaries, slide-by-slide key points, key terms and 2-, 5- and 10-mark revision questions.
- Ask contextual questions and request simpler explanations, detailed answers or examples. Inspect page and section references; supported image attachments can be explained by a capable configured AI model.
- Switch to Work mode for executive summaries, decisions, action items and risks. Copy, export or print learning and work material.
- Use local retrieval and source-based Basic mode when AI generation is unavailable.

### Practice Centre

- Create source-supported multiple-choice tests with foundation, standard or challenge difficulty and optional topic focus.
- Review the correct answer, explanation, supporting excerpt and memory tip when available.
- Track the round score, accuracy by attempt, topics revised, topic-level progress and corrected mistakes.
- Retry only incorrect answers or retake the current test without new AI requests. Progress is retained in the current browser tab; it is not permanent account-wide history.

## Engineering highlights

| Design decision | Implementation |
|---|---|
| **Clarification-first Text-to-SQL** | Combines schema context, ambiguity detection, reusable user definitions and verified query examples. |
| **Defense-in-depth SQL execution** | SQL AST and identifier checks, read-only SQLite, query-only mode, authorizer, row limits and execution timeout. |
| **Source-grounded tutoring** | Local BM25 retrieval, overlapping passages, bounded context and deterministic citation matching. |
| **Resilient AI integration** | Shared provider router with configurable Gemini fallbacks, retry budgets, cooldowns, caching and honest Basic mode. |
| **Active revision loop** | Validated questions, local scoring, visual performance analytics and mistake retakes without another model call. |
| **Session isolation** | Owned datasets and documents, signed cookies, configurable expiry and deletion controls. |

## Architecture

```mermaid
flowchart TD
    U["User · Browser"] --> V["Vercel · Next.js / React"]
    V -->|"Same-origin REST API"| F["Render · FastAPI"]
    F --> D["Data Assistant: clarify, validate SQL"]
    F --> S["Study Corner: extract and retrieve"]
    F --> P["Practice Centre: generate and validate"]
    D --> DB[("Isolated SQLite")]
    S --> G["Gemini router and fallback"]
    P --> G
    D --> G
    D --> R["Tables, charts and SQL evidence"]
    S --> T["Tutor answers and source references"]
    P --> A["Practice questions and local progress"]
```

The model proposes SQL but does not directly execute it. The backend computes results after validation. Study and practice features retrieve relevant passages and validate source references and output structure; matching citations do not independently guarantee factual correctness.

[Architecture and data flows](docs/architecture.md) · [Technical decision log](docs/decisions.md)

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, Recharts |
| Backend | Python 3.12, FastAPI, Pydantic, Uvicorn |
| Data | SQLite, pandas, openpyxl, sqlglot |
| Documents and AI | pdfplumber, python-pptx, python-docx, Gemini API, BM25 retrieval |
| Rendering and export | Markdown, KaTeX, Mermaid, CSV, HTML, PDF |
| Quality and delivery | pytest, Ruff, mypy, Vitest, GitHub Actions, Docker, Vercel, Render |

## Evaluation and reliability

The checked-in [dry-run evaluation](eval/results/dry_run_latest.md) dated 28 December 2026 records:

| Test | Result |
|---|---:|
| Gold SQL validity | **45 / 45** |
| Adversarial SQL safety fixtures blocked | **18 / 18** |

These are deterministic test-fixture results, not measured live AI answer accuracy. Automated CI runs backend lint, static typing, tests and coverage, the dry evaluation, and frontend lint, typing, tests and production build. See [GitHub Actions](https://github.com/saigawandi8055-dot/AskMyData/actions) for current checks and [evaluation methodology](docs/EVALUATION.md) for reproducible commands and unmeasured metrics.

## Deployment

| Service | Endpoint |
|---|---|
| Public application · Vercel | **[askmydata-app.vercel.app](https://askmydata-app.vercel.app/)** |
| Backend · Render | [API health](https://askmydata-sai.onrender.com/api/v1/health) |

The live frontend routes API requests to the hosted backend. The frontend and backend deploy from the branch `deploy-askmydata`; `main` is the repository's default branch. No client-side Gemini key is required. See the [deployment guide](docs/DEPLOYMENT.md) for infrastructure and operations.

## Documentation

The README is the product overview. The detailed manuals below are separated by audience so visitors can find what they need quickly.

| Guide | Contents |
|---|---|
| [Product guide](docs/PRODUCT_GUIDE.md) | Full feature reference, workflows, input formats, privacy and limitations |
| [Practice Centre](docs/PRACTICE_CENTRE.md) | Test generation, progress metrics, retakes and storage |
| [Architecture](docs/architecture.md) | Component diagrams, data flows, SQL validation and retrieval |
| [Technical decisions](docs/decisions.md) | Design rationale and engineering trade-offs |
| [API reference](docs/API.md) | Endpoint map, ownership and request examples |
| [Developer guide](docs/DEVELOPMENT.md) | Local development, configuration and repository layout (for contributors only) |
| [Testing and evaluation](docs/EVALUATION.md) | CI, benchmark methodology, reproducible checks and evidence |
| [Deployment and operations](docs/DEPLOYMENT.md) | Vercel, Render, Docker, release process and troubleshooting |
| [Technical audit](docs/AUDIT.md) | Historical verification and development findings |

## Scope and limitations

AskMyData runs on free-tier infrastructure and is intended for general analysis and learning, not regulated or mission-critical workloads. AI may produce imperfect interpretations. Scanned/handwritten OCR is not implemented, larger documents may be truncated or sampled, free-tier quota can interrupt generation, and Render's local disk is not durable across restarts or redeployments. Practice progress is session-based. Do not upload confidential or personally identifying material to the public application. See the [product guide](docs/PRODUCT_GUIDE.md) for detailed constraints and the roadmap.

## Author

**Sai Gawandi** · BCA student · Pune, India

[GitHub profile](https://github.com/saigawandi8055-dot) · [Live application](https://askmydata-app.vercel.app/) · [Report an issue](https://github.com/saigawandi8055-dot/AskMyData/issues)
