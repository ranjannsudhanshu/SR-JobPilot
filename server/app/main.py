
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db import Base, engine
from app import models

from app.api.jobs import router as jobs_router
from app.api.auth import router as auth_router
from app.api.profile import router as profile_router
from app.api.resume import router as resume_router


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description="Multi-user AI Job Discovery and Application Platform",
)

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


@app.get("/")
def root():
    return {
        "app": settings.app_name,
        "status": "running",
        "phase": "resume-intelligence",
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "database": "configured",
    }
