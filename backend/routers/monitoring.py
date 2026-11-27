import uuid
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_current_active_user, require_examiner
import services.exam_engine as exam_engine

router = APIRouter(tags=["Live Monitoring & Announcements"])


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def check_exam_ownership(exam: models.Exam, current_user: models.User, action: str = "monitor"):
    if current_user.role == "admin":
        return
    if current_user.role == "examiner":
        if exam.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You do not have permission to {action} this exam",
            )
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"You do not have permission to {action} this exam",
    )


def _is_answer_populated(ans: models.AttemptAnswer) -> bool:
    if ans.selected_option_ids and len(ans.selected_option_ids) > 0:
        return True
    if ans.written_text is not None and ans.written_text.strip() != "":
        return True
    return False


@router.get("/exams/{exam_id}/monitor", response_model=schemas.ExamMonitorResponse)
def monitor_exam(
    exam_id: str,
    current_user: models.User = Depends(require_examiner),
    db: Session = Depends(get_db),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )

    check_exam_ownership(exam, current_user, action="monitor")

    now = datetime.now(timezone.utc)

    # Fetch enrolled candidates
    enrollments = (
        db.query(models.ExamEnrollment)
        .filter(models.ExamEnrollment.exam_id == exam.id)
        .all()
    )
    enrolled_ids = [en.candidate_id for en in enrollments]
    total_enrolled = len(enrolled_ids)

    # Strictly exclude sandbox attempts
    attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.exam_id == exam.id,
            models.Attempt.is_sandbox == False,
        )
        .all()
    )

    # Auto-finalize any expired in-progress attempts before reporting live status
    for att in attempts:
        if att.status == "in_progress":
            exam_engine.check_and_finalize_if_expired(db, att)

    attempts_by_candidate = {att.candidate_id: att for att in attempts}

    # Pre-fetch candidate user info
    all_candidate_ids = list(set(enrolled_ids) | set(attempts_by_candidate.keys()))
    users_map = {}
    if all_candidate_ids:
        users = db.query(models.User).filter(models.User.id.in_(all_candidate_ids)).all()
        users_map = {u.id: u for u in users}

    active_count = 0
    submitted_count = 0
    interrupted_count = 0
    not_started_count = 0

    candidates_out: List[schemas.MonitorCandidateItem] = []

    for cid in all_candidate_ids:
        user = users_map.get(cid)
        cand_name = user.full_name if user else "Unknown Candidate"
        cand_email = user.email if user else ""

        att = attempts_by_candidate.get(cid)
        if not att:
            not_started_count += 1
            candidates_out.append(
                schemas.MonitorCandidateItem(
                    candidate_id=cid,
                    candidate_name=cand_name,
                    candidate_email=cand_email,
                    attempt_id=None,
                    status="not_started",
                    answered_count=0,
                    total_questions=len(exam.exam_questions),
                    started_at=None,
                    expires_at=None,
                    last_sync_at=None,
                    connection_status="not_started",
                    incident_flags_count=0,
                    recent_incidents=[],
                )
            )
            continue

        last_sync_utc = ensure_utc(att.last_sync_at) if att.last_sync_at else ensure_utc(att.started_at)
        if att.status in ["submitted", "graded"]:
            conn_status = "submitted"
            submitted_count += 1
        else:
            seconds_since_sync = (now - last_sync_utc).total_seconds()
            if seconds_since_sync <= 25.0:
                conn_status = "online"
                active_count += 1
            else:
                conn_status = "interrupted"
                interrupted_count += 1

        snapshot_qids = {s.question_id for s in att.snapshots}
        answered_qids = {
            ans.question_id
            for ans in att.answers
            if ans.question_id in snapshot_qids and _is_answer_populated(ans)
        }

        incidents = sorted(
            att.incident_events,
            key=lambda inc: ensure_utc(inc.created_at),
            reverse=True,
        )
        recent_incidents = [
            schemas.IncidentLogItem(
                id=inc.id,
                event_type=inc.event_type,
                timestamp=inc.timestamp,
                details=inc.details,
            )
            for inc in incidents[:10]
        ]

        candidates_out.append(
            schemas.MonitorCandidateItem(
                candidate_id=cid,
                candidate_name=cand_name,
                candidate_email=cand_email,
                attempt_id=att.id,
                status=att.status,
                answered_count=len(answered_qids),
                total_questions=len(att.snapshots),
                started_at=ensure_utc(att.started_at),
                expires_at=ensure_utc(att.expires_at),
                last_sync_at=last_sync_utc,
                connection_status=conn_status,
                incident_flags_count=len(incidents),
                recent_incidents=recent_incidents,
            )
        )

    # Sort candidates: interrupted first, then online, then submitted, then not_started
    status_priority = {"interrupted": 0, "online": 1, "submitted": 2, "not_started": 3}
    candidates_out.sort(key=lambda c: (status_priority.get(c.connection_status, 4), c.candidate_name.lower()))

    announcements = (
        db.query(models.Announcement)
        .filter(models.Announcement.exam_id == exam.id)
        .order_by(models.Announcement.created_at.desc())
        .all()
    )
    announcements_out = [
        schemas.AnnouncementItem(
            id=anc.id,
            message=anc.message,
            created_at=ensure_utc(anc.created_at),
        )
        for anc in announcements
    ]

    return schemas.ExamMonitorResponse(
        exam_id=exam.id,
        exam_title=exam.title,
        exam_status=exam.status,
        server_now=now,
        summary=schemas.MonitorSummary(
            total_enrolled=total_enrolled,
            active_count=active_count,
            submitted_count=submitted_count,
            interrupted_count=interrupted_count,
            not_started_count=not_started_count,
        ),
        candidates=candidates_out,
        announcements=announcements_out,
    )


@router.get("/exams/{exam_id}/announcements", response_model=List[schemas.AnnouncementResponse])
def list_announcements(
    exam_id: str,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )

    if current_user.role == "candidate":
        enrollment = (
            db.query(models.ExamEnrollment)
            .filter(
                models.ExamEnrollment.exam_id == exam.id,
                models.ExamEnrollment.candidate_id == current_user.id,
            )
            .first()
        )
        if not enrollment or exam.status == "draft":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view announcements for this exam",
            )
    elif current_user.role == "examiner":
        check_exam_ownership(exam, current_user, action="view announcements for")

    announcements = (
        db.query(models.Announcement)
        .filter(models.Announcement.exam_id == exam.id)
        .order_by(models.Announcement.created_at.desc())
        .all()
    )
    return [
        schemas.AnnouncementResponse(
            id=anc.id,
            exam_id=anc.exam_id,
            message=anc.message,
            created_at=ensure_utc(anc.created_at),
        )
        for anc in announcements
    ]


@router.post(
    "/exams/{exam_id}/announcements",
    response_model=schemas.AnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_announcement(
    exam_id: str,
    payload: schemas.AnnouncementCreateRequest,
    current_user: models.User = Depends(require_examiner),
    db: Session = Depends(get_db),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )

    check_exam_ownership(exam, current_user, action="post announcements to")

    message_clean = (payload.message or "").strip()
    if not message_clean:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Announcement message cannot be empty",
        )

    now = datetime.now(timezone.utc)
    anc = models.Announcement(
        id=f"anc_{uuid.uuid4().hex[:12]}",
        exam_id=exam.id,
        message=message_clean,
        created_by=current_user.id,
        created_at=now,
    )
    db.add(anc)
    db.commit()
    db.refresh(anc)

    return schemas.AnnouncementResponse(
        id=anc.id,
        exam_id=anc.exam_id,
        message=anc.message,
        created_at=ensure_utc(anc.created_at),
    )
