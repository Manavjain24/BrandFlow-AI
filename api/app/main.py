from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.settings import settings

APP_VERSION = "0.1.0"

app = FastAPI(
    title="BrandFlow AI API",
    version=APP_VERSION,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Liveness probe — used by Render health checks and the web skeleton page."""
    return {"status": "ok", "service": "brandflow-api", "version": APP_VERSION}


app.include_router(api_router, prefix="/api/v1")
