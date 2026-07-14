import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import BrandManagerCtx, BrandMemberCtx, DbSession
from app.core.errors import AppError
from app.schemas.activity import ActivityListResponse
from app.schemas.analytics import AnalyticsResponse
from app.services import activity_service, analytics_service

router = APIRouter(prefix="/brands/{brand_id}", tags=["analytics"])


@router.get("/analytics", response_model=AnalyticsResponse)
def get_analytics(
    ctx: BrandMemberCtx,
    db: DbSession,
    period: Annotated[int, Query()] = 30,
) -> AnalyticsResponse:
    if period not in analytics_service.ALLOWED_PERIODS:
        raise AppError("Period must be 7, 30, or 90 days")
    return analytics_service.get_analytics(db, ctx.brand.id, period)


@router.get("/activity", response_model=ActivityListResponse)
def list_activity(
    ctx: BrandManagerCtx,  # managers/admins only — creators get 403 (FR-LOG-2)
    db: DbSession,
    actor_id: Annotated[uuid.UUID | None, Query()] = None,
    action: Annotated[str | None, Query(max_length=60)] = None,
    cursor: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ActivityListResponse:
    return activity_service.list_activity(
        db, ctx.brand.id, actor_id=actor_id, action=action, cursor=cursor, limit=limit
    )
