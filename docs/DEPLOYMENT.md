# Deployment and operations

[← Project overview](../README.md) · [Open AskMyData](https://askmydata-app.vercel.app/)

## Live service

The public application already runs on Vercel and Render. These are maintainer instructions, not end-user setup steps.

The project is designed for a free-tier deployment, with no paid database or embedding service required.

| Component | URL / configuration |
|---|---|
| Public frontend | [askmydata-app.vercel.app](https://askmydata-app.vercel.app/) |
| Render bundled web/API service | [askmydata-sai.onrender.com](https://askmydata-sai.onrender.com/) |
| Deployment branch | `deploy-askmydata` |
| Repository default branch | `main` |
| Infrastructure definitions | [render.yaml](../render.yaml), [Dockerfile](../Dockerfile), [deploy.sh](../deploy.sh) |

### Render

The Blueprint uses a free Docker web service. The multi-stage Docker build compiles the Next.js UI and packages the Python API. The startup script launches FastAPI on loopback and Next.js on the public service port, with same-origin `/api/v1` rewriting. Configure the Gemini key and a strong session secret as backend-only environment values. The service health check is `/api/v1/health`.

The checked-in Blueprint disables startup AI pings to avoid startup delays, enables background recovery and sets conservative free-tier model/session budgets. Actual environment settings may be adjusted in the Render dashboard; do not commit real credentials. Free hosting may sleep, has resource constraints and does not provide durable local SQLite storage across restarts/redeploys.

### Vercel

For a new Vercel deployment, import the repository with root directory `frontend`, Next.js framework and production branch `deploy-askmydata`. Set:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | /api/v1 |
| `BACKEND_URL` | https://askmydata-sai.onrender.com |

The [Next.js configuration](../frontend/next.config.ts) proxies API calls to Render through a same-origin frontend path, so the browser does not require an API key. The local environment uses the localhost API by default. Do not include credentials in `NEXT_PUBLIC_*` values.

After deployment, check the health endpoint, sample data upload/query, glossary reuse, Study Corner source-based upload, practice and account/session behavior. Check the deployed commit in the hosting dashboard when diagnosing stale features. A successful build alone does not guarantee Gemini or every live interaction works.

## Release process

1. Work on a separate feature branch. Test locally or with CI.
2. Open a pull request into `main` and wait for backend and frontend checks.
3. Synchronize the deployment branch without force-pushing. Vercel and Render build from `deploy-askmydata`.
4. Inspect the provider dashboards and verify the public application. Check the health endpoint before diagnosing AI errors.
5. For a failed build, investigate the logs and use a known-good deployment or revert the offending commit. Do not change unrelated environment values to fix a documentation-only release.

See [developer guide](DEVELOPMENT.md) for environment configuration and [evaluation](EVALUATION.md) for test commands.
