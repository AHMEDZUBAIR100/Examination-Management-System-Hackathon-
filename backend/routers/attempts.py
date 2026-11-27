import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_current_active_user
import services.exam_engine as exam_engine

router = APIRouter(tags=["Exam Attempts"])


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_attempt_workspace_response(attempt: models.Attempt, db: Session) -> schemas.AttemptWorkspaceResponse:
    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(attempt.expires_at)
    started_at = ensure_utc(attempt.started_at)
    remaining_seconds = max(0, int((expires_at - now).total_seconds()))

    exam = attempt.exam

    # Sort snapshots by display_order
    sorted_snapshots = sorted(attempt.snapshots, key=lambda s: s.display_order)
    questions = [
        schemas.AttemptQuestionResponse(
            snapshot_id=s.id,
            question_id=s.question_id,
            order=s.display_order,
            topic=s.topic,
            difficulty=s.difficulty,
            question_type=s.question_type,
            prompt=s.prompt,
            options=[schemas.QuestionOption(**opt) if isinstance(opt, dict) else opt for opt in (s.options or [])],
            marks=s.marks,
            negative_marks=s.negative_marks,
            marking_scheme=s.marking_scheme,
        )
        for s in sorted_snapshots
    ]

    saved_answers = [
        schemas.SavedAnswerItem(
            question_id=ans.question_id,
            selected_option_ids=ans.selected_option_ids or [],
            written_text=ans.written_text,
            is_marked_for_review=ans.is_marked_for_review,
            last_saved_at=ensure_utc(ans.last_saved_at) if ans.last_saved_at else None,
        )
        for ans in attempt.answers
    ]

    announcements = (
        db.query(models.Announcement)
        .filter(models.Announcement.exam_id == exam.id)
        .order_by(models.Announcement.created_at.desc())
        .all()
    )
    active_announcements = [
        schemas.AnnouncementItem(
            id=anc.id,
            message=anc.message,
            created_at=ensure_utc(anc.created_at),
        )
        for anc in announcements
    ]

    return schemas.AttemptWorkspaceResponse(
        attempt_id=attempt.id,
        exam_id=exam.id,
        exam_title=exam.title,
        exam_instructions=exam.instructions or "",
        is_sandbox=attempt.is_sandbox,
        status=attempt.status,
        server_now=now,
        started_at=started_at,
        expires_at=expires_at,
        remaining_seconds=remaining_seconds,
        duration_minutes=exam.duration_minutes,
        total_marks=attempt.max_score,
        questions=questions,
        saved_answers=saved_answers,
        active_announcements=active_announcements,
    )


@router.post("/exams/{exam_id}/start", response_model=schemas.AttemptWorkspaceResponse)
def start_exam_attempt(
    exam_id: str,
    sandbox: bool = Query(False),
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found",
        )

    now = datetime.now(timezone.utc)

    if sandbox:
        # Sandbox preview: examiner or admin role required
        if current_user.role not in ["examiner", "admin"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only examiners and admins can launch sandbox preview attempts",
            )
        if current_user.role == "examiner" and exam.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Examiners can only launch sandbox preview for exams they created",
            )

        # Remove any previous unsubmitted in-progress sandbox attempt so launching
        # Sandbox Preview always reflects the latest exam configuration & fresh randomization
        existing_sandbox_attempts = (
            db.query(models.Attempt)
            .filter(
                models.Attempt.exam_id == exam.id,
                models.Attempt.candidate_id == current_user.id,
                models.Attempt.is_sandbox == True,
                models.Attempt.status == "in_progress",
            )
            .all()
        )
        for old_sbx in existing_sandbox_attempts:
            db.delete(old_sbx)
        if existing_sandbox_attempts:
            db.flush()

        # Create fresh sandbox attempt
        started_at = now
        expires_at = started_at + timedelta(minutes=exam.duration_minutes)
        is_sandbox = True
    else:
        # Regular candidate exam attempt
        if current_user.role != "candidate":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only candidates can take exams. Examiners must use ?sandbox=true for preview.",
            )

        # Check enrollment
        enrollment = (
            db.query(models.ExamEnrollment)
            .filter(
                models.ExamEnrollment.exam_id == exam.id,
                models.ExamEnrollment.candidate_id == current_user.id,
            )
            .first()
        )
        if not enrollment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Candidate is not enrolled in this exam",
            )

        # Check exam status
        if exam.status not in ["published", "ongoing"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot start exam in '{exam.status}' status",
            )

        # Check schedule window
        exam_start = ensure_utc(exam.start_time)
        exam_end = ensure_utc(exam.end_time)
        if now < exam_start:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Exam has not started yet",
            )
        if now > exam_end:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Exam has already ended",
            )

        # Check existing attempt
        existing_attempt = (
            db.query(models.Attempt)
            .filter(
                models.Attempt.exam_id == exam.id,
                models.Attempt.candidate_id == current_user.id,
                models.Attempt.is_sandbox == False,
            )
            .first()
        )
        if existing_attempt:
            if existing_attempt.status == "in_progress":
                is_finalized = exam_engine.check_and_finalize_if_expired(db, existing_attempt)
                if not is_finalized:
                    return build_attempt_workspace_response(existing_attempt, db)
                else:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Exam attempt has expired and was submitted",
                    )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="You have already submitted this exam",
                )

        started_at = now
        calc_expires = started_at + timedelta(minutes=exam.duration_minutes)
        expires_at = min(calc_expires, exam_end)
        is_sandbox = False

    # Fetch pool of questions assigned to exam
    assigned_q_ids = [eq.question_id for eq in exam.exam_questions]
    if not assigned_q_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam has no questions assigned",
        )

    pool = db.query(models.Question).filter(models.Question.id.in_(assigned_q_ids)).all()
    selected_balanced = exam_engine.select_and_balance_questions(exam, pool)
    if not selected_balanced:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not select questions from exam question pool",
        )

    max_score = sum(q.marks for q, _ in selected_balanced)

    attempt_prefix = "att_sbx_" if is_sandbox else "att_"
    attempt_id = f"{attempt_prefix}{uuid.uuid4().hex[:12]}"

    attempt = models.Attempt(
        id=attempt_id,
        exam_id=exam.id,
        candidate_id=current_user.id,
        is_sandbox=is_sandbox,
        status="in_progress",
        started_at=started_at,
        expires_at=expires_at,
        last_sync_at=now,
        objective_score=0.0,
        manual_score=0.0,
        total_score=0.0,
        max_score=float(max_score),
    )
    db.add(attempt)

    # Freeze snapshot
    for order_idx, (q, shuffled_options) in enumerate(selected_balanced, start=1):
        snapshot = models.AttemptQuestionSnapshot(
            id=f"snp_{uuid.uuid4().hex[:12]}",
            attempt_id=attempt_id,
            question_id=q.id,
            display_order=order_idx,
            topic=q.topic,
            difficulty=q.difficulty,
            question_type=q.question_type,
            prompt=q.prompt,
            options=shuffled_options,
            correct_option_ids=list(q.correct_option_ids or []),
            marks=float(q.marks),
            negative_marks=float(q.negative_marks),
            marking_scheme=q.marking_scheme or "exact",
        )
        db.add(snapshot)

    db.commit()
    db.refresh(attempt)

    return build_attempt_workspace_response(attempt, db)


@router.get("/attempts/{attempt_id}", response_model=schemas.AttemptWorkspaceResponse)
def get_attempt_workspace(
    attempt_id: str,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    attempt = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attempt not found",
        )

    # RBAC check
    if current_user.role == "candidate":
        if attempt.candidate_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access another candidate's attempt",
            )
    elif current_user.role == "examiner":
        if attempt.candidate_id != current_user.id and attempt.exam.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this attempt",
            )

    # Auto-finalize if expired
    exam_engine.check_and_finalize_if_expired(db, attempt)

    return build_attempt_workspace_response(attempt, db)


@router.post("/attempts/{attempt_id}/sync", response_model=schemas.AttemptSyncResponse)
def sync_attempt(
    attempt_id: str,
    payload: schemas.AttemptSyncRequest,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    attempt = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attempt not found",
        )

    # RBAC: Only the candidate/user taking the attempt can sync answers
    if attempt.candidate_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You can only sync your own attempt",
        )

    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(attempt.expires_at)
    grace_deadline = expires_at + timedelta(seconds=10)

    # If already submitted or graded
    if attempt.status != "in_progress":
        return build_sync_response(attempt, db, now, expires_at, synced_count=0)

    # If expired past grace buffer
    if now > grace_deadline:
        attempt.submitted_at = expires_at
        exam_engine.grade_attempt(db, attempt)
        return build_sync_response(attempt, db, now, expires_at, synced_count=0)

    # Within grace buffer: upsert answers safely with in-memory map
    synced_count = 0
    answers_map = {ans.question_id: ans for ans in attempt.answers}
    valid_snapshot_map = {s.question_id: s for s in attempt.snapshots}

    for ans_item in (payload.answers or []):
        if ans_item.question_id not in valid_snapshot_map:
            continue
        existing_ans = answers_map.get(ans_item.question_id)
        if existing_ans:
            existing_ans.selected_option_ids = list(ans_item.selected_option_ids or [])
            existing_ans.written_text = ans_item.written_text
            existing_ans.is_marked_for_review = ans_item.is_marked_for_review
            existing_ans.client_timestamp = ans_item.client_timestamp
            existing_ans.last_saved_at = now
        else:
            new_ans = models.AttemptAnswer(
                id=f"ans_{uuid.uuid4().hex[:12]}",
                attempt_id=attempt.id,
                question_id=ans_item.question_id,
                selected_option_ids=list(ans_item.selected_option_ids or []),
                written_text=ans_item.written_text,
                is_marked_for_review=ans_item.is_marked_for_review,
                client_timestamp=ans_item.client_timestamp,
                last_saved_at=now,
            )
            db.add(new_ans)
            answers_map[ans_item.question_id] = new_ans
        synced_count += 1

    # Log non-conclusive incident events
    for inc_item in (payload.incident_events or []):
        ev_type = inc_item.event_type or inc_item.type or "incident"
        inc_record = models.IncidentEvent(
            id=f"inc_{uuid.uuid4().hex[:12]}",
            attempt_id=attempt.id,
            event_type=ev_type,
            timestamp=inc_item.timestamp or now.isoformat(),
            details=inc_item.details or "",
            created_at=now,
        )
        db.add(inc_record)

    attempt.last_sync_at = now
    db.commit()
    db.refresh(attempt)

    return build_sync_response(attempt, db, now, expires_at, synced_count=synced_count)


def build_sync_response(
    attempt: models.Attempt,
    db: Session,
    now: datetime,
    expires_at: datetime,
    synced_count: int,
) -> schemas.AttemptSyncResponse:
    remaining_seconds = max(0, int((expires_at - now).total_seconds()))
    saved_answers = [
        schemas.SavedAnswerItem(
            question_id=ans.question_id,
            selected_option_ids=ans.selected_option_ids or [],
            written_text=ans.written_text,
            is_marked_for_review=ans.is_marked_for_review,
            last_saved_at=ensure_utc(ans.last_saved_at) if ans.last_saved_at else None,
        )
        for ans in attempt.answers
    ]
    announcements = (
        db.query(models.Announcement)
        .filter(models.Announcement.exam_id == attempt.exam_id)
        .order_by(models.Announcement.created_at.desc())
        .all()
    )
    active_announcements = [
        schemas.AnnouncementItem(
            id=anc.id,
            message=anc.message,
            created_at=ensure_utc(anc.created_at),
        )
        for anc in announcements
    ]
    return schemas.AttemptSyncResponse(
        attempt_id=attempt.id,
        status=attempt.status,
        server_now=now,
        expires_at=expires_at,
        remaining_seconds=remaining_seconds,
        synced_count=synced_count,
        saved_answers=saved_answers,
        active_announcements=active_announcements,
    )


@router.post("/attempts/{attempt_id}/submit", response_model=schemas.AttemptSubmitResponse)
def submit_attempt(
    attempt_id: str,
    payload: Optional[schemas.AttemptSubmitRequest] = None,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    attempt = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attempt not found",
        )

    # RBAC: Only the candidate/user taking the attempt can submit it
    if attempt.candidate_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You can only submit your own attempt",
        )

    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(attempt.expires_at)
    grace_deadline = expires_at + timedelta(seconds=10)

    # If already submitted or graded, return current state idempotently
    if attempt.status in ["submitted", "graded"]:
        return schemas.AttemptSubmitResponse(
            attempt_id=attempt.id,
            status=attempt.status,
            submitted_at=ensure_utc(attempt.submitted_at or attempt.last_sync_at),
            objective_score=attempt.objective_score,
            manual_score=attempt.manual_score,
            total_score=attempt.total_score,
            max_score=attempt.max_score,
            verification_code=attempt.verification_code or "",
            message="Examination attempt already submitted.",
        )

    # Enforce permitted submission window: answers past grace buffer are rejected
    if now <= grace_deadline:
        if payload and payload.answers:
            answers_map = {ans.question_id: ans for ans in attempt.answers}
            valid_snapshot_map = {s.question_id: s for s in attempt.snapshots}
            for ans_item in payload.answers:
                if ans_item.question_id not in valid_snapshot_map:
                    continue
                existing_ans = answers_map.get(ans_item.question_id)
                if existing_ans:
                    existing_ans.selected_option_ids = list(ans_item.selected_option_ids or [])
                    existing_ans.written_text = ans_item.written_text
                    existing_ans.is_marked_for_review = ans_item.is_marked_for_review
                    existing_ans.client_timestamp = ans_item.client_timestamp
                    existing_ans.last_saved_at = now
                else:
                    new_ans = models.AttemptAnswer(
                        id=f"ans_{uuid.uuid4().hex[:12]}",
                        attempt_id=attempt.id,
                        question_id=ans_item.question_id,
                        selected_option_ids=list(ans_item.selected_option_ids or []),
                        written_text=ans_item.written_text,
                        is_marked_for_review=ans_item.is_marked_for_review,
                        client_timestamp=ans_item.client_timestamp,
                        last_saved_at=now,
                    )
                    db.add(new_ans)
                    answers_map[ans_item.question_id] = new_ans
            db.commit()
        attempt.submitted_at = now
    else:
        # Expired past grace buffer: ignore late answers and freeze submitted_at to expires_at
        attempt.submitted_at = expires_at

    exam_engine.grade_attempt(db, attempt)

    return schemas.AttemptSubmitResponse(
        attempt_id=attempt.id,
        status=attempt.status,
        submitted_at=ensure_utc(attempt.submitted_at),
        objective_score=attempt.objective_score,
        manual_score=attempt.manual_score,
        total_score=attempt.total_score,
        max_score=attempt.max_score,
        verification_code=attempt.verification_code or "",
        message="Examination attempt submitted and objective responses graded.",
    )
