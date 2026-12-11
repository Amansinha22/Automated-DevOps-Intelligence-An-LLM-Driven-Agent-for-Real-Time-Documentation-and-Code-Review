import json
from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import Base, engine, get_db
from app.models import WebhookDelivery, PullRequestReview, CommitDocumentation
from app.schemas import DeliveryOut, ReviewOut, CommitDocOut
from app.service import process_delivery
from app.security import validate_signature


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MVP bootstrap; replace create_all with Alembic migrations in production.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Automated DevOps Intelligence", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}




@app.post("/webhooks/github", status_code=202)
async def github_webhook(request: Request, background_tasks: BackgroundTasks,
                         x_github_event: str | None = Header(default=None),
                         x_github_delivery: str | None = Header(default=None),
                         x_hub_signature_256: str | None = Header(default=None),
                         db: Session = Depends(get_db)):
    secret = get_settings().github_webhook_secret
    if not secret:
        raise HTTPException(503, "GitHub webhook secret is not configured")
    body = await request.body()
    if len(body) > 2_000_000:
        raise HTTPException(413, "Webhook payload too large")
    if not validate_signature(body, x_hub_signature_256, secret):
        raise HTTPException(401, "Invalid webhook signature")
    if not x_github_delivery or len(x_github_delivery) > 255:
        raise HTTPException(400, "Missing or invalid delivery ID")
    try:
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError("Expected JSON object")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid JSON body")
    event = x_github_event or "unknown"
    action = payload.get("action")
    repo = payload.get("repository", {}).get("full_name")
    if not isinstance(repo, str) or not repo or len(repo) > 255:
        raise HTTPException(400, "Missing repository.full_name")
    if event == "pull_request" and action in {"opened", "synchronize", "reopened"}:
        if not isinstance(payload.get("number"), int) or not isinstance(payload.get("pull_request", {}).get("head", {}).get("sha"), str):
            raise HTTPException(400, "Invalid pull request payload")
        should_process = True
    elif event == "push":
        should_process = True
    else:
        should_process = False
    delivery = WebhookDelivery(delivery_id=x_github_delivery, event=event, action=action,
                               repository=repo, status="queued" if should_process else "ignored")
    db.add(delivery)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate", "delivery_id": x_github_delivery}
    if should_process:
        background_tasks.add_task(process_delivery, x_github_delivery, payload, event)
    return {"status": delivery.status, "delivery_id": x_github_delivery}


@app.get("/deliveries/{delivery_id}", response_model=DeliveryOut)
def delivery_detail(delivery_id: str, db: Session = Depends(get_db)):
    result = db.scalar(select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id))
    if result is None:
        raise HTTPException(404, "Delivery not found")
    return result


@app.get("/reviews", response_model=list[ReviewOut])
def reviews(repository: str | None = None, limit: int = Query(20, ge=1, le=100),
            db: Session = Depends(get_db)):
    query = select(PullRequestReview).order_by(PullRequestReview.created_at.desc()).limit(limit)
    if repository:
        query = query.where(PullRequestReview.repository == repository)
    return db.scalars(query).all()


@app.get("/reviews/{review_id}", response_model=ReviewOut)
def review_detail(review_id: int, db: Session = Depends(get_db)):
    result = db.get(PullRequestReview, review_id)
    if result is None:
        raise HTTPException(404, "Review not found")
    return result


@app.get("/documentation", response_model=list[CommitDocOut])
def documentation(repository: str | None = None, limit: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db)):
    query = select(CommitDocumentation).order_by(CommitDocumentation.created_at.desc()).limit(limit)
    if repository:
        query = query.where(CommitDocumentation.repository == repository)
    return db.scalars(query).all()


@app.get("/documentation/{doc_id}", response_model=CommitDocOut)
def documentation_detail(doc_id: int, db: Session = Depends(get_db)):
    result = db.get(CommitDocumentation, doc_id)
    if result is None:
        raise HTTPException(404, "Documentation not found")
    return result
