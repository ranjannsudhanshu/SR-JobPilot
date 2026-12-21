from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db import Base, engine
from app import models

from app.api.jobs import router as jobs_router
from app.api.auth import router as auth_router
from app.api.profile import router as profile_router
from app.api.resume import router as resume_router
from app.api.automation import router as automation_router
from app.api.account import router as account_router
from app.api.reporting import router as reporting_router
from app.api.agent import router as agent_router
from app.api.career_profiles import router as career_profiles_router
from app.api.career_tools import router as career_tools_router
from app.api.admin import router as admin_router
from app.core.rate_limit import rate_limit_middleware
from app.db_migrations import run_additive_migrations


Base.metadata.create_all(bind=engine)
run_additive_migrations()


app = FastAPI(
    title=settings.app_name,
    version="0.6.0",
    description="AI job discovery, Gmail job intake and user-approved application workflow.",
)

app.middleware("http")(rate_limit_middleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(resume_router)
app.include_router(automation_router)
app.include_router(account_router)
app.include_router(reporting_router)
app.include_router(agent_router)
app.include_router(career_profiles_router)
app.include_router(career_tools_router)
app.include_router(admin_router)


@app.get("/")
def root():
    return {
        "app": settings.app_name,
        "status": "running",
        "phase": "personal-ai-career-agent",
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "database": "configured",
        "features": ["authentication", "resume-analysis", "multi-source-job-discovery", "gmail-job-intake", "hr-reply-classification", "daily-reports", "follow-up-reminders", "cloud-agent-settings", "multi-career-profiles", "profile-linked-resumes", "ats-check", "skill-gap-analysis", "cover-letter-templates", "interview-question-bank", "job-scam-screening", "salary-source-research", "user-approved-gmail-replies", "shared-redis-rate-limits", "configurable-ai-career-copilot"],
    }
