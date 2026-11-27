import os
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base, SessionLocal
import models
import auth as auth_core
from routers import auth, admin, questions, exams, attempts, grading, monitoring, imports, reports


_db_initialized = False


def ensure_database_ready():
    global _db_initialized
    if _db_initialized:
        return
    auth_core.validate_jwt_configuration()
    Base.metadata.create_all(bind=engine)
    if os.getenv("ENVIRONMENT", "").strip().lower() != "test":
        db = SessionLocal()
        try:
            if db.query(models.User).count() == 0:
                import seed
                seed.seed_database()
        finally:
            db.close()
    _db_initialized = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_database_ready()
    yield


app = FastAPI(
    title="Secure Examination Management System API",
    version="2.0.0",
    description="Backend API for Examination Management System",
    lifespan=lifespan,
)


@app.middleware("http")
async def _ensure_serverless_db_ready(request, call_next):
    if not _db_initialized and os.getenv("ENVIRONMENT", "").strip().lower() != "test":
        ensure_database_ready()
    return await call_next(request)

# CORS Configuration: Explicitly restricted to configured/local frontend origins when credentials are enabled
default_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
env_origins = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "").split(",")
    if o.strip()
]
origins = list(dict.fromkeys(default_origins + env_origins))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|.*\.vercel\.app)(:[0-9]+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "server_now": datetime.now(timezone.utc).isoformat(),
    }


# Mount routers directly at root
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(questions.router)
app.include_router(exams.router)
app.include_router(attempts.router)
app.include_router(grading.router)
app.include_router(monitoring.router)
app.include_router(imports.router)
app.include_router(reports.router)

# Also mount under /api/v1 prefix for full frontend/client compatibility
app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(questions.router, prefix="/api/v1")
app.include_router(exams.router, prefix="/api/v1")
app.include_router(attempts.router, prefix="/api/v1")
app.include_router(grading.router, prefix="/api/v1")
app.include_router(monitoring.router, prefix="/api/v1")
app.include_router(imports.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
