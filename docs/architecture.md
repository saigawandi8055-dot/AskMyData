# System architecture

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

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

See the [technical decision log](decisions.md) and [API reference](API.md).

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

## Production topology

```mermaid
flowchart LR
    B["Browser"] --> V["Vercel: Next.js"]
    V -->|"Same-origin API rewrite"| R["Render: bundled web service"]
    R --> F["FastAPI"]
    F --> DB[("SQLite files")]
    F --> G["Gemini API"]
```

Production uses `deploy-askmydata`. The Render Docker service runs FastAPI and the bundled frontend. Vercel is the public frontend. See [deployment and operations](DEPLOYMENT.md).
