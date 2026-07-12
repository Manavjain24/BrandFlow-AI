import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api.v1.router import api_router
from app.core.errors import register_error_handlers
from app.core.rate_limit import limiter
from app.core.settings import settings

# Application loggers (e.g. the console email provider) must be visible;
# uvicorn only configures its own loggers.
logging.basicConfig(level=logging.INFO)

APP_VERSION = "0.2.0"

app = FastAPI(
    title="BrandFlow AI API",
    version=APP_VERSION,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
)

app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)


@app.exception_handler(RateLimitExceeded)
async def handle_rate_limit(request, exc: RateLimitExceeded) -> JSONResponse:  # noqa: ANN001
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "Too many requests; please try again shortly",
                "details": {"limit": str(exc.detail)},
            }
        },
    )


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Liveness probe — used by Render health checks and the web skeleton page."""
    return {"status": "ok", "service": "brandflow-api", "version": APP_VERSION}


app.include_router(api_router, prefix="/api/v1")
