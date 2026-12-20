"""FastAPI application entrypoint for Digital Bar Election System (DBES)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin.router import router as admin_router
from app.advocates.router import router as advocates_router
from app.appeals.router import router as appeals_router
from app.audit.router import router as audit_router
from app.auth.router import router as auth_router
from app.candidates.router import router as candidates_router
from app.complaints.router import router as complaints_router
from app.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.i18n import DEMO_DISCLAIMER
from app.core.middleware import SecurityAndScopeMiddleware
from app.database import check_database_health
from app.elections.router import router as elections_router
from app.eligibility.router import router as eligibility_router
from app.jurisdictions.router import router as jurisdictions_router
from app.nominations.router import router as nominations_router
from app.notifications.router import router as notifications_router
from app.public.router import router as public_router
from app.reporting.router import router as reporting_router
from app.results.router import router as results_router
from app.scrutiny.router import router as scrutiny_router
from app.simulations.router import router as simulations_router
from app.users.router import router as users_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.dbes_app_name,
        version="0.1.0-demo",
        description=(
            "Digital Bar Election System (DBES) API — Fictional Election Administration & "
            "Transparency Demonstration Platform (No Live Voting)."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    cors_regex = (
        r"^https?://(127\.0\.0\.1|localhost|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$"
        if settings.dbes_environment == "development_demo"
        else None
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=cors_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    )
    app.add_middleware(SecurityAndScopeMiddleware)
    register_exception_handlers(app)

    @app.get("/api/v1/health", tags=["Health"])
    def health():
        return {
            "status": "ok",
            "service": "dbes-backend",
            "environment": settings.dbes_environment,
            "demo_mode": True,
            "live_voting_enabled": False,
            "disclaimer": DEMO_DISCLAIMER,
        }

    @app.get("/api/v1/health/ready", tags=["Health"])
    def health_ready():
        ok, msg = check_database_health()
        return {
            "status": "ready" if ok else "degraded",
            "database_ok": ok,
            "database_detail": msg,
            "demo_mode": True,
            "live_voting_enabled": False,
        }

    for router in (
        auth_router,
        users_router,
        advocates_router,
        jurisdictions_router,
        elections_router,
        eligibility_router,
        candidates_router,
        nominations_router,
        scrutiny_router,
        complaints_router,
        appeals_router,
        notifications_router,
        audit_router,
        results_router,
        reporting_router,
        admin_router,
        public_router,
        simulations_router,
    ):
        app.include_router(router, prefix="/api/v1")

    return app


app = create_app()
