import pytest
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
import models
from auth import get_password_hash

# Use StaticPool with in-memory SQLite DB so all sessions share the same db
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
    candidate = models.User(
        id="usr_cand_1",
        email="candidate@exam.edu",
        full_name="Alice Smith",
        hashed_password=get_password_hash("Candidate123!"),
        role="candidate",
        is_active=True,
    )
    db.add_all([admin, examiner, candidate])
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


def get_token(email: str, password: str) -> str:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "server_now" in data


def test_cors_headers():
    res = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_auth_login_and_me():
    token = get_token("examiner@exam.edu", "Examiner123!")
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == "examiner@exam.edu"
    assert data["role"] == "examiner"


def test_deactivated_user_cannot_login():
    db = TestingSessionLocal()
    user = db.query(models.User).filter(models.User.email == "candidate@exam.edu").first()
    user.is_active = False
    db.commit()
    db.close()

    res = client.post("/auth/login", json={"email": "candidate@exam.edu", "password": "Candidate123!"})
    assert res.status_code == 403
    assert "deactivated" in res.json()["detail"].lower()


def test_rbac_admin_routes():
    admin_token = get_token("admin@exam.edu", "Admin123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    # Candidate forbidden from /admin/users
    res_cand = client.get("/admin/users", headers={"Authorization": f"Bearer {candidate_token}"})
    assert res_cand.status_code == 403

    # Admin allowed
    res_admin = client.get("/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_admin.status_code == 200
    assert len(res_admin.json()) == 3


def test_admin_users_crud_and_activation_toggle():
    admin_token = get_token("admin@exam.edu", "Admin123!")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Create user
    res_create = client.post(
        "/admin/users",
        json={
            "email": "new_examiner@exam.edu",
            "full_name": "Prof. Charles Xavier",
            "role": "examiner",
            "password": "Password123!",
            "is_active": True,
        },
        headers=headers,
    )
    assert res_create.status_code == 201
    new_user = res_create.json()
    new_user_id = new_user["id"]
    assert new_user["email"] == "new_examiner@exam.edu"
    assert new_user["role"] == "examiner"

    # Toggle activation (deactivate)
    res_deactivate = client.patch(
        f"/admin/users/{new_user_id}",
        json={"is_active": False},
        headers=headers,
    )
    assert res_deactivate.status_code == 200
    assert res_deactivate.json()["is_active"] is False

    # Delete user
    res_delete = client.delete(f"/admin/users/{new_user_id}", headers=headers)
    assert res_delete.status_code == 200
    assert res_delete.json()["deleted"] is True


def test_questions_crud_and_validation():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")
    examiner_headers = {"Authorization": f"Bearer {examiner_token}"}

    # Candidate forbidden from /questions
    res_cand = client.get("/questions", headers={"Authorization": f"Bearer {candidate_token}"})
    assert res_cand.status_code == 403

    # Invalid question creation (single_mcq with only 1 option)
    res_invalid = client.post(
        "/questions",
        json={
            "topic": "Algorithms",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "Test invalid",
            "options": [{"id": "opt_1", "text": "Option 1"}],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
        },
        headers=examiner_headers,
    )
    assert res_invalid.status_code == 422

    # Valid question creation: single_mcq
    res_create = client.post(
        "/questions",
        json={
            "topic": "Algorithms",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "What is the amortized time complexity of appending to a dynamic array?",
            "options": [
                {"id": "opt_1", "text": "O(1)"},
                {"id": "opt_2", "text": "O(n)"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Amortizes to O(1).",
        },
        headers=examiner_headers,
    )
    assert res_create.status_code == 201
    q1 = res_create.json()
    assert q1["topic"] == "Algorithms"
    assert q1["correct_option_ids"] == ["opt_1"]

    # Valid question creation: written
    res_written = client.post(
        "/questions",
        json={
            "topic": "Distributed Systems",
            "difficulty": "hard",
            "question_type": "written",
            "prompt": "Explain Raft consensus.",
            "marks": 5.0,
            "negative_marks": 0.0,
        },
        headers=examiner_headers,
    )
    assert res_written.status_code == 201
    assert res_written.json()["options"] == []
    assert res_written.json()["correct_option_ids"] == []

    # Update question
    res_update = client.put(
        f"/questions/{q1['id']}",
        json={"marks": 3.0, "topic": "Advanced Algorithms"},
        headers=examiner_headers,
    )
    assert res_update.status_code == 200
    assert res_update.json()["marks"] == 3.0
    assert res_update.json()["topic"] == "Advanced Algorithms"


def test_exams_crud_enrollment_and_lifecycle():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    # 1. Create Question
    res_q = client.post(
        "/questions",
        json={
            "topic": "Databases",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "What does SQL stand for?",
            "options": [
                {"id": "opt_1", "text": "Structured Query Language"},
                {"id": "opt_2", "text": "Simple Query Language"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 4.0,
            "negative_marks": 1.0,
        },
        headers=headers,
    )
    qid = res_q.json()["id"]

    now = datetime.now(timezone.utc)
    start_time = (now - timedelta(hours=1)).isoformat()
    end_time = (now + timedelta(hours=2)).isoformat()

    # 2. Create Exam without questions initially
    res_exam_empty = client.post(
        "/exams",
        json={
            "title": "Database Systems Midterm",
            "instructions": "Answer carefully.",
            "start_time": start_time,
            "end_time": end_time,
            "duration_minutes": 60,
            "question_ids": [],
            "enrolled_candidate_ids": [],
        },
        headers=headers,
    )
    assert res_exam_empty.status_code == 201
    exam_id = res_exam_empty.json()["id"]
    assert res_exam_empty.json()["status"] == "draft"

    # 3. Validation: Cannot publish exam with 0 questions
    res_pub_fail = client.post(f"/exams/{exam_id}/publish", headers=headers)
    assert res_pub_fail.status_code == 400
    assert "0 questions" in res_pub_fail.json()["detail"]

    # 4. Attach question and update exam
    res_update = client.patch(
        f"/exams/{exam_id}",
        json={"question_ids": [qid]},
        headers=headers,
    )
    assert res_update.status_code == 200
    assert res_update.json()["total_marks"] == 4.0
    assert res_update.json()["question_count"] == 1

    # 5. Enroll Candidate via POST /exams/{id}/enroll
    res_enroll = client.post(
        f"/exams/{exam_id}/enroll",
        json={"emails": ["candidate@exam.edu"]},
        headers=headers,
    )
    assert res_enroll.status_code == 200
    assert res_enroll.json()["enrolled_count"] == 1
    assert "usr_cand_1" in res_enroll.json()["enrolled_candidate_ids"]

    # 6. Candidate view before publish: should not see draft exam
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")
    cand_headers = {"Authorization": f"Bearer {candidate_token}"}
    res_cand_exams = client.get("/exams", headers=cand_headers)
    assert res_cand_exams.status_code == 200
    assert len(res_cand_exams.json()) == 0

    # 7. Publish Exam -> Status transitions to 'ongoing' because start_time <= now <= end_time
    res_pub = client.post(f"/exams/{exam_id}/publish", headers=headers)
    assert res_pub.status_code == 200
    assert res_pub.json()["status"] == "ongoing"

    # 8. Candidate view after publish: sees enrolled exam with availability_status
    res_cand_exams_after = client.get("/exams", headers=cand_headers)
    assert res_cand_exams_after.status_code == 200
    assert len(res_cand_exams_after.json()) == 1
    cand_exam = res_cand_exams_after.json()[0]
    assert cand_exam["id"] == exam_id
    assert cand_exam["availability_status"] == "available_now"
    # Ensure correct_option_ids is never exposed to candidate
    assert "correct_option_ids" not in cand_exam
    if cand_exam.get("questions"):
        for q in cand_exam["questions"]:
            assert "correct_option_ids" not in q
