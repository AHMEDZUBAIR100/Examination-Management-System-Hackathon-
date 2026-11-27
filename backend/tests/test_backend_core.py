import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("ENVIRONMENT", "test")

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
from conftest import engine, TestingSessionLocal, client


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
    assert len(res_admin.json()) == 5

    # Examiner allowed when querying ?role=candidate
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    res_ex_cand = client.get("/admin/users?role=candidate", headers={"Authorization": f"Bearer {examiner_token}"})
    assert res_ex_cand.status_code == 200
    assert all(u["role"] == "candidate" for u in res_ex_cand.json())

    # Examiner forbidden when querying without ?role=candidate
    res_ex_all = client.get("/admin/users", headers={"Authorization": f"Bearer {examiner_token}"})
    assert res_ex_all.status_code == 403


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


def test_exam_time_updates_partial_start_or_end_no_type_error():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    now = datetime.now(timezone.utc)
    res_exam = client.post(
        "/exams",
        json={
            "title": "Time Update Exam",
            "start_time": (now + timedelta(hours=2)).isoformat(),
            "end_time": (now + timedelta(hours=4)).isoformat(),
            "duration_minutes": 60,
        },
        headers=headers,
    )
    assert res_exam.status_code == 201
    exam_id = res_exam.json()["id"]

    # 1. Update ONLY start_time (without end_time) -> must NOT raise TypeError
    new_start = (now + timedelta(hours=3)).isoformat()
    res_patch_start = client.patch(
        f"/exams/{exam_id}",
        json={"start_time": new_start},
        headers=headers,
    )
    assert res_patch_start.status_code == 200
    assert res_patch_start.json()["start_time"].startswith((now + timedelta(hours=3)).strftime("%Y-%m-%dT%H"))

    # 2. Update ONLY end_time (without start_time) -> must NOT raise TypeError
    new_end = (now + timedelta(hours=5)).isoformat()
    res_patch_end = client.patch(
        f"/exams/{exam_id}",
        json={"end_time": new_end},
        headers=headers,
    )
    assert res_patch_end.status_code == 200
    assert res_patch_end.json()["end_time"].startswith((now + timedelta(hours=5)).strftime("%Y-%m-%dT%H"))

    # 3. Invalid update: start_time >= current end_time -> returns 400
    invalid_start = (now + timedelta(hours=6)).isoformat()
    res_invalid_start = client.patch(
        f"/exams/{exam_id}",
        json={"start_time": invalid_start},
        headers=headers,
    )
    assert res_invalid_start.status_code == 400
    assert "end_time must be after start_time" in res_invalid_start.json()["detail"]


def test_exam_ownership_enforcement():
    ex1_token = get_token("examiner@exam.edu", "Examiner123!")
    ex2_token = get_token("examiner2@exam.edu", "Examiner123!")
    admin_token = get_token("admin@exam.edu", "Admin123!")

    ex1_headers = {"Authorization": f"Bearer {ex1_token}"}
    ex2_headers = {"Authorization": f"Bearer {ex2_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Examiner 1 creates an exam
    now = datetime.now(timezone.utc)
    res_create = client.post(
        "/exams",
        json={
            "title": "Dr Connor's Exclusive Exam",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "duration_minutes": 60,
        },
        headers=ex1_headers,
    )
    assert res_create.status_code == 201
    exam_id = res_create.json()["id"]

    # Examiner 2 cannot view in detail -> 403
    res_get = client.get(f"/exams/{exam_id}", headers=ex2_headers)
    assert res_get.status_code == 403

    # Examiner 2 cannot view in list
    res_list = client.get("/exams", headers=ex2_headers)
    assert res_list.status_code == 200
    assert not any(e["id"] == exam_id for e in res_list.json())

    # Examiner 2 cannot update -> 403
    res_patch = client.patch(f"/exams/{exam_id}", json={"title": "Hacked"}, headers=ex2_headers)
    assert res_patch.status_code == 403

    # Examiner 2 cannot enroll -> 403
    res_enroll = client.post(
        f"/exams/{exam_id}/enroll",
        json={"emails": ["candidate@exam.edu"]},
        headers=ex2_headers,
    )
    assert res_enroll.status_code == 403

    # Examiner 2 cannot publish -> 403
    res_pub = client.post(f"/exams/{exam_id}/publish", headers=ex2_headers)
    assert res_pub.status_code == 403

    # Examiner 2 cannot change status -> 403
    res_status = client.post(f"/exams/{exam_id}/status", json={"status": "draft"}, headers=ex2_headers)
    assert res_status.status_code == 403

    # Examiner 2 cannot delete -> 403
    res_del = client.delete(f"/exams/{exam_id}", headers=ex2_headers)
    assert res_del.status_code == 403

    # Admin has full access to view and update
    res_admin_get = client.get(f"/exams/{exam_id}", headers=admin_headers)
    assert res_admin_get.status_code == 200
    res_admin_update = client.patch(f"/exams/{exam_id}", json={"instructions": "Admin updated"}, headers=admin_headers)
    assert res_admin_update.status_code == 200


def test_enrollment_targets_validation():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    now = datetime.now(timezone.utc)
    base_payload = {
        "title": "Enrollment Validation Exam",
        "start_time": (now + timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=3)).isoformat(),
        "duration_minutes": 60,
    }

    # 1. Invalid candidate ID during create
    res_create_bad_id = client.post(
        "/exams",
        json={**base_payload, "enrolled_candidate_ids": ["usr_nonexistent_999"]},
        headers=headers,
    )
    assert res_create_bad_id.status_code == 400
    assert "does not exist" in res_create_bad_id.json()["detail"]

    # 2. Enrolling non-candidate user (e.g. examiner) during create
    res_create_non_cand = client.post(
        "/exams",
        json={**base_payload, "enrolled_candidate_ids": ["usr_examiner_2"]},
        headers=headers,
    )
    assert res_create_non_cand.status_code == 400
    assert "only active candidates can be enrolled" in res_create_non_cand.json()["detail"]

    # 3. Enrolling deactivated candidate during create
    res_create_deactivated = client.post(
        "/exams",
        json={**base_payload, "enrolled_candidate_ids": ["usr_cand_deactivated"]},
        headers=headers,
    )
    assert res_create_deactivated.status_code == 400
    assert "deactivated" in res_create_deactivated.json()["detail"]

    # Create exam successfully without enrollment
    res_create = client.post("/exams", json=base_payload, headers=headers)
    assert res_create.status_code == 201
    exam_id = res_create.json()["id"]

    # 4. Invalid email on /enroll endpoint
    res_enroll_bad_email = client.post(
        f"/exams/{exam_id}/enroll",
        json={"emails": ["does_not_exist@exam.edu"]},
        headers=headers,
    )
    assert res_enroll_bad_email.status_code == 400
    assert "does not exist" in res_enroll_bad_email.json()["detail"]

    # 5. Non-candidate email on /enroll endpoint
    res_enroll_admin = client.post(
        f"/exams/{exam_id}/enroll",
        json={"emails": ["admin@exam.edu"]},
        headers=headers,
    )
    assert res_enroll_admin.status_code == 400
    assert "only active candidates can be enrolled" in res_enroll_admin.json()["detail"]

    # 6. Deactivated candidate email on /enroll endpoint
    res_enroll_deactivated = client.post(
        f"/exams/{exam_id}/enroll",
        json={"emails": ["deactivated@exam.edu"]},
        headers=headers,
    )
    assert res_enroll_deactivated.status_code == 400
    assert "deactivated" in res_enroll_deactivated.json()["detail"]

    # 7. Valid candidate enrollment
    res_enroll_valid = client.post(
        f"/exams/{exam_id}/enroll",
        json={"emails": ["candidate@exam.edu"]},
        headers=headers,
    )
    assert res_enroll_valid.status_code == 200
    assert res_enroll_valid.json()["enrolled_count"] == 1


def test_prevent_lifecycle_bypasses_via_put_patch():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    now = datetime.now(timezone.utc)
    res_create = client.post(
        "/exams",
        json={
            "title": "Lifecycle Test Exam",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "duration_minutes": 60,
            "question_ids": [],
        },
        headers=headers,
    )
    assert res_create.status_code == 201
    exam_id = res_create.json()["id"]

    # 1. Bypassing publish with PATCH status="published" when question_count == 0
    res_patch_pub = client.patch(
        f"/exams/{exam_id}",
        json={"status": "published"},
        headers=headers,
    )
    assert res_patch_pub.status_code == 400
    assert "0 questions" in res_patch_pub.json()["detail"]

    # 2. Bypassing publish with PATCH status="ongoing" when question_count == 0
    res_patch_ong = client.patch(
        f"/exams/{exam_id}",
        json={"status": "ongoing"},
        headers=headers,
    )
    assert res_patch_ong.status_code == 400
    assert "0 questions" in res_patch_ong.json()["detail"]

    # Add question
    res_q = client.post(
        "/questions",
        json={
            "topic": "Networks",
            "difficulty": "easy",
            "question_type": "written",
            "prompt": "What is DNS?",
            "marks": 2.0,
            "negative_marks": 0.0,
        },
        headers=headers,
    )
    qid = res_q.json()["id"]

    # Attach question and publish successfully
    client.patch(f"/exams/{exam_id}", json={"question_ids": [qid]}, headers=headers)
    res_publish = client.post(f"/exams/{exam_id}/publish", headers=headers)
    assert res_publish.status_code == 200
    assert res_publish.json()["status"] == "published"

    # 3. Trying to remove questions while exam is published -> rejected
    res_strip_q = client.patch(
        f"/exams/{exam_id}",
        json={"question_ids": []},
        headers=headers,
    )
    assert res_strip_q.status_code == 400
    assert "0 questions" in res_strip_q.json()["detail"]


def test_full_question_validation_after_updates():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    # Create single MCQ
    res_create = client.post(
        "/questions",
        json={
            "topic": "OS",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "What is a deadlock?",
            "options": [
                {"id": "opt_1", "text": "Mutual blocking"},
                {"id": "opt_2", "text": "Fast execution"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
        },
        headers=headers,
    )
    assert res_create.status_code == 201
    qid = res_create.json()["id"]

    # 1. Update options such that existing correct_option_id "opt_1" is missing
    res_bad_options = client.patch(
        f"/questions/{qid}",
        json={
            "options": [
                {"id": "opt_a", "text": "A"},
                {"id": "opt_b", "text": "B"},
            ]
        },
        headers=headers,
    )
    assert res_bad_options.status_code == 400
    assert "correct_option_ids must correspond to provided options" in res_bad_options.json()["detail"]

    # Verify DB question is intact
    res_verify = client.get(f"/questions/{qid}", headers=headers)
    assert res_verify.json()["options"][0]["id"] == "opt_1"

    # 2. Update to multi_select with invalid correct option
    res_bad_multi = client.patch(
        f"/questions/{qid}",
        json={
            "question_type": "multi_select",
            "correct_option_ids": ["invalid_opt"],
        },
        headers=headers,
    )
    assert res_bad_multi.status_code == 400
    assert "correct_option_ids must correspond" in res_bad_multi.json()["detail"]

    # 3. Update to written -> options and correct_option_ids wiped
    res_to_written = client.patch(
        f"/questions/{qid}",
        json={"question_type": "written"},
        headers=headers,
    )
    assert res_to_written.status_code == 200
    assert res_to_written.json()["options"] == []
    assert res_to_written.json()["correct_option_ids"] == []

    # 4. Switch back to single_mcq without providing options -> rejected because len(options) == 0
    res_switch_back = client.patch(
        f"/questions/{qid}",
        json={"question_type": "single_mcq"},
        headers=headers,
    )
    assert res_switch_back.status_code == 400
    assert "at least 2 options" in res_switch_back.json()["detail"]


def test_create_exam_with_unknown_question_id_fails_cleanly():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    now = datetime.now(timezone.utc)
    res = client.post(
        "/exams",
        json={
            "title": "Exam With Bogus Question",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "duration_minutes": 60,
            "question_ids": ["qst_nonexistent_999"],
        },
        headers=headers,
    )
    assert res.status_code == 400
    assert "qst_nonexistent_999" in res.json()["detail"]

    # Verify no exam or ExamQuestion rows were created
    db = TestingSessionLocal()
    exam = db.query(models.Exam).filter(models.Exam.title == "Exam With Bogus Question").first()
    assert exam is None
    eq = db.query(models.ExamQuestion).filter(models.ExamQuestion.question_id == "qst_nonexistent_999").first()
    assert eq is None
    db.close()


def test_update_exam_with_unknown_question_id_leaves_exam_unchanged():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    # 1. Create a valid question
    res_q = client.post(
        "/questions",
        json={
            "topic": "Security",
            "difficulty": "easy",
            "question_type": "written",
            "prompt": "Explain principle of least privilege.",
            "marks": 5.0,
            "negative_marks": 0.0,
        },
        headers=headers,
    )
    assert res_q.status_code == 201
    valid_qid = res_q.json()["id"]

    # 2. Create exam with the valid question
    now = datetime.now(timezone.utc)
    res_exam = client.post(
        "/exams",
        json={
            "title": "Valid Initial Exam",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "duration_minutes": 60,
            "question_ids": [valid_qid],
        },
        headers=headers,
    )
    assert res_exam.status_code == 201
    exam_id = res_exam.json()["id"]
    assert res_exam.json()["total_marks"] == 5.0
    assert res_exam.json()["question_ids"] == [valid_qid]

    # 3. Attempt update with an unknown question ID
    res_update_bad = client.patch(
        f"/exams/{exam_id}",
        json={"question_ids": [valid_qid, "qst_ghost_id_404"]},
        headers=headers,
    )
    assert res_update_bad.status_code == 400
    assert "qst_ghost_id_404" in res_update_bad.json()["detail"]

    # 4. Verify existing exam, question associations, and total_marks are 100% unchanged
    res_get = client.get(f"/exams/{exam_id}", headers=headers)
    assert res_get.status_code == 200
    exam_data = res_get.json()
    assert exam_data["total_marks"] == 5.0
    assert exam_data["question_count"] == 1
    assert exam_data["question_ids"] == [valid_qid]


def test_duplicate_question_ids_rejected():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    res_q = client.post(
        "/questions",
        json={
            "topic": "Databases",
            "difficulty": "medium",
            "question_type": "written",
            "prompt": "Explain ACID properties.",
            "marks": 4.0,
            "negative_marks": 0.0,
        },
        headers=headers,
    )
    assert res_q.status_code == 201
    qid = res_q.json()["id"]

    now = datetime.now(timezone.utc)
    # Attempt create with duplicate question IDs
    res_dup = client.post(
        "/exams",
        json={
            "title": "Duplicate Question Exam",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "duration_minutes": 60,
            "question_ids": [qid, qid],
        },
        headers=headers,
    )
    assert res_dup.status_code == 400
    assert "Duplicate question IDs supplied" in res_dup.json()["detail"]

    # Verify no exam was created
    db = TestingSessionLocal()
    assert db.query(models.Exam).filter(models.Exam.title == "Duplicate Question Exam").first() is None
    db.close()


def test_jwt_secret_startup_validation_non_development(monkeypatch):
    from auth import validate_jwt_configuration, DEV_DEFAULT_SECRET

    # 1. Both ENVIRONMENT and ENV unset -> must fail closed with RuntimeError
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("ENV", raising=False)
    with pytest.raises(RuntimeError, match="Neither ENVIRONMENT nor ENV is set"):
        validate_jwt_configuration()

    # 2. Explicit development mode with no SECRET_KEY -> returns DEV_DEFAULT_SECRET
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    assert validate_jwt_configuration() == DEV_DEFAULT_SECRET

    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setenv("ENV", "dev")
    assert validate_jwt_configuration() == DEV_DEFAULT_SECRET

    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.delenv("ENV", raising=False)
    assert validate_jwt_configuration() == DEV_DEFAULT_SECRET

    # 3. In production without SECRET_KEY -> must raise RuntimeError
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY environment variable is required"):
        validate_jwt_configuration()

    # 4. In production with too short SECRET_KEY -> must raise RuntimeError
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "short-key-1234")
    with pytest.raises(RuntimeError, match="must be at least 32 characters"):
        validate_jwt_configuration()

    # 5. In production with default development SECRET_KEY -> must raise RuntimeError
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", DEV_DEFAULT_SECRET)
    with pytest.raises(RuntimeError, match="Development default SECRET_KEY cannot be used"):
        validate_jwt_configuration()

    # 6. In production with valid secure key -> returns key
    secure_key = "a" * 32
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", secure_key)
    assert validate_jwt_configuration() == secure_key


def test_lifespan_startup_fails_closed_when_env_unset(monkeypatch):
    import asyncio
    from main import app, lifespan

    # Verify FastAPI application lifespan startup fails closed when ENVIRONMENT and ENV are unset
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("ENV", raising=False)
    with pytest.raises(RuntimeError, match="Neither ENVIRONMENT nor ENV is set"):
        asyncio.run(lifespan(app).__aenter__())


def test_tokens_with_configured_secret_authenticate_successfully(monkeypatch):
    custom_secret = "my-custom-test-secret-key-that-is-at-least-32-chars-long"
    monkeypatch.setenv("SECRET_KEY", custom_secret)
    monkeypatch.setenv("ENVIRONMENT", "production")

    # Authenticate and receive token generated with the custom secret
    res_login = client.post("/auth/login", json={"email": "examiner@exam.edu", "password": "Examiner123!"})
    assert res_login.status_code == 200
    token = res_login.json()["access_token"]

    # Verify token authenticates successfully
    res_me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_me.status_code == 200
    assert res_me.json()["email"] == "examiner@exam.edu"


def test_dotenv_file_loader(tmp_path, monkeypatch):
    from database import load_dotenv_file

    env_file = tmp_path / ".env"
    env_file.write_text("ENVIRONMENT=development\nCUSTOM_TEST_VAR='hello_world'\n# COMMENT=ignored\n", encoding="utf-8")

    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("CUSTOM_TEST_VAR", raising=False)

    load_dotenv_file(env_file)
    assert os.getenv("ENVIRONMENT") == "development"
    assert os.getenv("CUSTOM_TEST_VAR") == "hello_world"


def test_require_examiner_or_admin_alias():
    from auth import require_examiner, require_examiner_or_admin

    assert require_examiner_or_admin is require_examiner


def test_admin_delete_user_with_created_records_and_self_protection():
    admin_token = get_token("admin@exam.edu", "Admin123!")
    ex2_token = get_token("examiner2@exam.edu", "Examiner123!")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    ex2_headers = {"Authorization": f"Bearer {ex2_token}"}

    # 1. Admin cannot delete, deactivate, or demote their own account
    res_self_del = client.delete("/admin/users/usr_admin_1", headers=admin_headers)
    assert res_self_del.status_code == 400
    assert "own admin account" in res_self_del.json()["detail"]

    res_self_deact = client.patch("/admin/users/usr_admin_1", json={"is_active": False}, headers=admin_headers)
    assert res_self_deact.status_code == 400

    res_self_demote = client.patch("/admin/users/usr_admin_1", json={"role": "candidate"}, headers=admin_headers)
    assert res_self_demote.status_code == 400

    # 2. Examiner 2 creates a question, exam, and announcement, then Admin deletes Examiner 2
    res_q = client.post(
        "/questions",
        json={
            "topic": "Compilers",
            "difficulty": "medium",
            "question_type": "written",
            "prompt": "What is SSA form?",
            "marks": 3.0,
            "negative_marks": 0.0,
        },
        headers=ex2_headers,
    )
    assert res_q.status_code == 201
    qid = res_q.json()["id"]

    now = datetime.now(timezone.utc)
    res_exam = client.post(
        "/exams",
        json={
            "title": "Examiner 2 Exam",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
            "duration_minutes": 45,
            "question_ids": [qid],
        },
        headers=ex2_headers,
    )
    assert res_exam.status_code == 201
    exam_id = res_exam.json()["id"]

    db = TestingSessionLocal()
    db.add(
        models.Announcement(
            id="anc_test_fk",
            exam_id=exam_id,
            message="Test FK announcement",
            created_by="usr_examiner_2",
        )
    )
    db.commit()
    db.close()

    # Delete Examiner 2 -> must succeed without ForeignKey IntegrityError
    res_del_ex2 = client.delete("/admin/users/usr_examiner_2", headers=admin_headers)
    assert res_del_ex2.status_code == 200
    assert res_del_ex2.json()["deleted"] is True


def test_clear_nullable_fields_and_candidate_privacy_and_cors():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")
    ex_headers = {"Authorization": f"Bearer {examiner_token}"}
    cand_headers = {"Authorization": f"Bearer {candidate_token}"}

    # 1. Create question with explanation and clear it to null via PATCH
    res_q = client.post(
        "/questions",
        json={
            "topic": "Networks",
            "difficulty": "easy",
            "question_type": "written",
            "prompt": "Explain TCP 3-way handshake.",
            "marks": 3.0,
            "negative_marks": 0.0,
            "explanation": "Initial explanation",
        },
        headers=ex_headers,
    )
    assert res_q.status_code == 201
    qid = res_q.json()["id"]
    assert res_q.json()["explanation"] == "Initial explanation"

    res_clear_exp = client.patch(f"/questions/{qid}", json={"explanation": None}, headers=ex_headers)
    assert res_clear_exp.status_code == 200
    assert res_clear_exp.json()["explanation"] is None

    # 2. Create exam with difficulty_distribution and clear it to null via PATCH
    now = datetime.now(timezone.utc)
    res_exam = client.post(
        "/exams",
        json={
            "title": "Quota Test Exam",
            "start_time": (now - timedelta(minutes=10)).isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 45,
            "difficulty_distribution": {"easy": 1, "medium": 0, "hard": 0},
            "question_ids": [qid],
            "enrolled_candidate_ids": ["usr_cand_1"],
        },
        headers=ex_headers,
    )
    assert res_exam.status_code == 201
    exam_id = res_exam.json()["id"]
    assert res_exam.json()["difficulty_distribution"] == {"easy": 1, "medium": 0, "hard": 0}

    res_clear_dist = client.patch(f"/exams/{exam_id}", json={"difficulty_distribution": None}, headers=ex_headers)
    assert res_clear_dist.status_code == 200
    assert res_clear_dist.json()["difficulty_distribution"] is None

    # 3. Publish exam and verify candidate privacy (question_ids and enrolled_candidate_ids hidden)
    client.post(f"/exams/{exam_id}/publish", headers=ex_headers)
    res_cand_detail = client.get(f"/exams/{exam_id}", headers=cand_headers)
    assert res_cand_detail.status_code == 200
    cand_data = res_cand_detail.json()
    assert cand_data["question_count"] == 1
    assert cand_data["enrolled_candidate_count"] == 1
    assert cand_data["question_ids"] == []
    assert cand_data["enrolled_candidate_ids"] == []

    # 4. Verify CORS allows local loopback origins and rejects arbitrary untrusted origins
    res_cors_local = client.options(
        "/health",
        headers={
            "Origin": "http://127.0.0.1:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res_cors_local.headers.get("access-control-allow-origin") == "http://127.0.0.1:3000"

    res_cors_untrusted = client.options(
        "/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res_cors_untrusted.headers.get("access-control-allow-origin") is None


def test_mixed_timezone_timestamps_and_assigned_question_protection():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    headers = {"Authorization": f"Bearer {examiner_token}"}

    res_q = client.post(
        "/questions",
        json={
            "topic": "Distributed Systems",
            "difficulty": "medium",
            "question_type": "written",
            "prompt": "Explain Paxos.",
            "marks": 4.0,
            "negative_marks": 0.0,
        },
        headers=headers,
    )
    assert res_q.status_code == 201
    qid = res_q.json()["id"]

    # 1. Create exam with one timezone-aware timestamp and one naive timestamp -> must normalize without TypeError
    res_exam = client.post(
        "/exams",
        json={
            "title": "Mixed Timezone Exam",
            "start_time": "2026-11-27T10:00:00Z",
            "end_time": "2026-11-27T12:00:00",
            "duration_minutes": 60,
            "question_ids": [qid],
        },
        headers=headers,
    )
    assert res_exam.status_code == 201, res_exam.text
    exam_id = res_exam.json()["id"]
    assert res_exam.json()["total_marks"] == 4.0

    # 2. Updating the assigned question's marks recalculates the exam's total_marks
    res_upd_q = client.patch(
        f"/questions/{qid}",
        json={"marks": 6.0},
        headers=headers,
    )
    assert res_upd_q.status_code == 200
    res_exam_after = client.get(f"/exams/{exam_id}", headers=headers)
    assert res_exam_after.json()["total_marks"] == 6.0

    # 3. Attempting to delete the question while it is assigned to the exam is rejected (400)
    res_del_assigned = client.delete(f"/questions/{qid}", headers=headers)
    assert res_del_assigned.status_code == 400
    assert "assigned to an examination" in res_del_assigned.json()["detail"]

    # 4. Unassigning the question from the exam allows deleting the question
    client.patch(f"/exams/{exam_id}", json={"question_ids": []}, headers=headers)
    res_del_unassigned = client.delete(f"/questions/{qid}", headers=headers)
    assert res_del_unassigned.status_code == 200
    assert res_del_unassigned.json()["deleted"] is True



