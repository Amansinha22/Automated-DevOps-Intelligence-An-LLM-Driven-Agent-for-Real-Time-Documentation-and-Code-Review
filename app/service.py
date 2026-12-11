import logging
from datetime import datetime, timezone
from sqlalchemy import select
from app.config import get_settings
from app.database import SessionLocal
from app.models import CommitDocumentation, PullRequestReview, WebhookDelivery
from app.github import GitHubClient
from app.ai import generate_documentation, generate_review
from app.patches import format_patches

logger = logging.getLogger(__name__)




async def process_delivery(delivery_id: str, payload: dict, event: str):
    # BackgroundTasks is a development convenience; replace with durable queues for production.
    with SessionLocal() as db:
        delivery = db.scalar(select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id))
        if not delivery:
            return
        delivery.status = "processing"
        db.commit()
        try:
            repo = payload["repository"]["full_name"]
            async with GitHubClient() as gh:
                if event == "pull_request":
                    pr = payload["pull_request"]
                    number = int(payload["number"])
                    files = await gh.pull_request_files(repo, number)
                    result = await generate_review(repo, number, format_patches(files))
                    db.add(PullRequestReview(delivery_id=delivery_id, repository=repo,
                        pr_number=number, head_sha=pr["head"]["sha"],
                        summary=result.summary, findings=[f.model_dump() for f in result.findings]))
                    db.commit()
                    if get_settings().publish_github_reviews:
                        lines = ["## Automated DevOps Review", result.summary]
                        for f in result.findings:
                            lines.append(f"- **{f.severity}** `{f.file}`: {f.issue} — {f.suggestion}")
                        await gh.publish_review(repo, number, "\n\n".join(lines))
                elif event == "push":
                    if payload.get("deleted"):
                        delivery.status = "ignored"
                        db.commit()
                        return
                    sha = payload.get("after")
                    if not sha or set(sha) == {"0"}:
                        delivery.status = "ignored"
                        db.commit()
                        return
                    commit = await gh.commit_details(repo, sha)
                    result = await generate_documentation(repo, sha,
                        commit.get("commit", {}).get("message", ""), format_patches(commit.get("files", [])))
                    db.add(CommitDocumentation(delivery_id=delivery_id, repository=repo, commit_sha=sha,
                                               markdown=result.markdown))
                    db.commit()
            delivery.status = "completed"
            delivery.error = None
        except Exception as exc:
            logger.exception("Processing failed for delivery %s", delivery_id)
            db.rollback()
            delivery.status = "failed"
            delivery.error = str(exc)[:1000]
        finally:
            delivery.finished_at = datetime.now(timezone.utc)
            db.commit()
