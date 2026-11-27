"""
End-to-End Automated Integration Smoke Test (Phase 3 — SPEC.md & Playbook)
Verifies all 38 requirements across the full examination lifecycle:
- Admin, Examiner, and Candidate JWT authentication & RBAC
- Bulk CSV question import with row-level validation error reporting
- Exam creation & publication with Stratified Difficulty Balancing (Innovation 5.2)
- Examiner Sandbox attempt isolation from real monitoring & analytics (Feature 4.3)
- Real Candidate attempt, answer key stripping, offline batch sync & incident logging (Innovation 5.3)
- Cross-candidate horizontal privilege escalation prevention (403) & pre-publication result lock (403)
- Manual grading with max-marks bounds validation & controlled result publication
- Verifiable PDF scorecard generation (%PDF-) & public QR verification without PII exposure
"""

import os
import sys
from datetime import datetime, timedelta, timezone

# Ensure test environment is set before importing app modules
os.environ["ENVIRONMENT"] = "test"
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
import models
from auth import get_password_hash


def create_isolated_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    # Seed baseline demo users matching SPEC.md Section 1.1
    db = TestingSessionLocal()
    try:
        users = [
            models.User(
                id="usr_admin_1",
                email="admin@exam.edu",
                full_name="System Administrator",
                hashed_password=get_password_hash("Admin123!"),
                role="admin",
                is_active=True,
            ),
            models.User(
                id="usr_examiner_1",
                email="examiner@exam.edu",
                full_name="Dr. Sarah Connor",
                hashed_password=get_password_hash("Examiner123!"),
                role="examiner",
                is_active=True,
            ),
            models.User(
                id="usr_cand_1",
                email="candidate@exam.edu",
                full_name="Alice Smith",
                hashed_password=get_password_hash("Candidate123!"),
                role="candidate",
                is_active=True,
            ),
            models.User(
                id="usr_cand_2",
                email="candidate2@exam.edu",
                full_name="Bob Jones",
                hashed_password=get_password_hash("Candidate123!"),
                role="candidate",
                is_active=True,
            ),
        ]
        db.add_all(users)
        db.commit()
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_full_e2e_lifecycle():
    client = create_isolated_client()
    try:
        # 1. Login as Admin, Examiner, Candidate A, and Candidate B
        r_admin = client.post("/auth/login", json={"email": "admin@exam.edu", "password": "Admin123!"})
        assert r_admin.status_code == 200, r_admin.text
        admin_headers = {"Authorization": f"Bearer {r_admin.json()['access_token']}"}

        r_exam = client.post("/auth/login", json={"email": "examiner@exam.edu", "password": "Examiner123!"})
        assert r_exam.status_code == 200, r_exam.text
        examiner_headers = {"Authorization": f"Bearer {r_exam.json()['access_token']}"}

        r_cand1 = client.post("/auth/login", json={"email": "candidate@exam.edu", "password": "Candidate123!"})
        assert r_cand1.status_code == 200, r_cand1.text
        cand1_token = r_cand1.json()["access_token"]
        cand1_headers = {"Authorization": f"Bearer {cand1_token}"}

        r_cand2 = client.post("/auth/login", json={"email": "candidate2@exam.edu", "password": "Candidate123!"})
        assert r_cand2.status_code == 200, r_cand2.text
        cand2_headers = {"Authorization": f"Bearer {r_cand2.json()['access_token']}"}

        # Verify RBAC: Candidate cannot access /admin/users or /questions
        assert client.get("/admin/users", headers=cand1_headers).status_code == 403
        assert client.get("/questions", headers=cand1_headers).status_code == 403
        assert client.get("/admin/users", headers=admin_headers).status_code == 200

        # 2. Bulk import questions via CSV (including an intentional invalid row)
        csv_content = (
            "topic,difficulty,question_type,prompt,marks,negative_marks,option_1,option_2,option_3,option_4,correct_options,marking_scheme\n"
            "Algorithms,easy,single_mcq,Time complexity of binary search?,2,0.5,O(log n),O(n),O(1),O(n log n),1,exact\n"
            "Databases,medium,multi_select,Which are ACID properties?,4,1.0,Atomicity,Isolation,Eventual,Durability,1|2|4,partial\n"
            "Systems,hard,written,Explain Raft leader election quorum.,5,0.0,,,,,exact\n"
            "Networks,impossible_diff,single_mcq,Invalid difficulty row,2,0,A,B,C,D,1,exact\n"
        )
        r_imp = client.post(
            "/import/questions",
            files={"file": ("questions.csv", csv_content, "text/csv")},
            headers=examiner_headers,
        )
        assert r_imp.status_code == 200, r_imp.text
        imp_data = r_imp.json()
        assert imp_data["imported_count"] == 3
        assert imp_data["failed_count"] == 1
        assert imp_data["errors"][0]["row"] == 5
        assert imp_data["errors"][0]["field"] == "difficulty"

        q_list = client.get("/questions", headers=examiner_headers).json()
        assert len(q_list) == 3
        q_ids = [q["id"] for q in q_list]

        # 3. Create & publish exam with Stratified Difficulty Balancing (Innovation 5.2)
        now = datetime.now(timezone.utc)
        r_create_exam = client.post(
            "/exams",
            json={
                "title": "E2E Comprehensive Security Exam",
                "instructions": "Server-authoritative clock and offline sync enabled.",
                "start_time": (now - timedelta(minutes=10)).isoformat(),
                "end_time": (now + timedelta(hours=2)).isoformat(),
                "duration_minutes": 45,
                "randomize_questions": True,
                "randomize_options": True,
                "balanced_difficulty": True,
                "difficulty_distribution": {"easy": 1, "medium": 1, "hard": 1},
                "question_ids": q_ids,
                "enrolled_candidate_ids": ["usr_cand_1", "usr_cand_2"],
            },
            headers=examiner_headers,
        )
        assert r_create_exam.status_code == 201, r_create_exam.text
        exam_id = r_create_exam.json()["id"]

        r_pub = client.post(f"/exams/{exam_id}/publish", headers=examiner_headers)
        assert r_pub.status_code == 200
        assert r_pub.json()["status"] in ("published", "ongoing")

        # 4. Run Examiner Sandbox attempt and confirm it does NOT pollute monitoring or analytics
        r_sb = client.post(f"/exams/{exam_id}/start?sandbox=true", headers=examiner_headers)
        assert r_sb.status_code == 200, r_sb.text
        sb_attempt_id = r_sb.json()["attempt_id"]
        assert r_sb.json()["is_sandbox"] is True
        client.post(f"/attempts/{sb_attempt_id}/submit", json={}, headers=examiner_headers)

        r_mon_before = client.get(f"/exams/{exam_id}/monitor", headers=examiner_headers)
        assert r_mon_before.status_code == 200
        assert r_mon_before.json()["summary"]["submitted_count"] == 0
        r_ana_before = client.get(f"/exams/{exam_id}/analytics", headers=examiner_headers)
        assert r_ana_before.status_code == 200
        assert r_ana_before.json()["total_submissions"] == 0

        # 5. Start real Candidate A attempt, verify answer key stripped, simulate offline sync & submit
        r_start = client.post(f"/exams/{exam_id}/start?sandbox=false", headers=cand1_headers)
        assert r_start.status_code == 200, r_start.text
        ws = r_start.json()
        attempt_id = ws["attempt_id"]
        assert ws["is_sandbox"] is False
        assert len(ws["questions"]) == 3
        for q in ws["questions"]:
            assert "correct_option_ids" not in q

        # Broadcast live announcement from Examiner
        r_ann = client.post(
            f"/exams/{exam_id}/announcements",
            json={"message": "Clarification: Show quorum formula in written answer."},
            headers=examiner_headers,
        )
        assert r_ann.status_code == 201

        # Prepare answers for all 3 questions (1 easy single_mcq, 1 medium multi_select, 1 hard written)
        q_single = next(q for q in ws["questions"] if q["question_type"] == "single_mcq")
        q_multi = next(q for q in ws["questions"] if q["question_type"] == "multi_select")
        q_written = next(q for q in ws["questions"] if q["question_type"] == "written")

        r_sync = client.post(
            f"/attempts/{attempt_id}/sync",
            json={
                "client_timestamp": datetime.now(timezone.utc).isoformat(),
                "answers": [
                    {
                        "question_id": q_single["question_id"],
                        "selected_option_ids": ["opt_1"],
                        "written_text": None,
                        "is_marked_for_review": False,
                    },
                    {
                        "question_id": q_multi["question_id"],
                        "selected_option_ids": ["opt_1", "opt_2"],  # 2 of 3 correct -> partial credit (2.67)
                        "written_text": None,
                        "is_marked_for_review": True,
                    },
                    {
                        "question_id": q_written["question_id"],
                        "selected_option_ids": [],
                        "written_text": "Raft requires a strict majority quorum (N/2 + 1) so two quorums always intersect.",
                        "is_marked_for_review": False,
                    },
                ],
                "incident_events": [
                    {
                        "event_type": "offline_reconnect",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "details": "Flushed 3 queued answers after simulated Wi-Fi drop.",
                    }
                ],
            },
            headers=cand1_headers,
        )
        assert r_sync.status_code == 200, r_sync.text
        assert r_sync.json()["synced_count"] == 3
        assert len(r_sync.json()["active_announcements"]) == 1

        # 6. Confirm Candidate B cannot access Candidate A's attempt or sync to it (403 Forbidden)
        assert client.get(f"/attempts/{attempt_id}", headers=cand2_headers).status_code == 403
        assert client.post(f"/attempts/{attempt_id}/sync", json={"answers": []}, headers=cand2_headers).status_code == 403

        # Submit Candidate A's attempt
        r_sub = client.post(f"/attempts/{attempt_id}/submit", json={}, headers=cand1_headers)
        assert r_sub.status_code == 200, r_sub.text
        sub_data = r_sub.json()
        assert sub_data["status"] == "submitted"  # Has written question awaiting manual grade
        assert sub_data["objective_score"] == 4.67  # 2.0 (single_mcq) + 2.67 (partial multi_select)

        # Confirm Candidate A cannot view scorecard before results are published (403 Forbidden)
        assert client.get(f"/attempts/{attempt_id}/result", headers=cand1_headers).status_code == 403

        # 7. Examiner manually grades written response (validate max-marks bounds first)
        r_bad_grade = client.post(
            f"/attempts/{attempt_id}/grade",
            json={"grades": [{"question_id": q_written["question_id"], "awarded_marks": 99.0}]},
            headers=examiner_headers,
        )
        assert r_bad_grade.status_code in (400, 422)

        r_grade = client.post(
            f"/attempts/{attempt_id}/grade",
            json={
                "grades": [
                    {
                        "question_id": q_written["question_id"],
                        "awarded_marks": 4.5,
                        "feedback": "Clear explanation of quorum intersection.",
                    }
                ]
            },
            headers=examiner_headers,
        )
        assert r_grade.status_code == 200, r_grade.text
        assert r_grade.json()["status"] == "graded"
        assert r_grade.json()["total_score"] == 9.17  # 4.67 + 4.5

        # Publish results
        r_pub_res = client.post(f"/exams/{exam_id}/publish-results", headers=examiner_headers)
        assert r_pub_res.status_code == 200
        assert r_pub_res.json()["results_published"] is True

        # 8. Candidate A views published scorecard, downloads PDF report, and verifies QR code publicly
        r_res = client.get(f"/attempts/{attempt_id}/result", headers=cand1_headers)
        assert r_res.status_code == 200, r_res.text
        vcode = r_res.json()["verification_code"]
        assert vcode.startswith("VRF-")

        # Candidate B still cannot access Candidate A's published result (403 Forbidden)
        assert client.get(f"/attempts/{attempt_id}/result", headers=cand2_headers).status_code == 403

        r_pdf = client.get(f"/reports/{attempt_id}/pdf?token={cand1_token}")
        assert r_pdf.status_code == 200
        assert r_pdf.content.startswith(b"%PDF-")

        r_ver = client.get(f"/verify/{vcode}")
        assert r_ver.status_code == 200, r_ver.text
        ver_data = r_ver.json()
        assert ver_data["valid"] is True
        assert ver_data["candidate_masked_name"] == "A**** S****"
        assert ver_data["total_score"] == 9.17

        # Analytics now reflects exactly 1 real submission (Sandbox attempt excluded)
        r_ana_after = client.get(f"/exams/{exam_id}/analytics", headers=examiner_headers)
        assert r_ana_after.status_code == 200
        assert r_ana_after.json()["total_submissions"] == 1
    finally:
        app.dependency_overrides.clear()


if __name__ == "__main__":
    test_full_e2e_lifecycle()
    print("ALL END-TO-END LIFECYCLE ASSERTIONS PASSED (test_e2e.py)!")
