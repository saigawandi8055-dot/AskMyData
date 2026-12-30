# Testing and evaluation

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

### Measured dry-run evidence

The checked-in [dry-mode report](../eval/results/dry_run_latest.md) records the following results on **28 December 2026**:

| Check | Recorded outcome |
|---|---:|
| Gold SQL validity | 45 / 45 |
| Adversarial safety cases blocked | 18 / 18 |
| Simple questions | 9 / 9 gold SQL valid |
| Aggregation questions | 10 / 10 gold SQL valid |
| Join questions | 10 / 10 gold SQL valid |
| Date questions | 8 / 8 gold SQL valid |
| Ambiguous questions | 8 / 8 gold SQL valid |

These are deterministic harness results on the sample fixtures, **not live AI answer accuracy, proof of all possible injection defenses or production latency**. The dynamic CI badge reports GitHub Actions status rather than a hardcoded test count. Historical test and smoke evidence is documented in [AUDIT.md](AUDIT.md); current results should be read from [Actions](https://github.com/saigawandi8055-dot/AskMyData/actions).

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

## CI gates

The [workflow](../.github/workflows/ci.yml) runs the backend lint, type checks, test suite with an 80% coverage gate on the specified service/database modules, and dry evaluation. The frontend job runs lint, type checking, component tests and a production build. A successful workflow is evidence of these automated checks, not a guarantee of every live model answer. View the [latest Actions runs](https://github.com/saigawandi8055-dot/AskMyData/actions).
