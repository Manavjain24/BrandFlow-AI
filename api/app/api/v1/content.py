import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.deps import BrandMemberCtx, ContentCtx, DbSession
from app.core.errors import NotFoundError, UnauthorizedError
from app.models import MediaAttachment
from app.models.enums import ContentStatus, ContentType
from app.schemas.content import (
    AssigneesUpdateRequest,
    AttachmentResponse,
    ContentCreateRequest,
    ContentDetailResponse,
    ContentListResponse,
    ContentSummaryResponse,
    ContentUpdateRequest,
)
from app.services import content_service
from app.services.storage import (
    StoragePort,
    get_storage,
    signed_media_url,
    verify_media_token,
)

brand_content_router = APIRouter(prefix="/brands/{brand_id}/content", tags=["content"])
content_router = APIRouter(prefix="/content", tags=["content"])
media_router = APIRouter(prefix="/media", tags=["content"])

Storage = Annotated[StoragePort, Depends(get_storage)]


@brand_content_router.post("", response_model=ContentDetailResponse, status_code=201)
def create_content(
    data: ContentCreateRequest, ctx: BrandMemberCtx, db: DbSession
) -> ContentDetailResponse:
    content = content_service.create_content(db, ctx.brand.id, ctx.user, data)
    return content_service.to_detail(db, content, ctx.membership)


@brand_content_router.get("", response_model=ContentListResponse)
def list_content(
    ctx: BrandMemberCtx,
    db: DbSession,
    status_filter: Annotated[ContentStatus | None, Query(alias="status")] = None,
    content_type: Annotated[ContentType | None, Query(alias="type")] = None,
    assigned_to_me: Annotated[bool, Query()] = False,
    sort: Annotated[str, Query(pattern="^(priority|updated|created|expiry)$")] = "priority",
    include_expired: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ContentListResponse:
    return content_service.list_content(
        db,
        ctx.brand.id,
        status=status_filter,
        content_type=content_type,
        assignee_id=ctx.user.id if assigned_to_me else None,
        sort=sort,
        include_expired=include_expired,
        limit=limit,
        offset=offset,
    )


@brand_content_router.get("/escalations", response_model=list[ContentSummaryResponse])
def list_escalations(ctx: BrandMemberCtx, db: DbSession) -> list[ContentSummaryResponse]:
    """Trend content nearing expiry that still needs action (FR-TREND-4)."""
    return content_service.list_escalations(db, ctx.brand.id)


@content_router.get("/{content_id}", response_model=ContentDetailResponse)
def get_content(ctx: ContentCtx, db: DbSession) -> ContentDetailResponse:
    return content_service.to_detail(db, ctx.content, ctx.membership)


@content_router.patch("/{content_id}", response_model=ContentDetailResponse)
def update_content(
    data: ContentUpdateRequest, ctx: ContentCtx, db: DbSession
) -> ContentDetailResponse:
    content = content_service.update_content(db, ctx.content, ctx.membership, data)
    return content_service.to_detail(db, content, ctx.membership)


@content_router.delete("/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_content(ctx: ContentCtx, db: DbSession) -> None:
    content_service.soft_delete(db, ctx.content, ctx.membership)


@content_router.put("/{content_id}/assignees", response_model=ContentDetailResponse)
def set_assignees(
    data: AssigneesUpdateRequest, ctx: ContentCtx, db: DbSession
) -> ContentDetailResponse:
    content_service.set_assignees(db, ctx.content, ctx.membership, data.user_ids)
    return content_service.to_detail(db, ctx.content, ctx.membership)


# ---------------------------------------------------------------- attachments

@content_router.post(
    "/{content_id}/attachments", response_model=AttachmentResponse, status_code=201
)
def upload_attachment(
    file: UploadFile, ctx: ContentCtx, db: DbSession, storage: Storage
) -> AttachmentResponse:
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    attachment = content_service.add_attachment(
        db,
        storage,
        ctx.content,
        ctx.membership,
        file_name=file.filename or "upload",
        mime_type=file.content_type or "application/octet-stream",
        size_bytes=size,
        stream=file.file,
    )
    return AttachmentResponse(
        id=attachment.id,
        file_name=attachment.file_name,
        mime_type=attachment.mime_type,
        size_bytes=attachment.size_bytes,
        url=signed_media_url(attachment.id),
        created_at=attachment.created_at,
    )


@content_router.delete(
    "/{content_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_attachment(
    attachment_id: uuid.UUID, ctx: ContentCtx, db: DbSession, storage: Storage
) -> None:
    content_service.remove_attachment(db, storage, ctx.content, ctx.membership, attachment_id)


# ---------------------------------------------------------------- signed media

@media_router.get("/{attachment_id}")
def serve_media(
    attachment_id: uuid.UUID,
    exp: int,
    sig: str,
    db: DbSession,
    storage: Storage,
) -> StreamingResponse:
    """Streams a file when the HMAC token is valid — no session required, so
    <img> tags work; expiry keeps links short-lived (SEC-8)."""
    if not verify_media_token(attachment_id, exp, sig):
        raise UnauthorizedError("Media link is invalid or has expired")
    attachment = db.get(MediaAttachment, attachment_id)
    if attachment is None:
        raise NotFoundError("Media not found")
    stream = storage.open(attachment.storage_path)
    return StreamingResponse(stream, media_type=attachment.mime_type)
