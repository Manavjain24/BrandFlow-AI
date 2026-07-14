import uuid

from fastapi import APIRouter, Request, status

from app.api.deps import ContentCtx, DbSession
from app.core.rate_limit import limiter
from app.schemas.ai_review import AIReviewResponse
from app.schemas.content import ContentDetailResponse
from app.schemas.workflow import (
    ApprovalEventResponse,
    CommentCreateRequest,
    CommentResponse,
    TransitionRequest,
    VersionDetailResponse,
    VersionSummaryResponse,
)
from app.services import ai_review, content_service, workflow_service

AI_REVIEW_RETRY_LIMIT = "10/minute"

router = APIRouter(prefix="/content", tags=["workflow"])


@router.post("/{content_id}/transitions", response_model=ContentDetailResponse)
def transition(
    data: TransitionRequest, ctx: ContentCtx, db: DbSession
) -> ContentDetailResponse:
    """The single write path for every status change (FR-APPR-1/2)."""
    content = workflow_service.perform_transition(db, ctx.content, ctx.membership, data)
    return content_service.to_detail(db, content, ctx.membership)


@router.get("/{content_id}/events", response_model=list[ApprovalEventResponse])
def approval_history(ctx: ContentCtx, db: DbSession) -> list[ApprovalEventResponse]:
    return workflow_service.list_events(db, ctx.content.id)


@router.get("/{content_id}/versions", response_model=list[VersionSummaryResponse])
def versions(ctx: ContentCtx, db: DbSession) -> list[VersionSummaryResponse]:
    return workflow_service.list_versions(db, ctx.content.id)


@router.get("/{content_id}/versions/{version_id}", response_model=VersionDetailResponse)
def version_detail(
    version_id: uuid.UUID, ctx: ContentCtx, db: DbSession
) -> VersionDetailResponse:
    return workflow_service.get_version(db, ctx.content.id, version_id)


@router.get("/{content_id}/ai-review", response_model=AIReviewResponse)
def ai_review_latest(ctx: ContentCtx, db: DbSession) -> AIReviewResponse:
    """Advisory brand review for the content's latest version (FR-AI-1)."""
    return ai_review.get_review_for_content(db, ctx.content.id)


@router.get(
    "/{content_id}/versions/{version_id}/ai-review", response_model=AIReviewResponse
)
def ai_review_for_version(
    version_id: uuid.UUID, ctx: ContentCtx, db: DbSession
) -> AIReviewResponse:
    return ai_review.get_review_for_version(db, ctx.content.id, version_id)


@router.post("/{content_id}/ai-review/retry", response_model=AIReviewResponse)
@limiter.limit(AI_REVIEW_RETRY_LIMIT)
def ai_review_retry(request: Request, ctx: ContentCtx, db: DbSession) -> AIReviewResponse:
    """Re-run the advisory review for the latest version (SEC-3 rate-limited)."""
    return ai_review.retry_review(db, ctx.content.brand_id, ctx.content.id)


@router.get("/{content_id}/comments", response_model=list[CommentResponse])
def comments(ctx: ContentCtx, db: DbSession) -> list[CommentResponse]:
    return workflow_service.list_comments(db, ctx.content.id)


@router.post(
    "/{content_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED
)
def add_comment(
    data: CommentCreateRequest, ctx: ContentCtx, db: DbSession
) -> CommentResponse:
    return workflow_service.add_comment(db, ctx.content, ctx.membership, data.body)
