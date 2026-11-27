import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("ENVIRONMENT", "test")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
import models
from auth import get_password_hash

# Single shared StaticPool in-memory SQLite DB
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    # Pre-seed users
    admin = models.User(
        id="usr_admin_1",
        email="admin@exam.edu",
        full_name="System Administrator",
        hashed_password=get_password_hash("Admin123!"),
        role="admin",
        is_active=True,
    )
    examiner = models.User(
        id="usr_examiner_1",
        email="examiner@exam.edu",
        full_name="Dr. Sarah Connor",
        hashed_password=get_password_hash("Examiner123!"),
        role="examiner",
        is_active=True,
    )
    examiner2 = models.User(
        id="usr_examiner_2",
        email="examiner2@exam.edu",
        full_name="Prof. Alan Turing",
        hashed_password=get_password_hash("Examiner123!"),
        role="examiner",
        is_active=True,
    )
    candidate = models.User(
        id="usr_cand_1",
        email="candidate@exam.edu",
        full_name="Alice Smith",
        hashed_password=get_password_hash("Candidate123!"),
        role="candidate",
        is_active=True,
    )
    deactivated_candidate = models.User(
        id="usr_cand_deactivated",
        email="deactivated@exam.edu",
        full_name="Inactive Student",
        hashed_password=get_password_hash("Candidate123!"),
        role="candidate",
        is_active=False,
    )
    db.add_all([admin, examiner, examiner2, candidate, deactivated_candidate])
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)
