# Practice Centre

[← Project overview](../README.md) · [Open Practice Centre](https://askmydata-app.vercel.app/study/practice)

Practice Centre is an independent active-learning workflow integrated with Study Corner. It reuses existing document ownership, retrieval, provider routing and quotas. The practice feature is available in the hosted application.

## Use

1. Upload or paste a study document through the existing Study Corner.
2. Open Practice Centre, select a source, optionally enter a topic, then choose
   5 or 10 questions and a difficulty.
3. Choose an answer and check it. Review the explanation, memory tip (when
   supplied), and the original source excerpt.
4. Finish the set to see the actual full-set score, attempt accuracy chart,
   topics revised, topic-level accuracy and previously missed questions corrected.
   Retry mistakes or the complete set without AI calls. Retry scores are labelled
   separately from full-set scores.

The new endpoint uses existing session ownership, request limits, provider
fallback, request budget, and quota. A generated set uses one logical generation request when the requested count
is satisfied. If questions are missing, it can make one additional targeted
request within the shared time budget and quota reserve. Provider-internal
retries/fallback may make multiple provider attempts. Valid first-pass questions
are preserved. The requested and actual question counts are visible: partial
sets are honestly labelled if there is insufficient evidence, time or quota.
A small quota reserve protects the existing assistant. Incorrect quotes,
duplicate options/questions, and unsupported answer options are discarded.
Exact excerpt checks are not a guarantee of semantic accuracy. New questions
use selected source passages, not necessarily the entire document.

When generation fails, source-based recall cards can be made from clear
definitions. They are explicitly self-assessed, not auto-scored. If a usable
MCQ set is already open, a failed generation or recall fallback leaves it intact.
If no suitable supported questions exist, the interface explains that honestly.

## Storage

The current set, latest topic scores and up to 30 completed rounds are saved per document in this browser tab's
sessionStorage, for up to 24 hours (not permanent account history or cross-set history). Existing
document access is checked when loading the page. Inaccessible document entries
are discarded. Clearing the saved set or closing the tab removes local practice
progress, subject to browser session restoration behavior. Older saved sets are
supported; only scores actually recorded in them are recovered. No new database
migration, cloud storage, paid feature, or API key is required.

## Verification

From backend: python -m pytest -q; python -m ruff check .; python -m mypy app.
From frontend: npm test; npm run typecheck; npm run build.

Use the [evaluation guide](EVALUATION.md) and [GitHub Actions](https://github.com/saigawandi8055-dot/AskMyData/actions) for the current automated checks. Live model quality should be evaluated on representative study material; automated checks do not guarantee every answer is accurate.
