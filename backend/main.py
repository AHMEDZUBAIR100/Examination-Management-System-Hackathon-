from datetime import datetime, timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
import models
import auth as auth_core
from routers import auth, admin, questions, exams, attempts, grading


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Validate auth/JWT configuration on startup
    auth_core.validate_jwt_configuration()
    # Initialize database tables on startup
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Secure Examination Management System API",
    version="2.0.0",
    description="Backend API for Examination Management System",
    lifespan=lifespan,
)

# CORS Configuration
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r".*",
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

# Also mount under /api/v1 prefix for full frontend/client compatibility
app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(questions.router, prefix="/api/v1")
app.include_router(exams.router, prefix="/api/v1")
app.include_router(attempts.router, prefix="/api/v1")
app.include_router(grading.router, prefix="/api/v1")
