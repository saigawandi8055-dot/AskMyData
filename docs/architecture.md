# AskMyData Architecture

## System Overview

```mermaid
flowchart LR
  User["Browser (Next.js + Tailwind + Recharts)"]
  API["FastAPI Backend (/api/v1)"]
  MetaDB["App Metadata SQLite\n(users, datasets, glossary,\nhistory, verified_queries, cache, metrics)"]
  SessionDB["Per-Dataset SQLite\n(isolated file, mode=ro)"]
  LLM["LLMProvider Interface\n(Gemini / Groq)"]

  User -->|"HTTPS + Signed Cookie"| API
  API --> MetaDB
  API -->|"Read-only + Authorizer + 5s Timeout"| SessionDB
  API -->|"Structured JSON"| LLM
```

## 9-Step Query Pipeline

```mermaid
flowchart TD
  Q["User Question"] --> INJ["Pre-LLM Injection Filter"]
  INJ -->|Blocked| BLK["Safety Block Response"]
  INJ -->|Clean| CACHE{"Cache Hit?\n(schema + glossary + question)"}
  CACHE -->|Yes| OUT["Result Card + History"]
  CACHE -->|No| AMB["Ambiguity Check\n(Glossary lookup + LLM JSON)"]
  AMB -->|Unresolved vague term| CLAR["Clarification Card\n(2-4 schema-grounded options)"]
  CLAR -->|"User picks option"| SAVE["Save to Dataset Glossary"]
  SAVE --> FEW["Retrieve Top-3 Verified Queries (TF-IDF)"]
  AMB -->|Unambiguous| FEW
  FEW --> GEN["LLM SQL Generation\n(strict Pydantic JSON)"]
  GEN -->|Unanswerable| UNA["Unanswerable Response"]
  GEN --> GATE["Safety Gate + Identifier Validation\n(sqlglot AST + schema check)"]
  GATE -->|Security Violation| BLK
  GATE -->|Valid| EXEC["Execute SQLite (mode=ro, authorizer,\nrow cap, 5s timeout)"]
  EXEC -->|Error & retries < 2| REPAIR["LLM Self-Repair"]
  REPAIR --> GATE
  EXEC -->|Success| CHART["Deterministic Chart Selection\n+ Sanity Warnings + Confidence Badge"]
  CHART --> OUT
```

## Multi-Table Ingestion Flow

```mermaid
flowchart LR
  Files["CSV / Multi-CSV / Multi-Sheet XLSX"] --> Sniff["Validate Type, Size & Magic Bytes"]
  Sniff --> Clean["snake_case, Dedupe, Type Inference, Date Parsing"]
  Clean --> Write["Isolated SQLite File"]
  Write --> Rel["PK/FK Auto-Detection\n(name + value overlap)"]
  Rel --> Prof["Schema Profile + Data Quality Summary"]
```

## Study Tutor retrieval and response
Document extraction stores raw source chunks with stable page/slide/section references. Local BM25 ranks overlapping passages against the question and relevant recent conversation. A bounded context goes to the Gemini model chain for Markdown chat; structured study tabs use validated JSON. The shared model-operation time budget prevents serial retries from multiplying waits. A full source quote match verifies quote existence only, not truth of the explanation. Offline mode exposes relevant source excerpts and existing question-bank questions without inventing answers. Successful AI analyses are versioned in the cache; Basic mode is not cached server-side in a way that blocks regeneration. Client stop aborts the fetch; the provider may still complete its call.
