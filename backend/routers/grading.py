import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import (
    get_current_active_user,
    require_examiner,
)
import services.exam_engine as exam_engine

router = APIRouter(tags=["Grading & Results"])


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def check_exam_ownership(exam: models.Exam, current_user: models.User, action: str = "manage"):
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


def build_candidate_submission(attempt: models.Attempt) -> schemas.CandidateSubmission:
    candidate = attempt.candidate
    sorted_snapshots = sorted(attempt.snapshots, key=lambda s: s.display_order)
    answers_map = {a.question_id: a for a in attempt.answers}

    responses: List[schemas.SubmissionResponseItem] = []
    for snap in sorted_snapshots:
        ans = answers_map.get(snap.question_id)
        responses.append(
            schemas.SubmissionResponseItem(
                question_id=snap.question_id,
                order=snap.display_order,
                topic=snap.topic,
                difficulty=snap.difficulty,
                question_type=snap.question_type,
                prompt=snap.prompt,
                options=[schemas.QuestionOption(**opt) if isinstance(opt, dict) else opt for opt in (snap.options or [])],
                correct_option_ids=list(snap.correct_option_ids or []),
                selected_option_ids=list(ans.selected_option_ids or []) if ans else [],
                written_text=ans.written_text if ans else None,
                marks=snap.marks,
                negative_marks=snap.negative_marks,
                awarded_marks=ans.awarded_marks if ans else None,
                is_manually_graded=ans.is_manually_graded if ans else False,
                feedback=ans.examiner_feedback if ans else None,
            )
        )

    return schemas.CandidateSubmission(
        attempt_id=attempt.id,
        exam_id=attempt.exam_id,
        candidate_id=attempt.candidate_id,
        candidate_name=candidate.full_name if candidate else "Unknown Candidate",
        candidate_email=candidate.email if candidate else "",
        status=attempt.status,
        started_at=ensure_utc(attempt.started_at),
        submitted_at=ensure_utc(attempt.submitted_at) if attempt.submitted_at else None,
        objective_score=attempt.objective_score,
        manual_score=attempt.manual_score,
        total_score=attempt.total_score,
        max_score=attempt.max_score,
        verification_code=attempt.verification_code,
        responses=responses,
    )


@router.get("/exams/{exam_id}/submissions", response_model=List[schemas.CandidateSubmission])
def get_exam_submissions(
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

    check_exam_ownership(exam, current_user, action="view submissions for")

    # Strictly exclude sandbox attempts
    attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.exam_id == exam.id,
            models.Attempt.is_sandbox == False,
        )
        .order_by(models.Attempt.started_at.desc())
        .all()
    )

    for att in attempts:
        if att.status == "in_progress":
            exam_engine.check_and_finalize_if_expired(db, att)

    return [build_candidate_submission(att) for att in attempts]


@router.post("/attempts/{attempt_id}/grade", response_model=schemas.CandidateSubmission)
def grade_attempt_manually(
    attempt_id: str,
    payload: schemas.GradeAttemptRequest,
    current_user: models.User = Depends(require_examiner),
    db: Session = Depends(get_db),
):
    attempt = db.query(models.Attempt).filter(models.Attempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attempt not found",
        )

    if attempt.status == "in_progress":
        exam_engine.check_and_finalize_if_expired(db, attempt)

    check_exam_ownership(attempt.exam, current_user, action="grade")

    if attempt.status == "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot grade an in-progress attempt",
        )

    snapshots_map = {s.question_id: s for s in attempt.snapshots}

    # Validate all grades first
    for item in payload.grades:
        snap = snapshots_map.get(item.question_id)
        if not snap:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question ID '{item.question_id}' is not part of this attempt",
            )
        if item.awarded_marks < 0.0 or item.awarded_marks > snap.marks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Awarded marks ({item.awarded_marks}) must be between 0 and {snap.marks} for question '{item.question_id}'",
            )

    # Apply manual scores
    now = datetime.now(timezone.utc)
    answers_map = {a.question_id: a for a in attempt.answers}
    for item in payload.grades:
        ans = answers_map.get(item.question_id)
        if not ans:
            ans = models.AttemptAnswer(
                id=f"ans_{uuid.uuid4().hex[:12]}",
                attempt_id=attempt.id,
                question_id=item.question_id,
                selected_option_ids=[],
                written_text=None,
                client_timestamp=None,
                last_saved_at=now,
            )
            db.add(ans)
            answers_map[item.question_id] = ans

        ans.awarded_marks = float(item.awarded_marks)
        ans.is_manually_graded = True
        ans.examiner_feedback = item.feedback

    db.commit()

    # Recalculate attempt score and status (force_status="graded" per SPEC 8)
    exam_engine.grade_attempt(db, attempt, force_status="graded")

    return build_candidate_submission(attempt)


@router.post("/exams/{exam_id}/publish-results", response_model=schemas.PublishResultsResponse)
def publish_exam_results(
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

    check_exam_ownership(exam, current_user, action="publish results for")

    exam.results_published = True
    exam.status = "completed"

    # Fetch all non-sandbox attempts
    non_sandbox_attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.exam_id == exam.id,
            models.Attempt.is_sandbox == False,
        )
        .all()
    )

    published_count = len(non_sandbox_attempts)
    for att in non_sandbox_attempts:
        if att.status == "in_progress":
            exam_engine.check_and_finalize_if_expired(db, att)
        if att.status == "in_progress":
            att.submitted_at = ensure_utc(att.expires_at)
            exam_engine.grade_attempt(db, att, force_status="graded")
        elif att.status == "submitted":
            att.status = "graded"

    db.commit()

    return schemas.PublishResultsResponse(
        exam_id=exam.id,
        status=exam.status,
        results_published=True,
        published_attempts_count=published_count,
        message="Results published successfully.",
    )


@router.get("/attempts/{attempt_id}/result", response_model=schemas.AttemptResultResponse)
def get_attempt_result(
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

    if attempt.status == "in_progress":
        exam_engine.check_and_finalize_if_expired(db, attempt)

    exam = attempt.exam

    # RBAC & Visibility check
    if current_user.role == "candidate":
        if attempt.candidate_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot view another candidate's results",
            )
        if not exam.results_published and not attempt.is_sandbox:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Results have not been published for this exam yet.",
            )
    elif current_user.role == "examiner":
        if exam.created_by != current_user.id and attempt.candidate_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this result",
            )

    percentage = round((attempt.total_score / attempt.max_score) * 100.0, 1) if attempt.max_score > 0 else 0.0
    letter_grade = exam_engine.compute_letter_grade(percentage)
    verify_url = f"/verify/{attempt.verification_code}" if attempt.verification_code else None
    pdf_url = f"/reports/{attempt.id}/pdf"

    sorted_snapshots = sorted(attempt.snapshots, key=lambda s: s.display_order)
    answers_map = {a.question_id: a for a in attempt.answers}

    breakdown: List[schemas.QuestionBreakdownItem] = []
    for snap in sorted_snapshots:
        ans = answers_map.get(snap.question_id)
        breakdown.append(
            schemas.QuestionBreakdownItem(
                question_id=snap.question_id,
                order=snap.display_order,
                topic=snap.topic,
                difficulty=snap.difficulty,
                question_type=snap.question_type,
                prompt=snap.prompt,
                options=[schemas.QuestionOption(**opt) if isinstance(opt, dict) else opt for opt in (snap.options or [])],
                correct_option_ids=list(snap.correct_option_ids or []),
                selected_option_ids=list(ans.selected_option_ids or []) if ans else [],
                written_text=ans.written_text if ans else None,
                marks=snap.marks,
                awarded_marks=float(ans.awarded_marks) if (ans and ans.awarded_marks is not None) else 0.0,
                feedback=ans.examiner_feedback if ans else None,
            )
        )

    candidate = attempt.candidate
    return schemas.AttemptResultResponse(
        attempt_id=attempt.id,
        exam_id=exam.id,
        exam_title=exam.title,
        candidate_name=candidate.full_name if candidate else "Candidate",
        candidate_email=candidate.email if candidate else "",
        status=attempt.status,
        results_published=exam.results_published,
        started_at=ensure_utc(attempt.started_at),
        submitted_at=ensure_utc(attempt.submitted_at) if attempt.submitted_at else None,
        objective_score=attempt.objective_score,
        manual_score=attempt.manual_score,
        total_score=attempt.total_score,
        max_score=attempt.max_score,
        percentage=percentage,
        grade=letter_grade,
        verification_code=attempt.verification_code,
        verify_url=verify_url,
        pdf_download_url=pdf_url,
        breakdown=breakdown,
    )
