import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.router import api_router
from app.core.errors import register_error_handlers
from app.core.rate_limit import limiter
from app.core.settings import settings

# Baseline hardening headers applied to every response (SEC, defense in depth).
# The API serves only JSON, so a strict, framing-free policy is safe.
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # noqa: ANN001, ANN201
        response = await call_next(request)
        for header, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        # HSTS only in production (behind TLS); it would break plain-HTTP local dev.
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=63072000; includeSubDomains"
            )
        return response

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

app.add_middleware(SecurityHeadersMiddleware)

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
