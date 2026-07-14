from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.brands import router as brands_router
from app.api.v1.content import brand_content_router, content_router, media_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.workflow import router as workflow_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(brands_router)
api_router.include_router(brand_content_router)
api_router.include_router(content_router)
api_router.include_router(media_router)
api_router.include_router(workflow_router)
api_router.include_router(dashboard_router)
api_router.include_router(analytics_router)
