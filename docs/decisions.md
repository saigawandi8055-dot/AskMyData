# Technical decision log

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

| Decision | Rationale | Trade-off |
|---|---|---|
| Per-dataset SQLite | Low-cost storage, isolated files and straightforward read-only connections. | Ephemeral hosting storage and limited horizontal scaling. |
| Layered SQL validation | Parse SQL with sqlglot, validate identifiers, enforce read-only URI, query-only mode, authorizer, row cap and timeout. | The checks do not prove that the query answers the intended business question. |
| Clarification-first business glossary | Ask users to specify ambiguous terms and reuse definitions per dataset. | Initial clarification takes another interaction; edits may change future results. |
| Local BM25 retrieval | Select relevant document passages without a paid embedding API or vector database. | Keyword retrieval can miss paraphrases; long files are subject to extraction and context caps. |
| Structured AI outputs | Pydantic validation and bounded recovery reduce malformed output. | Valid JSON and matching quotes are not proof of factual correctness. |
| Shared model provider/router | Centralizes budgets, caching, retry/fallback and mocked testing. | Gemini is the implemented provider. Alternatives such as Groq and Ollama would need additional implementation. |
| Deterministic charts | Choose chart shapes and axes from actual results, without inventing data. | Unusual datasets may need a manual chart choice. |
| Browser-side practice scoring | Instant feedback; retakes use existing questions without additional model calls. | Practice history is per-tab session storage, not permanent or cross-device. |
| PBKDF2 and signed sessions | Avoid extra native dependencies while protecting password verification and cookie integrity. | Session security depends on configuration; no claim of external security certification. |
| Free deployment infrastructure | Publicly accessible portfolio without a paid database or embedding service. | Cold starts, quota limits and non-durable disk storage. |

See [system architecture](architecture.md), [testing and evaluation](EVALUATION.md) and [deployment](DEPLOYMENT.md).
