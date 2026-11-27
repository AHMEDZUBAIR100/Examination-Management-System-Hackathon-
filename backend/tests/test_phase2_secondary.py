import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("ENVIRONMENT", "test")

from conftest import TestingSessionLocal, client
from auth import get_password_hash
import models


def get_token(email: str, password: str) -> str:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _ensure_candidate2():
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


def _create_question(token: str, topic: str, difficulty: str, qtype: str, marks: float = 2.0) -> dict:
    if qtype == "single_mcq":
        options = [{"id": "opt_1", "text": "Correct Answer"}, {"id": "opt_2", "text": "Distractor A"}]
        correct = ["opt_1"]
    elif qtype == "multi_select":
        options = [
            {"id": "opt_1", "text": "Choice 1"},
            {"id": "opt_2", "text": "Choice 2"},
            {"id": "opt_3", "text": "Choice 3"},
        ]
        correct = ["opt_1", "opt_2"]
    else:
        options = []
        correct = []

    res = client.post(
        "/questions",
        json={
            "topic": topic,
            "difficulty": difficulty,
            "question_type": qtype,
            "prompt": f"{topic} {difficulty} {qtype} question?",
            "options": options,
            "correct_option_ids": correct,
            "marks": marks,
            "negative_marks": 0.5 if qtype != "written" else 0.0,
            "marking_scheme": "partial" if qtype == "multi_select" else "exact",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _create_and_publish_exam(examiner_token: str, q_ids: list, cand_ids: list) -> dict:
    now = datetime.now(timezone.utc)
    res = client.post(
        "/exams",
        json={
            "title": "Phase 2 Integration Exam",
            "instructions": "Answer carefully.",
            "start_time": (now - timedelta(minutes=10)).isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 45,
            "question_ids": q_ids,
            "enrolled_candidate_ids": cand_ids,
            "balanced_difficulty": True,
        },
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res.status_code == 201, res.text
    exam = res.json()
    pub = client.post(
        f"/exams/{exam['id']}/publish",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert pub.status_code == 200, pub.text
    return pub.json()


def test_live_monitoring_and_announcements():
    _ensure_candidate2()
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    cand1_token = get_token("candidate@exam.edu", "Candidate123!")
    cand2_token = get_token("candidate2@exam.edu", "Candidate123!")

    q1 = _create_question(examiner_token, "Networks", "easy", "single_mcq")
    q2 = _create_question(examiner_token, "Networks", "medium", "single_mcq")
    exam = _create_and_publish_exam(examiner_token, [q1["id"], q2["id"]], ["usr_cand_1", "usr_cand_2"])

    # Examiner starts a sandbox attempt -> MUST be excluded from monitor
    sbx_res = client.post(
        f"/exams/{exam['id']}/start?sandbox=true",
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert sbx_res.status_code == 200

    # Candidate 1 starts, syncs an answer & incident -> should appear 'online'
    s1 = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {cand1_token}"})
    att1_id = s1.json()["attempt_id"]
    client.post(
        f"/attempts/{att1_id}/sync",
        json={
            "answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}],
            "incident_events": [{"type": "tab_hidden", "details": "Switched tab briefly"}],
        },
        headers={"Authorization": f"Bearer {cand1_token}"},
    )

    # Candidate 2 starts, then simulate stale last_sync_at (> 25s ago) -> 'interrupted'
    s2 = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {cand2_token}"})
    att2_id = s2.json()["attempt_id"]
    db = TestingSessionLocal()
    att2 = db.query(models.Attempt).filter(models.Attempt.id == att2_id).first()
    att2.last_sync_at = datetime.now(timezone.utc) - timedelta(seconds=60)
    db.commit()
    db.close()

    # Examiner broadcasts announcement
    anc_res = client.post(
        f"/exams/{exam['id']}/announcements",
        json={"message": "15 minutes remaining!"},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert anc_res.status_code == 201
    assert anc_res.json()["message"] == "15 minutes remaining!"

    # Candidate 1 can fetch announcements; non-enrolled or examiner2 cannot
    cand_anc = client.get(f"/exams/{exam['id']}/announcements", headers={"Authorization": f"Bearer {cand1_token}"})
    assert cand_anc.status_code == 200
    assert len(cand_anc.json()) == 1

    # Monitor endpoint checks
    mon_res = client.get(f"/exams/{exam['id']}/monitor", headers={"Authorization": f"Bearer {examiner_token}"})
    assert mon_res.status_code == 200, mon_res.text
    mon = mon_res.json()
    assert mon["summary"]["total_enrolled"] == 2
    assert mon["summary"]["active_count"] == 1
    assert mon["summary"]["interrupted_count"] == 1
    assert mon["summary"]["submitted_count"] == 0
    assert mon["summary"]["not_started_count"] == 0
    assert len(mon["candidates"]) == 2  # sandbox excluded
    assert len(mon["announcements"]) == 1

    c1_row = next(c for c in mon["candidates"] if c["candidate_id"] == "usr_cand_1")
    assert c1_row["connection_status"] == "online"
    assert c1_row["answered_count"] == 1
    assert c1_row["incident_flags_count"] == 1
    assert c1_row["recent_incidents"][0]["event_type"] == "tab_hidden"

    c2_row = next(c for c in mon["candidates"] if c["candidate_id"] == "usr_cand_2")
    assert c2_row["connection_status"] == "interrupted"


def test_bulk_import_users_and_questions_csv_and_json():
    admin_token = get_token("admin@exam.edu", "Admin123!")
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")

    # 1. CSV Users import (1 valid candidate, 1 duplicate, 1 invalid role, 1 examiner-role rejected when called by examiner)
    csv_users = (
        "email,full_name,role,password\n"
        "imported1@exam.edu,Imported Student,candidate,Pass123!\n"
        "candidate@exam.edu,Duplicate Student,candidate,Pass123!\n"
        "badrole@exam.edu,Bad Role,superuser,Pass123!\n"
        "elevate@exam.edu,Attempt Admin,admin,Pass123!\n"
    )
    res_u = client.post(
        "/import/users",
        files={"file": ("users.csv", csv_users.encode("utf-8"), "text/csv")},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_u.status_code == 200, res_u.text
    u_data = res_u.json()
    assert u_data["imported_count"] == 1
    assert u_data["failed_count"] == 3
    assert len(u_data["errors"]) == 3
    for err in u_data["errors"]:
        assert err["reason"] == err["message"]

    # Admin CAN import an examiner via JSON body
    res_u_json = client.post(
        "/import/users",
        json=[{"email": "new_examiner_bulk@exam.edu", "full_name": "Bulk Examiner", "role": "examiner"}],
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_u_json.status_code == 200
    assert res_u_json.json()["imported_count"] == 1

    # 2. CSV Questions import (2 valid, 2 invalid rows)
    csv_questions = (
        "topic,difficulty,question_type,prompt,marks,negative_marks,option_1,option_2,option_3,option_4,correct_options,marking_scheme\n"
        "Algorithms,easy,single_mcq,What is O(1)?,2.0,0.5,Constant,Linear,Log,Quadratic,1,exact\n"
        "Databases,extreme,single_mcq,Bad difficulty?,2.0,0.5,A,B,,,1,exact\n"
        "Security,medium,single_mcq,Missing correct?,2.0,0.5,Yes,No,,,,exact\n"
        "Networks,hard,multi_select,Select Layer 7 protocols,3.0,0.5,HTTP,ARP,DNS,ICMP,1|3,partial\n"
    )
    res_q = client.post(
        "/import/questions",
        files={"file": ("questions.csv", csv_questions.encode("utf-8"), "text/csv")},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_q.status_code == 200, res_q.text
    q_data = res_q.json()
    assert q_data["imported_count"] == 2
    assert q_data["failed_count"] == 2
    assert q_data["errors"][0]["row"] == 3
    assert q_data["errors"][0]["field"] == "difficulty"
    assert q_data["errors"][1]["row"] == 4
    assert q_data["errors"][1]["field"] == "correct_options"

    # 3. JSON Questions import via multipart file
    json_payload = io.BytesIO(
        b'[{"topic":"OS","difficulty":"medium","question_type":"written","prompt":"Explain paging.","marks":5.0,"negative_marks":0.0}]'
    )
    res_qj = client.post(
        "/import/questions",
        files={"file": ("questions.json", json_payload, "application/json")},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_qj.status_code == 200
    assert res_qj.json()["imported_count"] == 1


def test_analytics_pdf_report_and_public_verification():
    _ensure_candidate2()
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    cand1_token = get_token("candidate@exam.edu", "Candidate123!")
    cand2_token = get_token("candidate2@exam.edu", "Candidate123!")

    q1 = _create_question(examiner_token, "Algorithms", "easy", "single_mcq", marks=4.0)
    q2 = _create_question(examiner_token, "Databases", "hard", "written", marks=6.0)
    exam = _create_and_publish_exam(examiner_token, [q1["id"], q2["id"]], ["usr_cand_1", "usr_cand_2"])

    # Examiner runs sandbox attempt -> must NOT pollute analytics or public verify
    sbx = client.post(f"/exams/{exam['id']}/start?sandbox=true", headers={"Authorization": f"Bearer {examiner_token}"})
    sbx_id = sbx.json()["attempt_id"]
    sbx_sub = client.post(
        f"/attempts/{sbx_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    ).json()
    sbx_vrf = sbx_sub["verification_code"]

    # Candidate 1 answers q1 correctly and q2 written
    att1_id = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {cand1_token}"}).json()["attempt_id"]
    sub1 = client.post(
        f"/attempts/{att1_id}/submit",
        json={
            "answers": [
                {"question_id": q1["id"], "selected_option_ids": ["opt_1"]},
                {"question_id": q2["id"], "written_text": "Detailed written answer."},
            ]
        },
        headers={"Authorization": f"Bearer {cand1_token}"},
    ).json()
    vrf1 = sub1["verification_code"]
    client.post(
        f"/attempts/{att1_id}/grade",
        json={"grades": [{"question_id": q2["id"], "awarded_marks": 5.0, "feedback": "Well done"}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )

    # Candidate 2 picks wrong option for q1 and skips q2
    att2_id = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {cand2_token}"}).json()["attempt_id"]
    client.post(
        f"/attempts/{att2_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_2"]}]},
        headers={"Authorization": f"Bearer {cand2_token}"},
    )

    # Candidate 1 cannot download PDF before results are published (403)
    pre_pdf = client.get(f"/reports/{att1_id}/pdf", headers={"Authorization": f"Bearer {cand1_token}"})
    assert pre_pdf.status_code == 403

    # Analytics endpoint
    an_res = client.get(f"/exams/{exam['id']}/analytics", headers={"Authorization": f"Bearer {examiner_token}"})
    assert an_res.status_code == 200, an_res.text
    an = an_res.json()
    assert an["total_submissions"] == 2  # sandbox excluded
    assert an["max_possible_score"] == 10.0
    assert an["max_score"] == 9.0
    assert an["min_score"] == 0.0
    assert an["average_score"] == 4.5
    assert an["pass_rate_percentage"] == 50.0
    assert len(an["score_distribution"]) == 5
    q1_an = next(q for q in an["question_analytics"] if q["question_id"] == q1["id"])
    assert q1_an["most_common_wrong_option"] == "Distractor A"
    assert q1_an["accuracy_rate_percentage"] == 50.0
    q2_an = next(q for q in an["question_analytics"] if q["question_id"] == q2["id"])
    assert q2_an["skip_count"] == 1
    assert q2_an["skip_rate_percentage"] == 50.0

    # Publish results
    pub_res = client.post(f"/exams/{exam['id']}/publish-results", headers={"Authorization": f"Bearer {examiner_token}"})
    assert pub_res.status_code == 200

    # Candidate 1 downloads PDF via Bearer AND via ?token= query param
    pdf_bearer = client.get(f"/reports/{att1_id}/pdf", headers={"Authorization": f"Bearer {cand1_token}"})
    assert pdf_bearer.status_code == 200
    assert pdf_bearer.headers["content-type"] == "application/pdf"
    assert pdf_bearer.content.startswith(b"%PDF-")

    pdf_query = client.get(f"/reports/{att1_id}/pdf?token={cand1_token}")
    assert pdf_query.status_code == 200
    assert pdf_query.content.startswith(b"%PDF-")

    # Candidate 2 cannot download Candidate 1's PDF
    pdf_other = client.get(f"/reports/{att1_id}/pdf", headers={"Authorization": f"Bearer {cand2_token}"})
    assert pdf_other.status_code == 403

    # Public verification endpoint (no auth header)
    vrf_res = client.get(f"/verify/{vrf1}")
    assert vrf_res.status_code == 200, vrf_res.text
    vrf_data = vrf_res.json()
    assert vrf_data["valid"] is True
    assert vrf_data["candidate_masked_name"] == "A**** S****"
    assert vrf_data["masked_candidate_name"] == "A**** S****"
    assert vrf_data["total_score"] == 9.0
    assert vrf_data["grade"] == "A+"

    # Sandbox verification code must NOT validate publicly (404)
    vrf_sbx = client.get(f"/verify/{sbx_vrf}")
    assert vrf_sbx.status_code == 404
    assert vrf_sbx.json()["valid"] is False

    # Invalid code returns 404
    vrf_bad = client.get("/verify/VRF-DOESNOTEXIST")
    assert vrf_bad.status_code == 404
    assert vrf_bad.json()["valid"] is False


def test_seed_ongoing_refresh_idempotency(monkeypatch):
    import seed
    from conftest import engine

    monkeypatch.setattr(seed, "engine", engine)
    monkeypatch.setattr(seed, "SessionLocal", TestingSessionLocal)

    # First seed run
    seed.seed_database()

    # Age att_seed_ong_2 so it would appear interrupted, and mark exm_ongoing_1 stale
    db = TestingSessionLocal()
    att2 = db.query(models.Attempt).filter(models.Attempt.id == "att_seed_ong_2").first()
    assert att2 is not None
    att2.last_sync_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    exam_ong = db.query(models.Exam).filter(models.Exam.id == "exm_ongoing_1").first()
    exam_ong.end_time = datetime.now(timezone.utc) - timedelta(hours=1)
    db.commit()
    db.close()

    # Second seed run must refresh ongoing exam & reset att_seed_ong_2 to online without duplicates
    seed.seed_database()

    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    mon_res = client.get("/exams/exm_ongoing_1/monitor", headers={"Authorization": f"Bearer {examiner_token}"})
    assert mon_res.status_code == 200, mon_res.text
    mon = mon_res.json()
    att2_row = next(c for c in mon["candidates"] if c["candidate_id"] == "usr_cand_2")
    assert att2_row["connection_status"] == "online"

    db = TestingSessionLocal()
    assert db.query(models.Attempt).filter(models.Attempt.exam_id == "exm_ongoing_1").count() == 3
    assert db.query(models.Question).count() == 25
    db.close()


def test_pdf_xml_escaping_and_long_text():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    cand1_token = get_token("candidate@exam.edu", "Candidate123!")

    # Set special XML characters on candidate name & long topic/title
    db = TestingSessionLocal()
    cand1 = db.query(models.User).filter(models.User.id == "usr_cand_1").first()
    cand1.full_name = "Alice <O'Malley> & Sons"
    db.commit()
    db.close()

    q1 = _create_question(
        examiner_token,
        "Algorithms & Data Structures <Advanced Complexity Analysis> " * 2,
        "medium",
        "single_mcq",
        marks=3.0,
    )
    now = datetime.now(timezone.utc)
    exam_res = client.post(
        "/exams",
        json={
            "title": "Midterm <Part A & B> Comprehensive Systems & Architecture Examination",
            "instructions": "Read carefully.",
            "start_time": (now - timedelta(minutes=5)).isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 45,
            "question_ids": [q1["id"]],
            "enrolled_candidate_ids": ["usr_cand_1"],
        },
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert exam_res.status_code == 201
    exam = client.post(
        f"/exams/{exam_res.json()['id']}/publish",
        headers={"Authorization": f"Bearer {examiner_token}"},
    ).json()

    att_id = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {cand1_token}"}).json()["attempt_id"]
    client.post(
        f"/attempts/{att_id}/submit",
        json={"answers": [{"question_id": q1["id"], "selected_option_ids": ["opt_1"]}]},
        headers={"Authorization": f"Bearer {cand1_token}"},
    )
    client.post(f"/exams/{exam['id']}/publish-results", headers={"Authorization": f"Bearer {examiner_token}"})

    pdf_res = client.get(f"/reports/{att_id}/pdf", headers={"Authorization": f"Bearer {cand1_token}"})
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")


def test_import_whitespace_defaults_and_custom_option_ids():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")

    # Whitespace role and password in CSV should default cleanly to 'candidate' and 'Candidate123!'
    csv_users = (
        "email,full_name,role,password\n"
        "ws_user@exam.edu,Whitespace User,   ,   \n"
    )
    res_u = client.post(
        "/import/users",
        files={"file": ("users.csv", csv_users.encode("utf-8"), "text/csv")},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_u.status_code == 200
    assert res_u.json()["imported_count"] == 1
    assert res_u.json()["failed_count"] == 0

    # Verify the imported user can log in with default password and has candidate role
    login_res = client.post("/auth/login", json={"email": "ws_user@exam.edu", "password": "Candidate123!"})
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "candidate"

    # Custom option IDs ('A', 'B') with numeric correct_options='1' should resolve to 'A'
    res_q = client.post(
        "/import/questions",
        json=[
            {
                "topic": "Networks",
                "difficulty": "easy",
                "question_type": "single_mcq",
                "prompt": "Which port does HTTPS use by default?",
                "marks": 2.0,
                "negative_marks": 0.0,
                "options": [{"id": "A", "text": "443"}, {"id": "B", "text": "80"}],
                "correct_options": "1",
            }
        ],
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert res_q.status_code == 200, res_q.text
    assert res_q.json()["imported_count"] == 1
    qs = client.get("/questions?topic=Networks", headers={"Authorization": f"Bearer {examiner_token}"}).json()
    imported_q = next(q for q in qs if q["prompt"] == "Which port does HTTPS use by default?")
    assert imported_q["correct_option_ids"] == ["A"]


def test_quota_total_marks_and_written_topic_analytics_accuracy():
    examiner_token = get_token("examiner@exam.edu", "Examiner123!")
    cand1_token = get_token("candidate@exam.edu", "Candidate123!")

    q_easy = _create_question(examiner_token, "Databases", "easy", "single_mcq", marks=2.0)
    q_med = _create_question(examiner_token, "Databases", "medium", "single_mcq", marks=3.0)
    q_written = _create_question(examiner_token, "Databases", "hard", "written", marks=5.0)

    now = datetime.now(timezone.utc)
    exam_res = client.post(
        "/exams",
        json={
            "title": "Quota & Written Analytics Exam",
            "start_time": (now - timedelta(minutes=5)).isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 45,
            "question_ids": [q_easy["id"], q_med["id"], q_written["id"]],
            "enrolled_candidate_ids": ["usr_cand_1"],
            "balanced_difficulty": True,
            "difficulty_distribution": {"easy": 1, "medium": 0, "hard": 1},
        },
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert exam_res.status_code == 201
    exam = exam_res.json()
    # easy (2.0) + hard (5.0) = 7.0 (medium excluded by quota)
    assert exam["total_marks"] == 7.0

    # Updating difficulty_distribution recalculates total_marks
    upd = client.patch(
        f"/exams/{exam['id']}",
        json={"difficulty_distribution": None},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    assert upd.status_code == 200
    assert upd.json()["total_marks"] == 10.0

    # Restore quota and verify editing assigned question marks respects difficulty_distribution quota
    client.patch(
        f"/exams/{exam['id']}",
        json={"difficulty_distribution": {"easy": 1, "medium": 0, "hard": 1}},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )
    # Editing excluded medium question's marks should NOT change quota total_marks (7.0)
    client.patch(f"/questions/{q_med['id']}", json={"marks": 9.0}, headers={"Authorization": f"Bearer {examiner_token}"})
    assert client.get(f"/exams/{exam['id']}", headers={"Authorization": f"Bearer {examiner_token}"}).json()["total_marks"] == 7.0
    # Editing included easy question's marks SHOULD update quota total_marks (4.0 + 5.0 = 9.0)
    client.patch(f"/questions/{q_easy['id']}", json={"marks": 4.0}, headers={"Authorization": f"Bearer {examiner_token}"})
    assert client.get(f"/exams/{exam['id']}", headers={"Authorization": f"Bearer {examiner_token}"}).json()["total_marks"] == 9.0
    # Revert easy question marks back to 2.0 before publishing
    client.patch(f"/questions/{q_easy['id']}", json={"marks": 2.0}, headers={"Authorization": f"Bearer {examiner_token}"})

    client.post(f"/exams/{exam['id']}/publish", headers={"Authorization": f"Bearer {examiner_token}"})

    att_id = client.post(f"/exams/{exam['id']}/start", headers={"Authorization": f"Bearer {cand1_token}"}).json()["attempt_id"]
    client.post(
        f"/attempts/{att_id}/submit",
        json={
            "answers": [
                {"question_id": q_easy["id"], "selected_option_ids": ["opt_1"]},
                {"question_id": q_written["id"], "written_text": "Solid partial response."},
            ]
        },
        headers={"Authorization": f"Bearer {cand1_token}"},
    )
    # Award 3.0 / 5.0 (60% >= 50% threshold) on written question
    client.post(
        f"/attempts/{att_id}/grade",
        json={"grades": [{"question_id": q_written["id"], "awarded_marks": 3.0}]},
        headers={"Authorization": f"Bearer {examiner_token}"},
    )

    an = client.get(f"/exams/{exam['id']}/analytics", headers={"Authorization": f"Bearer {examiner_token}"}).json()
    assert an["max_possible_score"] == 7.0
    q_w_an = next(q for q in an["question_analytics"] if q["question_id"] == q_written["id"])
    assert q_w_an["correct_count"] == 1
    assert q_w_an["accuracy_rate_percentage"] == 100.0
    # Topic accuracy = (2.0 + 3.0) / (2.0 + 5.0) * 100 = 71.4%
    db_topic = next(t for t in an["topic_performance"] if t["topic"] == "Databases")
    assert db_topic["accuracy_rate_percentage"] == 71.4
