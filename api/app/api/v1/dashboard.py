from fastapi import APIRouter

from app.api.deps import BrandMemberCtx, DbSession
from app.schemas.dashboard import DashboardResponse
from app.services import dashboard_service

router = APIRouter(prefix="/brands/{brand_id}/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResponse)
def get_dashboard(ctx: BrandMemberCtx, db: DbSession) -> DashboardResponse:
    return dashboard_service.get_dashboard(db, ctx.brand.id, ctx.membership, ctx.user.id)
