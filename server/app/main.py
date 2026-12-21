from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import settings
from app.db import Base, engine
from app import models
from app.api.jobs import router as jobs_router
from app.api.auth import router as auth_router
from app.api.profile import router as profile_router
from app.api.resume import router as resume_router
from app.api.automation import router as automation_router
from app.api.application_assist import router as application_assist_router
from app.api.account import router as account_router
from app.api.reporting import router as reporting_router
from app.api.agent import router as agent_router
from app.api.career_profiles import router as career_profiles_router
from app.api.career_tools import router as career_tools_router
from app.api.admin import router as admin_router
from app.core.rate_limit import rate_limit_middleware
from app.db_migrations import run_additive_migrations
from app.services.resumes import UPLOAD_DIR, probe_upload_storage

Base.metadata.create_all(bind=engine)
run_additive_migrations()

app = FastAPI(title=settings.app_name, version="0.8.0", description="AI job discovery, ATS-aware application autofill assistance and user-controlled submission workflow.")
app.middleware("http")(rate_limit_middleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

for router in (jobs_router, auth_router, profile_router, resume_router, automation_router, application_assist_router, account_router, reporting_router, agent_router, career_profiles_router, career_tools_router, admin_router):
    app.include_router(router)


@app.get("/")
def root():
    return {"app": settings.app_name, "status": "running", "phase": "personal-ai-career-agent"}


@app.get("/api/health")
def health():
    return {"status": "healthy", "database": "configured", "features": ["authentication", "resume-analysis", "multi-source-job-discovery", "gmail-job-intake", "hr-reply-classification", "daily-reports", "follow-up-reminders", "cloud-agent-settings", "multi-career-profiles", "profile-linked-resumes", "ats-check", "ats-application-autofill-assist", "skill-gap-analysis", "cover-letter-templates", "interview-question-bank", "job-scam-screening", "salary-source-research", "user-approved-gmail-replies", "shared-redis-rate-limits", "configurable-ai-career-copilot"]}


@app.get("/api/health/ready")
def readiness():
    """Deployment preflight. Never returns credentials or secret values."""
    production = settings.app_env.lower() == "production"
    checks = {}
    blocking = []
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = {"ok": True, "engine": engine.dialect.name}
    except Exception:
        checks["database"] = {"ok": False, "engine": engine.dialect.name}
        blocking.append("database_connection")

    durable_database = engine.dialect.name in ("postgresql", "postgres")
    checks["production_database"] = {"ok": durable_database, "configured": engine.dialect.name}
    if production and not durable_database:
        blocking.append("production_requires_postgresql")

    strong_jwt = len(settings.jwt_secret or "") >= 32
    checks["jwt_secret"] = {"ok": strong_jwt, "message": "Configured" if strong_jwt else "Use a unique secret of at least 32 characters."}
    if not strong_jwt:
        blocking.append("weak_jwt_secret")

    valid_cors = bool(settings.cors_origins) and "*" not in settings.cors_origins
    checks["cors"] = {"ok": valid_cors, "origin_count": len(settings.cors_origins)}
    if production and not valid_cors:
        blocking.append("production_cors_not_configured")

    smtp_ready = all((settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.smtp_from_email))
    checks["email_verification"] = {"ok": smtp_ready, "required_for_production_signup": production}
    checks["shared_rate_limit"] = {"ok": bool(settings.redis_url), "mode": "redis" if settings.redis_url else "process_local"}
    checks["gmail_oauth"] = {"ok": all((settings.gmail_client_id, settings.gmail_client_secret, settings.gmail_redirect_uri, settings.gmail_token_encryption_key))}
    checks["ai_copilot"] = {"ok": bool(settings.ai_api_key)}

    storage_round_trip = probe_upload_storage(UPLOAD_DIR)
    persistent_storage = bool(settings.resume_storage_persistent and settings.resume_upload_dir and storage_round_trip)
    checks["resume_storage"] = {
        "ok": persistent_storage,
        "mode": "persistent_volume" if persistent_storage else "local_or_unverified_disk",
        "writable": storage_round_trip,
        "read_write_probe": storage_round_trip,
        "persistence_configured": bool(settings.resume_storage_persistent and settings.resume_upload_dir),
    }
    if production and not persistent_storage:
        blocking.append("persistent_resume_storage_required")
    if production and not smtp_ready:
        blocking.append("production_email_delivery_required")
        checks["email_verification"]["warning"] = "Public signup and account recovery require working SMTP delivery."
    if production and not settings.redis_url:
        checks["shared_rate_limit"]["warning"] = "Limits are process-local; configure Redis before multiple API replicas."

    ready = not blocking
    payload = {"status": "ready" if ready else "not_ready", "environment": settings.app_env, "checks": checks, "blocking_issues": blocking, "note": "No credentials, tokens, connection strings or secret values are exposed."}
    return JSONResponse(status_code=200 if ready else 503, content=payload)
