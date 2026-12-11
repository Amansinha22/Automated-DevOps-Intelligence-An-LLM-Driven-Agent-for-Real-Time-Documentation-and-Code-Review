# Automated DevOps Intelligence

A runnable **FastAPI + PostgreSQL + GitHub Webhooks + LangChain** MVP that creates AI reviews for pull requests and Markdown documentation for pushed commits.

## What happens

```text
GitHub pull_request / push webhook
           |
           v
FastAPI signature verification (HMAC SHA-256) + delivery deduplication
           |
           v
Background processing --> GitHub REST API (changed file patches)
           |                         |
           +-------------------------+
           v
LangChain + OpenAI LLM
           |
           +--> pull_request_reviews (findings, severity, suggestions)
           +--> commit_documentation (Markdown explanation)
           |
           v
PostgreSQL --> FastAPI GET endpoints / Swagger UI
           |
           +--> optional GitHub PR issue comment (opt-in only)
```

## Setup (Docker)

1. Copy `.env.example` to `.env`.
2. Set `GITHUB_WEBHOOK_SECRET` to a **long random string**, `OPENAI_API_KEY` to your LLM API key, and `GITHUB_TOKEN` to a GitHub token with access to the repository. Keep `.env` secret.
3. Run `docker compose up --build`.
4. Open `http://localhost:8000/docs` (Swagger UI) and `http://localhost:8000/health`.
5. Expose your app with an HTTPS ingress or a temporary tunnel (e.g., ngrok) for GitHub to reach it. **Never use a public HTTP-only webhook endpoint.**
6. Repository Settings → Webhooks → Add webhook:
   - Payload URL: `https://your-domain/webhooks/github`
   - Content type: `application/json`
   - Secret: same value as `GITHUB_WEBHOOK_SECRET`
   - Events: **Pushes** and **Pull requests**.
7. Open or update a PR (opened / synchronized / reopened), or push a commit. Query `/reviews`, `/documentation`, or `/deliveries/<delivery-id>`.

For a private repository the GitHub token requires repository access; PR comments require **Issues: write** permission. Leave `PUBLISH_GITHUB_REVIEWS=false` by default, so all AI comments stay inside PostgreSQL. GitHub's `X-GitHub-Delivery` header identifies a delivery for tracing.

## Local Python development

Start a PostgreSQL database, configure a matching `DATABASE_URL` in `.env` (SQLAlchemy URL uses `postgresql+psycopg://`), then:

```bash
python -m venv .venv
source .venv/bin/activate  # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest -q
```

## REST endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health response |
| POST | `/webhooks/github` | Verified GitHub webhook receiver |
| GET | `/deliveries/{delivery_id}` | Event-processing status and error |
| GET | `/reviews?repository=owner/repo` | Recent PR reviews |
| GET | `/reviews/{review_id}` | Specific PR review |
| GET | `/documentation?repository=owner/repo` | Generated commit docs |
| GET | `/documentation/{doc_id}` | Specific generated Markdown doc |

`/reviews` response example (illustrative):

```json
[
  {
    "id": 1,
    "repository": "acme/api",
    "pr_number": 42,
    "head_sha": "abc123",
    "summary": "Adds a new endpoint but misses input validation.",
    "findings": [{"severity": "medium", "file": "app/routes.py", "line": null,
                  "issue": "Request field is not validated", "suggestion": "Add Pydantic constraints"}],
    "created_at": "2026-11-10T00:00:00Z"
  }
]
```

## Database tables

- **webhook_deliveries:** unique delivery ID, event, repo, processing state and errors.
- **pull_request_reviews:** repository, PR number, head commit, AI summary and structured findings.
- **commit_documentation:** repository, commit SHA and AI-generated Markdown.

## Design notes and limitations

- A **working MVP**, not a production-hardened service. FastAPI BackgroundTasks are *in-process and non-durable*: production needs a queue (SQS/Celery/RQ), retry/dead-letter strategy, worker pool and monitoring.
- Currently documents the **push head commit only**, not every commit in a push. Review analyzes only `MAX_CHANGED_FILES` and `MAX_PATCH_CHARS` of patch text; large diffs are truncated, binary files have no patch. Therefore results can be incomplete.
- `Base.metadata.create_all()` is intended for first-run development; production needs database schema migrations (Alembic).
- GET endpoints have **no authentication** in the MVP. Keep behind a private network or add OAuth/JWT, tenancy and permission checks before exposing them publicly.
- Treat the AI output as **advisory**; do not auto-merge or trust unverified findings. Repository patches are untrusted input and may contain confidential content. Get approval before sending private code to a third-party LLM.
- Webhook verification is enabled only if the secret is configured; otherwise GitHub webhook endpoint returns HTTP 503 (fail closed).
- The job runner uses the configured GitHub token. For broader installations, prefer GitHub App installation tokens over a single long-lived personal token.
- Future features: GitHub Checks API statuses; inline review annotations; Slack alerts; per-repo RAG with pgvector; user dashboard; cost/rate limits; encrypted prompt logs; durable retry workflows.

## Resume bullets (describe as built only after running it yourself)

- Built a webhook-triggered DevOps intelligence backend using FastAPI, LangChain and PostgreSQL to review pull requests and document commit changes.
- Secured GitHub webhook ingestion with HMAC-SHA256 validation and idempotent delivery tracking.
- Integrated GitHub REST APIs for patch extraction and structured LLM feedback, exposing searchable findings and documentation through REST endpoints.
