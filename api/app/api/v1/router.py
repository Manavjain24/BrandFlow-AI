from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.brands import router as brands_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(brands_router)

# Feature routers are mounted here per milestone:
#   M5: content · M6: approvals, comments, versions
#   M7: (extends content) · M8: ai_reviews · M9: dashboard · M10: analytics, activity
