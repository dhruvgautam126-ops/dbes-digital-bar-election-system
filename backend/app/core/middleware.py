"""HTTP security headers, request ID tracing, rate limiting, and non-voting safeguards."""

import re
import uuid

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter

_GLOBAL_LIMITER = SlidingWindowRateLimiter(
    max_requests=get_settings().dbes_rate_limit_per_minute,
    window_seconds=60,
)

FORBIDDEN_VOTING_PATTERN = re.compile(r"/(vote|cast-ballot|ballots|live-voting)(?:/|$)")


class SecurityAndScopeMiddleware(BaseHTTPMiddleware):
    """Injects security headers, enforces rate limits, and blocks live-voting paths."""

    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        lowered_path = request.url.path.lower()
        if FORBIDDEN_VOTING_PATTERN.search(lowered_path):
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={
                    "error": {
                        "code": "out_of_scope_live_voting_prohibited",
                        "message": "Live voting and ballot casting endpoints are prohibited in DBES scope.",
                        "request_id": request_id,
                    }
                },
            )

        client_ip = request.client.host if request.client else "unknown"
        if not lowered_path.endswith("/health") and not lowered_path.endswith("/health/ready"):
            allowed, remaining = _GLOBAL_LIMITER.check_and_record(f"ip:{client_ip}")
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": "Too many requests. Please retry shortly.",
                            "request_id": request_id,
                        }
                    },
                    headers={"Retry-After": "60"},
                )
        else:
            remaining = get_settings().dbes_rate_limit_per_minute

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-DBES-Demo-Mode"] = "fictional_demonstration_only"
        if not lowered_path.startswith("/api/v1/public"):
            response.headers["Cache-Control"] = "no-store"
        return response
