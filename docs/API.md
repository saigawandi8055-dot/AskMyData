# API reference

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

The frontend uses the same-origin base URL `https://askmydata-app.vercel.app/api/v1`. The backend is hosted on Render. See the [public health endpoint](https://askmydata-sai.onrender.com/api/v1/health). The endpoints below are relative to `/api/v1`. The actual request/response schemas are defined in the FastAPI routes and Pydantic models. Interactive OpenAPI docs are available when running the backend locally (see [developer guide](DEVELOPMENT.md)).

Session cookies must be retained for owned resources. Dataset and document IDs are checked against the active session; clients should not assume a resource is accessible just because its ID is known. Requests may be rejected for invalid input, unavailable resources, excessive quota or rate limits.

| Area | Method | Path |
|---|---|---|
| System | GET | `/health`, `/providers/status`, `/metrics`, `/quota`, `/feedback/wrong` |
| System | POST | `/providers/reconnect` |
| Datasets | GET | `/datasets` |
| Datasets | POST | `/datasets/upload`, `/datasets/sample`, `/datasets/pdf/preview`, `/datasets/pdf/confirm` |
| Dataset | GET | `/datasets/{dataset_id}/schema`, `/datasets/{dataset_id}/preview`, `/datasets/{dataset_id}/quality` |
| Dataset | PUT | `/datasets/{dataset_id}/relationships` |
| Dataset | DELETE | `/datasets/{dataset_id}` |
| Queries | POST | `/datasets/{dataset_id}/ask`, `/datasets/{dataset_id}/clarify`, `/datasets/{dataset_id}/feedback` |
| Queries | GET | `/datasets/{dataset_id}/history`, `/datasets/{dataset_id}/conversation`, `/datasets/{dataset_id}/export/{history_id}` |
| Business glossary | GET / POST | `/datasets/{dataset_id}/glossary` |
| Business glossary | PUT / DELETE | `/datasets/{dataset_id}/glossary/{entry_id}` |
| Study documents | GET / POST | `GET /study`, `POST /study/upload` |
| Study documents | GET / DELETE | `/study/{doc_id}` |
| Study tools | POST | `/study/{doc_id}/generate` |
| Study tools | GET / POST | `/study/{doc_id}/glossary` |
| Study tools | DELETE | `/study/{doc_id}/glossary/{entry_id}` |
| Study tools | GET | `/study/{doc_id}/export` |
| Tutor | POST | `/study/chat` |
| Tutor | GET / POST / DELETE | `/study/{doc_id}/chat` |
| Practice | POST | `/practice/{doc_id}/generate` |
| Accounts | POST | `/auth/register`, `/auth/login`, `/auth/google`, `/auth/logout` |
| Accounts | GET | `/auth/me`, `/auth/data-summary` |
| Accounts | DELETE | `/auth/data`, `/auth/me` |

## Practice request example

With a valid owned document ID, send the following JSON to `POST /practice/{doc_id}/generate`:

```json
{
  "count": 10,
  "difficulty": "standard",
  "topic": "Boolean algebra"
}
```

The response identifies MCQ or recall mode, requested count, actual questions, selected section count and a notice about coverage or fallback. Scoring occurs in the browser. See [Practice Centre](PRACTICE_CENTRE.md) for storage and limits.

## Source of truth

- [API routes](../backend/app/api/)
- [Pydantic models](../backend/app/models/)
- [Frontend API client](../frontend/src/lib/api.ts)
- [System architecture](architecture.md)
