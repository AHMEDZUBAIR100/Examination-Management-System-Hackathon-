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


def create_test_question(token: str, topic: str, difficulty: str, qtype: str, marks: float = 2.0, neg_marks: float = 0.5, marking_scheme: str = "exact") -> dict:
    if qtype == "single_mcq":
        options = [{"id": "opt_1", "text": "Option 1"}, {"id": "opt_2", "text": "Option 2"}]
        correct = ["opt_1"]
    elif qtype == "multi_select":
        options = [{"id": "opt_1", "text": "Option 1"}, {"id": "opt_2", "text": "Option 2"}, {"id": "opt_3", "text": "Option 3"}]
        correct = ["opt_1", "opt_2"]
    else:
        options = []
        correct = []

    payload = {
        "topic": topic,
        "difficulty": difficulty,
        "question_type": qtype,
        "prompt": f"Test {topic} {difficulty} {qtype} prompt?",
        "options": options,
        "correct_option_ids": correct,
        "marks": marks,
        "negative_marks": neg_marks,
        "marking_scheme": marking_scheme,
        "explanation": "Test explanation",
    }
    res = client.post("/questions", json=payload, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 201, res.text
    return res.json()


def create_and_publish_exam(examiner_token: str, question_ids: list, candidate_ids: list, balanced: bool = True) -> dict:
    now = datetime.now(timezone.utc)
    start_time = (now - timedelta(minutes=5)).isoformat()
    end_time = (now + timedelta(hours=2)).isoformat()

    exam_res = client.post(
        "/exams",
        json={
            "title": "Comprehensive Test Assessment",
            "instructions": "Answer all questions.",
            "start_time": start_time,
            "end_time": end_time,
            "duration_minutes": 60,
            "question_ids": question_ids,
            "enrolled_candidate_ids": candidate_ids,
            "balanced_difficulty": balanced,
            "randomize_options": True,
            "randomize_questions": True,
        },
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert exam_res.status_code == 201, exam_res.text
    exam_data = exam_res.json()

    # Publish exam
    pub_res = client.post(
        f"/exams/{exam_data['id']}/publish",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert pub_res.status_code == 200, pub_res.text
    return exam_data


def test_stratified_difficulty_balancing_and_snapshot_immutability():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    # Create questions across topics & difficulties
    q1 = create_test_question(examiner_token, "Algorithms", "easy", "single_mcq")
    q2 = create_test_question(examiner_token, "Algorithms", "medium", "single_mcq")
    q3 = create_test_question(examiner_token, "Databases", "easy", "single_mcq")
    q4 = create_test_question(examiner_token, "Databases", "hard", "single_mcq")

    exam = create_and_publish_exam(examiner_token, [q1["id"], q2["id"], q3["id"], q4["id"]], ["usr_cand_1"], balanced=True)

    # Candidate starts exam
    start_res = client.post(
        f"/exams/{exam['id']}/start",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert start_res.status_code == 200, start_res.text
    workspace = start_res.json()
    attempt_id = workspace["attempt_id"]

    assert workspace["exam_id"] == exam["id"]
    assert workspace["is_sandbox"] is False
    assert workspace["status"] == "in_progress"
    assert len(workspace["questions"]) == 4

    # Candidate response MUST NOT expose correct_option_ids!
    for q in workspace["questions"]:
        assert "correct_option_ids" not in q
        assert len(q["options"]) == 2

    # Mutate the question bank in original table
    update_res = client.put(
        f"/questions/{q1['id']}",
        json={"prompt": "MUTATED PROMPT IN QUESTION BANK"},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert update_res.status_code == 200

    # Verify attempt snapshot remains frozen and unchanged (Immutability)
    resume_res = client.get(
        f"/attempts/{attempt_id}",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert resume_res.status_code == 200
    resumed = resume_res.json()
    snap1 = next(q for q in resumed["questions"] if q["question_id"] == q1["id"])
    assert "MUTATED" not in snap1["prompt"]
    assert snap1["prompt"] == q1["prompt"]


def test_server_clock_enforcement_and_workspace_resume():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "OS", "medium", "single_mcq", marks=5.0)
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(
        f"/exams/{exam['id']}/start",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert start_res.status_code == 200
    data = start_res.json()
    attempt_id = data["attempt_id"]

    assert data["duration_minutes"] == 60
    assert data["remaining_seconds"] > 0
    assert data["remaining_seconds"] <= 3600
    assert "server_now" in data
    assert "expires_at" in data

    # Refresh page / resume attempt via GET /attempts/{id}
    refresh_res = client.get(
        f"/attempts/{attempt_id}",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert refresh_res.status_code == 200
    refreshed = refresh_res.json()
    assert refreshed["attempt_id"] == attempt_id
    assert refreshed["status"] == "in_progress"

    # Repeated POST /exams/{id}/start resumes the same in_progress attempt
    start_again_res = client.post(
        f"/exams/{exam['id']}/start",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert start_again_res.status_code == 200
    assert start_again_res.json()["attempt_id"] == attempt_id


def test_sandbox_support_and_isolation():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Networks", "easy", "single_mcq")

    # Create a draft exam outside normal window
    now = datetime.now(timezone.utc)
    res = client.post(
        "/exams",
        json={
            "title": "Future Draft Exam",
            "start_time": (now + timedelta(days=2)).isoformat(),
            "end_time": (now + timedelta(days=3)).isoformat(),
            "duration_minutes": 30,
            "question_ids": [q1["id"]],
            "enrolled_candidate_ids": [],  # No candidates enrolled
        },
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res.status_code == 201
    draft_exam = res.json()

    # Candidate attempting sandbox returns 403 Forbidden
    cand_sandbox_res = client.post(
        f"/exams/{draft_exam['id']}/start?sandbox=true",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert cand_sandbox_res.status_code == 403

    # Examiner launches sandbox preview -> succeeds bypassing schedule and enrollment!
    ex_sandbox_res = client.post(
        f"/exams/{draft_exam['id']}/start?sandbox=true",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert ex_sandbox_res.status_code == 200, ex_sandbox_res.text
    sandbox_workspace = ex_sandbox_res.json()
    assert sandbox_workspace["is_sandbox"] is True
    sandbox_attempt_id = sandbox_workspace["attempt_id"]

    # Submit sandbox attempt
    sub_res = client.post(
        f"/attempts/{sandbox_attempt_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["total_score"] == 2.0

    # Check that submissions strictly EXCLUDE sandbox attempts
    subs_res = client.get(
        f"/exams/{draft_exam['id']}/submissions",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert subs_res.status_code == 200
    assert len(subs_res.json()) == 0  # Sandbox attempt must NOT appear!

    # Examiner can view results for sandbox attempt immediately
    res_check = client.get(
        f"/attempts/{sandbox_attempt_id}/result",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_check.status_code == 200
    assert res_check.json()["grade"] == "A+"


def test_idempotent_sync_and_incident_logging():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Web", "medium", "single_mcq")
    q2 = create_test_question(examiner_token, "Web", "hard", "written", marks=5.0)

    exam = create_and_publish_exam(examiner_token, [q1["id"], q2["id"]], ["usr_cand_1"])

    start_res = client.post(
        f"/exams/{exam['id']}/start",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    attempt_id = start_res.json()["attempt_id"]

    # Post an announcement as examiner
    db = TestingSessionLocal()
    ann = models.Announcement(
        id="anc_test_1",
        exam_id=exam["id"],
        message="Important: Check your internet connection.",
    )
    db.add(ann)
    db.commit()
    db.close()

    # Initial sync
    sync_payload = {
        "client_timestamp": datetime.now(timezone.utc).isoformat(),
        "answers": [
            {
                "question_id": q1["id"],
                "selected_option_ids": ["opt_1"],
                "is_marked_for_review": False,
            },
            {
                "question_id": q2["id"],
                "written_text": "First draft of written answer.",
                "is_marked_for_review": True,
            },
        ],
        "incident_events": [
            {
                "type": "tab_hidden",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "details": "Candidate switched tabs for 3 seconds",
            },
            {
                "event_type": "offline_reconnect",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "details": "Connection restored, 2 queued items flushed",
            },
        ],
    }

    sync_res = client.post(
        f"/attempts/{attempt_id}/sync",
        json=sync_payload,
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sync_res.status_code == 200, sync_res.text
    sync_data = sync_res.json()
    assert sync_data["synced_count"] == 2
    assert len(sync_data["saved_answers"]) == 2
    assert len(sync_data["active_announcements"]) == 1

    # Idempotent second sync: update written text and verify answers are updated in-place
    sync_payload_2 = {
        "answers": [
            {
                "question_id": q2["id"],
                "written_text": "Updated final draft of written answer.",
                "is_marked_for_review": False,
            }
        ]
    }
    sync_res_2 = client.post(
        f"/attempts/{attempt_id}/sync",
        json=sync_payload_2,
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sync_res_2.status_code == 200
    # Verify answers
    saved = {a["question_id"]: a for a in sync_res_2.json()["saved_answers"]}
    assert saved[q2["id"]]["written_text"] == "Updated final draft of written answer."
    assert saved[q2["id"]]["is_marked_for_review"] is False

    # Check database directly for incident events
    db = TestingSessionLocal()
    incidents = db.query(models.IncidentEvent).filter(models.IncidentEvent.attempt_id == attempt_id).all()
    assert len(incidents) == 2
    types = [i.event_type for i in incidents]
    assert "tab_hidden" in types
    assert "offline_reconnect" in types
    db.close()


def test_auto_finalization_on_expiry():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Security", "easy", "single_mcq")
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(
        f"/exams/{exam['id']}/start",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    attempt_id = start_res.json()["attempt_id"]

    # Manually expire attempt in DB beyond 10s grace period
    db = TestingSessionLocal()
    att = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    att.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()
    db.close()

    # Calling sync when expired past 10s grace auto-finalizes and returns submitted status
    sync_res = client.post(
        f"/attempts/{attempt_id}/sync",
        json={"answers": []},
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sync_res.status_code == 200
    assert sync_res.json()["status"] in ["submitted", "graded"]

    # Check attempt is no longer in_progress
    db = TestingSessionLocal()
    att = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    assert att.status != "in_progress"
    db.close()


def test_auto_grading_objective_single_mcq_and_multi_select():
    db = TestingSessionLocal()
    cand2 = db.query(models.User).filter(models.User.email == "candidate2@exam.edu").first()
    if not cand2:
        cand2 = models.User(
            id="usr_cand_2",
            email="candidate2@exam.edu",
            full_name="Bob Jones",
            hashed_password=get_password_hash("Candidate123!"),
            role="candidate",
            is_active=True,
        )
        db.add(cand2)
        db.commit()
    db.close()

    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")
    candidate2_token = get_token("candidate2@exam.edu", "Candidate123!")

    # Question 1: single_mcq, marks=2.0, neg_marks=1.0. Correct = opt_1
    q1 = create_test_question(examiner_token, "Math", "easy", "single_mcq", marks=2.0, neg_marks=1.0)
    # Question 2: multi_select with partial scoring, marks=4.0, neg_marks=1.0. Correct = opt_1, opt_2
    q2 = create_test_question(examiner_token, "Math", "medium", "multi_select", marks=4.0, neg_marks=1.0, marking_scheme="partial")
    # Question 3: multi_select with exact scoring, marks=3.0, neg_marks=0.0. Correct = opt_1, opt_2
    q3 = create_test_question(examiner_token, "Math", "hard", "multi_select", marks=3.0, neg_marks=0.0, marking_scheme="exact")

    exam = create_and_publish_exam(examiner_token, [q1["id"], q2["id"], q3["id"]], ["usr_cand_1", "usr_cand_2"])

    # Candidate 1:
    # q1: correct (opt_1) -> +2.0
    # q2: partial 1 of 2 (opt_1) -> +2.0
    # q3: partial 1 of 2 (opt_1) on exact scheme -> 0.0
    # Total expected = 4.0 / 9.0
    start1 = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    att1_id = start1.json()["attempt_id"]

    sub1 = client.post(
        f"/attempts/{att1_id}/submit",
        json={
            "answers": [
                {"question_id": q1["id"], "selected_option_ids": ["opt_1"]},
                {"question_id": q2["id"], "selected_option_ids": ["opt_1"]},
                {"question_id": q3["id"], "selected_option_ids": ["opt_1"]},
            ]
        },
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sub1.status_code == 200
    res1 = sub1.json()
    assert res1["objective_score"] == 4.0
    assert res1["total_score"] == 4.0
    assert res1["max_score"] == 9.0
    assert res1["status"] == "graded"  # All objective, so directly graded
    assert res1["verification_code"].startswith("VRF-")

    # Candidate 2:
    # q1: wrong (opt_2) -> -1.0
    # q2: wrong option included (opt_3) -> -1.0
    # q3: exact match (opt_1, opt_2) -> +3.0
    # Total = (-1.0 -1.0 + 3.0) = 1.0 / 9.0
    start2 = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate2_token}"})
    att2_id = start2.json()["attempt_id"]

    sub2 = client.post(
        f"/attempts/{att2_id}/submit",
        json={
            "answers": [
                {"question_id": q1["id"], "selected_option_ids": ["opt_2"]},
                {"question_id": q2["id"], "selected_option_ids": ["opt_1", "opt_3"]},
                {"question_id": q3["id"], "selected_option_ids": ["opt_1", "opt_2"]},
            ]
        },
        headers={"Authorization": f"Bearer {candidate2_token}"},
    )
    assert sub2.status_code == 200
    res2 = sub2.json()
    assert res2["total_score"] == 1.0


def test_manual_grading_written_questions_and_results_publishing():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    # Question 1: single_mcq (marks 2.0)
    q1 = create_test_question(examiner_token, "Sys", "easy", "single_mcq", marks=2.0)
    # Question 2: written (marks 5.0)
    q2 = create_test_question(examiner_token, "Sys", "hard", "written", marks=5.0)

    exam = create_and_publish_exam(examiner_token, [q1["id"], q2["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Submit attempt with correct MCQ and written text
    sub_res = client.post(
        f"/attempts/{attempt_id}/submit",
        json={
            "answers": [
                {"question_id": q1["id"], "selected_option_ids": ["opt_1"]},
                {"question_id": q2["id"], "written_text": "Deep explanation of consensus protocols."},
            ]
        },
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sub_res.status_code == 200
    sub_data = sub_res.json()
    assert sub_data["status"] == "submitted"  # Has written question, so submitted awaiting manual grading
    assert sub_data["objective_score"] == 2.0
    assert sub_data["manual_score"] == 0.0

    # Examiner views submissions
    subs_res = client.get(
        f"/exams/{exam['id']}/submissions",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert subs_res.status_code == 200
    submissions = subs_res.json()
    assert len(submissions) == 1
    assert submissions[0]["attempt_id"] == attempt_id
    assert len(submissions[0]["responses"]) == 2

    # Attempt out-of-bounds manual grading: awarded_marks > marks (e.g. 6.0 > 5.0) -> must return 400
    bad_grade_res = client.post(
        f"/attempts/{attempt_id}/grade",
        json={"grades": [{"question_id": q2["id"], "awarded_marks": 6.0}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert bad_grade_res.status_code == 400

    # Attempt negative marks manual grading -> must return 400
    negative_grade_res = client.post(
        f"/attempts/{attempt_id}/grade",
        json={"grades": [{"question_id": q2["id"], "awarded_marks": -1.0}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert negative_grade_res.status_code == 400

    # Valid manual grading: awarded 4.5 marks
    valid_grade_res = client.post(
        f"/attempts/{attempt_id}/grade",
        json={"grades": [{"question_id": q2["id"], "awarded_marks": 4.5, "feedback": "Great explanation."}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert valid_grade_res.status_code == 200
    graded_sub = valid_grade_res.json()
    assert graded_sub["status"] == "graded"
    assert graded_sub["manual_score"] == 4.5
    assert graded_sub["total_score"] == 6.5
    assert graded_sub["max_score"] == 7.0

    # Candidate accesses result BEFORE publish-results -> 403 Forbidden
    pre_pub_res = client.get(
        f"/attempts/{attempt_id}/result",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert pre_pub_res.status_code == 403

    # Examiner publishes results
    pub_res = client.post(
        f"/exams/{exam['id']}/publish-results",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["results_published"] is True
    assert pub_res.json()["published_attempts_count"] == 1

    # Candidate accesses result AFTER publish-results -> 200 OK with scorecard
    post_pub_res = client.get(
        f"/attempts/{attempt_id}/result",
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert post_pub_res.status_code == 200
    result_data = post_pub_res.json()
    assert result_data["total_score"] == 6.5
    assert result_data["max_score"] == 7.0
    assert result_data["percentage"] == 92.9  # 6.5 / 7.0 * 100
    assert result_data["grade"] == "A+"
    assert result_data["verification_code"].startswith("VRF-")
    assert len(result_data["breakdown"]) == 2
    # Verify feedback was preserved
    w_breakdown = next(b for b in result_data["breakdown"] if b["question_id"] == q2["id"])
    assert w_breakdown["awarded_marks"] == 4.5
    assert w_breakdown["feedback"] == "Great explanation."


def test_examiner_ownership_checks_for_submissions_and_grading():
    examiner1_token = get_token("examiner@exam.edu", "Examiner123!")
    examiner2_token = get_token("examiner2@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner1_token, "OwnerTest", "easy", "single_mcq")
    exam = create_and_publish_exam(examiner1_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    att_id = start_res.json()["attempt_id"]

    client.post(
        f"/attempts/{att_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {candidate_token}"},
    )

    # Examiner 2 (not creator) attempts to view submissions -> 403 Forbidden
    res = client.get(
        f"/exams/{exam['id']}/submissions",
        headers={"Authorization": f"Bearer {examiner2_token}"},
    )
    assert res.status_code == 403

    # Examiner 2 attempts to publish results -> 403 Forbidden
    res = client.post(
        f"/exams/{exam['id']}/publish-results",
        headers={"Authorization": f"Bearer {examiner2_token}"},
    )
    assert res.status_code == 403

    # Admin CAN view submissions and publish results
    admin_token = get_token("admin@exam.edu", "Admin123!")
    res = client.get(
        f"/exams/{exam['id']}/submissions",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200


def test_rbac_cannot_sync_or_submit_other_candidates_attempt():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    db = TestingSessionLocal()
    cand2 = db.query(models.User).filter(models.User.email == "candidate2@exam.edu").first()
    if not cand2:
        cand2 = models.User(
            id="usr_cand_2",
            email="candidate2@exam.edu",
            full_name="Bob Jones",
            hashed_password=get_password_hash("Candidate123!"),
            role="candidate",
            is_active=True,
        )
        db.add(cand2)
        db.commit()
    db.close()
    candidate2_token = get_token("candidate2@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Security", "easy", "single_mcq")
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1", "usr_cand_2"])

    # Candidate 1 starts attempt
    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Candidate 2 attempts to sync Candidate 1's attempt -> 403 Forbidden
    res_sync_cand2 = client.post(
        f"/attempts/{attempt_id}/sync",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {candidate2_token}"},
    )
    assert res_sync_cand2.status_code == 403

    # Examiner attempts to sync Candidate 1's attempt -> 403 Forbidden
    res_sync_examiner = client.post(
        f"/attempts/{attempt_id}/sync",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_sync_examiner.status_code == 403

    # Candidate 2 attempts to submit Candidate 1's attempt -> 403 Forbidden
    res_submit_cand2 = client.post(
        f"/attempts/{attempt_id}/submit",
        json={"answers": []},
        headers={"Authorization": f"Bearer {candidate2_token}"},
    )
    assert res_submit_cand2.status_code == 403

    # Examiner attempts to submit Candidate 1's attempt -> 403 Forbidden
    res_submit_examiner = client.post(
        f"/attempts/{attempt_id}/submit",
        json={"answers": []},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_submit_examiner.status_code == 403


def test_submit_rejects_late_answers_past_grace_period():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "ClockSecurity", "easy", "single_mcq", marks=3.0)
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Expire attempt in DB past 10s grace
    db = TestingSessionLocal()
    att = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    past_expiry = datetime.now(timezone.utc) - timedelta(minutes=15)
    att.expires_at = past_expiry
    db.commit()
    db.close()

    # Candidate tries to submit late answers past grace buffer
    submit_res = client.post(
        f"/attempts/{attempt_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert submit_res.status_code == 200
    res_data = submit_res.json()
    assert res_data["status"] == "graded"
    # Late answer MUST have been rejected/ignored -> score is 0.0
    assert res_data["total_score"] == 0.0
    # submitted_at must be frozen to expires_at
    assert res_data["submitted_at"].startswith(past_expiry.strftime("%Y-%m-%d"))


def test_batch_sync_and_submit_deduplication():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Dedup", "easy", "single_mcq")
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Sync batch with multiple duplicates for the same question_id
    sync_res = client.post(
        f"/attempts/{attempt_id}/sync",
        json={
            "answers": [
                {"question_id": q1["id"], "selected_option_ids": ["opt_2"]},
                {"question_id": q1["id"], "selected_option_ids": ["opt_1"]},
                {"question_id": "qst_bogus_not_in_exam", "selected_option_ids": ["opt_1"]},
            ]
        },
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sync_res.status_code == 200
    assert sync_res.json()["synced_count"] == 2  # Bogus question ignored

    # Verify database has exactly 1 AttemptAnswer row for q1 and 0 for bogus
    db = TestingSessionLocal()
    ans_q1 = db.query(models.AttemptAnswer).filter(
        models.AttemptAnswer.attempt_id == attempt_id,
        models.AttemptAnswer.question_id == q1["id"]
    ).all()
    assert len(ans_q1) == 1
    assert ans_q1[0].selected_option_ids == ["opt_1"]

    ans_bogus = db.query(models.AttemptAnswer).filter(
        models.AttemptAnswer.attempt_id == attempt_id,
        models.AttemptAnswer.question_id == "qst_bogus_not_in_exam"
    ).all()
    assert len(ans_bogus) == 0
    db.close()


def test_manual_grade_overrides_objective_question_and_sets_status_graded():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Override", "easy", "single_mcq", marks=2.0)
    q2 = create_test_question(examiner_token, "Override", "hard", "written", marks=5.0)
    exam = create_and_publish_exam(examiner_token, [q1["id"], q2["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Candidate answers MCQ incorrectly (opt_2 instead of opt_1), leaves written blank
    client.post(
        f"/attempts/{attempt_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_2"]}]},
        headers={"Authorization": f"Bearer {candidate_token}"},
    )

    # Examiner overrides MCQ score to 1.5 marks
    grade_res = client.post(
        f"/attempts/{attempt_id}/grade",
        json={"grades": [{"question_id": q1["id"], "awarded_marks": 1.5, "feedback": "Partial credit granted"}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert grade_res.status_code == 200
    graded_data = grade_res.json()
    assert graded_data["status"] == "graded"
    assert graded_data["objective_score"] == 1.5
    assert graded_data["total_score"] == 1.5


def test_expired_in_progress_attempt_auto_finalized_on_dashboard_and_submissions():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "AutoFinalize", "easy", "single_mcq", marks=2.0)
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Candidate syncs answer while in-progress
    client.post(
        f"/attempts/{attempt_id}/sync",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {candidate_token}"},
    )

    # Simulate candidate abandoned session and attempt expired
    db = TestingSessionLocal()
    att = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    att.expires_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db.commit()
    db.close()

    # Candidate visits /exams -> detail computes availability_status="completed" and auto-finalizes
    exams_res = client.get("/exams", headers={"Authorization": f"Bearer {candidate_token}"})
    assert exams_res.status_code == 200
    candidate_exam = next(e for e in exams_res.json() if e["id"] == exam["id"])
    assert candidate_exam["my_attempt_status"] == "graded"
    assert candidate_exam["availability_status"] == "completed"

    # Examiner views submissions -> attempt is finalized with objective_score=2.0
    subs_res = client.get(
        f"/exams/{exam['id']}/submissions",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert subs_res.status_code == 200
    submission = next(s for s in subs_res.json() if s["attempt_id"] == attempt_id)
    assert submission["status"] == "graded"
    assert submission["objective_score"] == 2.0


def test_incident_event_missing_optional_fields():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "IncidentOpt", "easy", "single_mcq")
    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    attempt_id = start_res.json()["attempt_id"]

    # Send incident event with only "type" (no timestamp or details)
    sync_res = client.post(
        f"/attempts/{attempt_id}/sync",
        json={
            "answers": [],
            "incident_events": [{"type": "tab_hidden"}]
        },
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sync_res.status_code == 200


def test_completed_attempts_protected_from_user_and_exam_deletion_and_fresh_sandbox():
    admin_token = get_token("admin@exam.edu", "Admin123!")
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    candidate_token = get_token("candidate@exam.edu", "Candidate123!")

    q1 = create_test_question(examiner_token, "Retention", "easy", "single_mcq", marks=2.0)
    q2 = create_test_question(examiner_token, "Retention", "medium", "single_mcq", marks=3.0)

    exam = create_and_publish_exam(examiner_token, [q1["id"]], ["usr_cand_1"])

    # 1. Examiner launches sandbox preview with 1 question
    sbx1 = client.post(
        f"/exams/{exam['id']}/start?sandbox=true",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert sbx1.status_code == 200
    assert len(sbx1.json()["questions"]) == 1

    # Examiner exits sandbox without submitting, adds q2 to exam, and re-launches sandbox preview
    client.patch(
        f"/exams/{exam['id']}",
        json={"question_ids": [q1["id"], q2["id"]]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    sbx2 = client.post(
        f"/exams/{exam['id']}/start?sandbox=true",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert sbx2.status_code == 200
    assert len(sbx2.json()["questions"]) == 2
    assert sbx2.json()["total_marks"] == 5.0

    # 2. Candidate completes and submits a real attempt
    start_res = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {candidate_token}"})
    att_id = start_res.json()["attempt_id"]
    sub_res = client.post(
        f"/attempts/{att_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {candidate_token}"},
    )
    assert sub_res.status_code == 200

    # 3. Attempting to delete the exam with recorded candidate attempts is rejected (400)
    del_exam_res = client.delete(
        f"/exams/{exam['id']}",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert del_exam_res.status_code == 400
    assert "recorded candidate attempts" in del_exam_res.json()["detail"]

    # 4. Attempting to delete the candidate user with recorded attempts is rejected (400)
    del_user_res = client.delete(
        "/admin/users/usr_cand_1",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert del_user_res.status_code == 400
    assert "recorded examination attempts" in del_user_res.json()["detail"]
