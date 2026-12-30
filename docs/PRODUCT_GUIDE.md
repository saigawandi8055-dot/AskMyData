# Product guide

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

This guide is for users of the deployed application. No local installation or personal API key is required to use the public site. Use non-sensitive sample or study material.

## Try it in a few minutes

### Workflow A: data analysis and a learning glossary

1. Open the [live application](https://askmydata-app.vercel.app/) and choose the sample retail dataset.
2. Ask **"Show the top 5 cities by number of orders."** Inspect the resulting table, chart and SQL.
3. Ask **"Who is my best customer?"** If clarification is needed, pick a definition such as revenue or number of orders from the offered options.
4. Open the glossary to see the saved business definition. Ask a related question to see the definition reused.
5. Explore the schema, relationships, quality panel, query history and export options. The sample is synthetic, not real customer data.

### Workflow B: a source-grounded study session

1. Open [Study Corner](https://askmydata-app.vercel.app/study), upload a text-based PDF or paste non-sensitive notes.
2. Select Summary, Slide-by-Slide Key Points, Key Terms or Revision Questions.
3. Ask a follow-up such as **"Explain this in simpler words with one example."** Inspect the source references and passages where available.
4. Switch to Work mode to extract decisions, actions and risks from a document.

### Workflow C: practise, review and improve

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

**Route:** `/study/practice` | [Implementation and storage details](PRACTICE_CENTRE.md)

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
