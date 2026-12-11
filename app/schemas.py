from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class Finding(BaseModel):
    severity: str = Field(description="critical, high, medium, or low")
    file: str
    line: int | None = None
    issue: str
    suggestion: str


class ReviewResult(BaseModel):
    summary: str
    findings: list[Finding]


class DocumentationResult(BaseModel):
    markdown: str


class DeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    delivery_id: str
    event: str
    action: str | None
    repository: str
    status: str
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    repository: str
    pr_number: int
    head_sha: str
    summary: str
    findings: list[Finding]
    created_at: datetime


class CommitDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    repository: str
    commit_sha: str
    markdown: str
    created_at: datetime
