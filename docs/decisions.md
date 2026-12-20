# Technical Decision Log

## 1. Why SQLite (per-dataset isolated files)?
- Zero infrastructure cost and works cleanly on free tiers (Render / local Docker).
- Complete blast-radius isolation: one user's upload lives in its own `.sqlite` file, making per-session isolation and TTL deletion trivial (`unlink()`).
- Read-only enforcement via URI `file://...?mode=ro`, `PRAGMA query_only = ON`, and `sqlite3.Connection.set_authorizer`.

## 2. Why SQL AST validation + authorizer + timeout instead of regex alone?
- Regex-only filters are notoriously bypassable with comments, encoding tricks, or nested subqueries.
- AskMyData layers **five independent controls**:
  1. Pre-LLM heuristic injection screening.
  2. Strict `sqlglot` AST validation allowing exactly one `SELECT` (CTEs allowed) with zero comments/DDL/DML/PRAGMA/ATTACH/internal tables.
  3. Identifier validation confirming every referenced table and column exists in the real schema.
  4. SQLite `mode=ro` URI + `PRAGMA query_only=ON` + `set_authorizer` blocking writes, `sqlite_master`, and dangerous functions.
  5. Hard row cap (default 500) and `set_progress_handler` timeout (default 5s).

## 3. Why a per-dataset Learning Business Glossary?
- The #1 failure mode of NL→SQL tools in business settings is silently guessing vague terms like "best customer", "high value", or "active user".
- Asking once with 2–4 schema-grounded choices, persisting to the dataset glossary, and automatically injecting/filtering on future questions builds trust and eliminates repeated ambiguity.

## 4. Why a provider interface (`LLMProvider`)?
- Decouples business logic from Gemini's REST API so Groq, OpenAI, or local models can be swapped via environment variable (`LLM_PROVIDER=groq`) without touching pipeline code.
- Enables deterministic `MockLLMProvider` testing in CI without network access or secrets.

## 5. Why deterministic chart selection?
- Rule-based selection (line for date series, pie only for small part-of-whole breakdowns, bar for categorical comparisons, table for scalars/wide data) is instant, zero-token, reproducible, and never hallucinates non-existent axis columns.

## 6. Why PBKDF2-SHA256 + HMAC-signed session tokens (stdlib)?
- Zero extra C/binary build dependencies across Windows/Linux/Docker while remaining cryptographically sound (`200,000` iterations, constant-time `hmac.compare_digest`, HTTP-only signed cookies).
