"""Rate limiting for sensitive endpoints (SEC-3).

In-memory storage is sufficient for a single Render instance; a Redis
storage URL can be passed to Limiter if the API ever scales out.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.settings import settings

limiter = Limiter(key_func=get_remote_address, enabled=settings.rate_limit_enabled)

LOGIN_LIMIT = "10/minute"
SIGNUP_LIMIT = "5/minute"
FORGOT_PASSWORD_LIMIT = "5/15minutes"
RESET_PASSWORD_LIMIT = "10/15minutes"
