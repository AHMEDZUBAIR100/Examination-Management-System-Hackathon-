import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import (
    require_examiner,
    get_current_active_user,
)
import services.exam_engine as exam_engine

router = APIRouter(prefix="/exams", tags=["Examinations"])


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


def validate_enrollment_targets(
    db: Session,
    candidate_ids: Optional[List[str]] = None,
    emails: Optional[List[str]] = None,
) -> List[str]:
    validated_ids = set()

    if candidate_ids:
        for cid in candidate_ids:
            user = db.query(models.User).filter(models.User.id == cid).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User with ID '{cid}' does not exist",
                )
            if user.role != "candidate":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User '{user.email}' has role '{user.role}'; only active candidates can be enrolled",
                )
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User '{user.email}' is deactivated and cannot be enrolled",
                )
            validated_ids.add(user.id)

    if emails:
        for email_raw in emails:
            email_clean = email_raw.strip().lower()
            if not email_clean:
                continue
            user = db.query(models.User).filter(models.User.email == email_clean).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User with email '{email_clean}' does not exist",
                )
            if user.role != "candidate":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User '{user.email}' has role '{user.role}'; only active candidates can be enrolled",
                )
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User '{user.email}' is deactivated and cannot be enrolled",
                )
            validated_ids.add(user.id)

    return list(validated_ids)


def format_exam_detail(exam: models.Exam, db: Session, user: models.User) -> schemas.ExamDetailResponse:
    now = datetime.now(timezone.utc)
    exam_start = ensure_utc(exam.start_time)
    exam_end = ensure_utc(exam.end_time)

    # Question IDs & Questions
    q_ids = [eq.question_id for eq in exam.exam_questions]
    question_count = len(q_ids)

    # Enrolled Candidate IDs
    cand_ids = [en.candidate_id for en in exam.enrollments]
    cand_count = len(cand_ids)

    # For Examiner/Admin
    questions_list = None
    enrolled_candidates_list = None

    if user.role in ["admin", "examiner"]:
        # Fetch question details
        if q_ids:
            questions_list = (
                db.query(models.Question)
                .filter(models.Question.id.in_(q_ids))
                .all()
            )
            # Maintain order
            q_map = {q.id: q for q in questions_list}
            questions_list = [
                schemas.QuestionResponse.model_validate(q_map[qid])
                for qid in q_ids
                if qid in q_map
            ]
        else:
            questions_list = []

        if cand_ids:
            cand_users = (
                db.query(models.User)
                .filter(models.User.id.in_(cand_ids))
                .all()
            )
            enrolled_candidates_list = [
                schemas.EnrolledCandidateInfo(
                    id=u.id, full_name=u.full_name, email=u.email
                )
                for u in cand_users
            ]
        else:
            enrolled_candidates_list = []

    # Candidate specific dynamic fields
    availability_status = None
    my_attempt_id = None
    my_attempt_status = None
    my_score = None

    if user.role == "candidate":
        # Check candidate attempt
        attempt = (
            db.query(models.Attempt)
            .filter(
                models.Attempt.exam_id == exam.id,
                models.Attempt.candidate_id == user.id,
                models.Attempt.is_sandbox == False,
            )
            .first()
        )
        if attempt:
            if attempt.status == "in_progress":
                exam_engine.check_and_finalize_if_expired(db, attempt)
            my_attempt_id = attempt.id
            my_attempt_status = attempt.status
            if exam.results_published:
                my_score = attempt.total_score

        if attempt and attempt.status in ["submitted", "graded"]:
            availability_status = "completed"
        elif now < exam_start:
            availability_status = "upcoming"
        elif exam_start <= now <= exam_end and exam.status in ["published", "ongoing"]:
            availability_status = "available_now"
        else:
            availability_status = "completed"

    return schemas.ExamDetailResponse(
        id=exam.id,
        title=exam.title,
        instructions=exam.instructions or "",
        start_time=exam_start,
        end_time=exam_end,
        duration_minutes=exam.duration_minutes,
        total_marks=exam.total_marks,
        status=exam.status,
        results_published=exam.results_published,
        randomize_questions=exam.randomize_questions,
        randomize_options=exam.randomize_options,
        balanced_difficulty=exam.balanced_difficulty,
        difficulty_distribution=exam.difficulty_distribution,
        question_count=question_count,
        question_ids=q_ids if user.role in ["admin", "examiner"] else [],
        questions=questions_list,
        enrolled_candidate_count=cand_count,
        enrolled_candidate_ids=cand_ids if user.role in ["admin", "examiner"] else [],
        enrolled_candidates=enrolled_candidates_list,
        created_by=exam.created_by,
        created_at=ensure_utc(exam.created_at),
        availability_status=availability_status,
        my_attempt_id=my_attempt_id,
        my_attempt_status=my_attempt_status,
        my_score=my_score,
    )


@router.get("", response_model=List[schemas.ExamDetailResponse])
def list_exams(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    if current_user.role == "candidate":
        # Return ONLY non-draft exams where the candidate is enrolled
        enrolled_exam_ids = [
            en.exam_id
            for en in db.query(models.ExamEnrollment.exam_id)
            .filter(models.ExamEnrollment.candidate_id == current_user.id)
            .all()
        ]

        exams = (
            db.query(models.Exam)
            .filter(
                models.Exam.id.in_(enrolled_exam_ids),
                models.Exam.status != "draft",
            )
            .order_by(models.Exam.start_time.asc())
            .all()
        )
    elif current_user.role == "examiner":
        # Examiners may view only exams they own (created_by)
        exams = (
            db.query(models.Exam)
            .filter(models.Exam.created_by == current_user.id)
            .order_by(models.Exam.created_at.desc())
            .all()
        )
    else:
        # Admin sees all exams
        exams = db.query(models.Exam).order_by(models.Exam.created_at.desc()).all()

    return [format_exam_detail(exam, db, current_user) for exam in exams]


@router.get("/{exam_id}", response_model=schemas.ExamDetailResponse)
def get_exam(
    exam_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam '{exam_id}' not found",
        )

    if current_user.role == "candidate":
        is_enrolled = (
            db.query(models.ExamEnrollment)
            .filter(
                models.ExamEnrollment.exam_id == exam_id,
                models.ExamEnrollment.candidate_id == current_user.id,
            )
            .first()
        )
        if not is_enrolled or exam.status == "draft":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this exam",
            )
    else:
        check_exam_ownership(exam, current_user, action="view")

    return format_exam_detail(exam, db, current_user)


def validate_question_ids(
    db: Session, question_ids: Optional[List[str]]
) -> Tuple[List[models.Question], float]:
    """
    Validates that:
    1. No duplicate question IDs are supplied.
    2. Every supplied question_id exists in the database.
    Returns:
    - Ordered list of Question models preserving request order.
    - Accurately calculated total_marks.
    """
    if not question_ids:
        return [], 0.0

    # Reject duplicate question IDs
    seen = set()
    duplicates = []
    for qid in question_ids:
        if qid in seen and qid not in duplicates:
            duplicates.append(qid)
        seen.add(qid)
    if duplicates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Duplicate question IDs supplied: {duplicates}",
        )

    # Query all question IDs
    found_questions = (
        db.query(models.Question)
        .filter(models.Question.id.in_(question_ids))
        .all()
    )
    found_map = {q.id: q for q in found_questions}

    missing_ids = [qid for qid in question_ids if qid not in found_map]
    if missing_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"The following question IDs do not exist: {missing_ids}",
        )

    # Preserve requested order and calculate total_marks
    ordered_questions = [found_map[qid] for qid in question_ids]
    total_marks = sum(q.marks for q in ordered_questions)
    return ordered_questions, total_marks


def compute_exam_total_marks(
    questions: List[models.Question],
    balanced_difficulty: bool,
    difficulty_distribution: Optional[dict],
) -> float:
    if not questions:
        return 0.0
    if balanced_difficulty and difficulty_distribution and any(v > 0 for v in difficulty_distribution.values()):
        total = 0.0
        for diff in ["easy", "medium", "hard"]:
            quota = difficulty_distribution.get(diff, 0)
            if quota > 0:
                tier_qs = [q for q in questions if q.difficulty == diff]
                total += sum(float(q.marks) for q in tier_qs[:quota])
        return round(total, 2)
    return round(sum(float(q.marks) for q in questions), 2)


@router.post("", response_model=schemas.ExamDetailResponse, status_code=status.HTTP_201_CREATED)
def create_exam(
    exam_in: schemas.ExamCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    start_utc = ensure_utc(exam_in.start_time)
    end_utc = ensure_utc(exam_in.end_time)

    # Validate questions first before creating the exam
    ordered_questions, _ = validate_question_ids(db, exam_in.question_ids)
    total_marks = compute_exam_total_marks(
        ordered_questions,
        exam_in.balanced_difficulty,
        exam_in.difficulty_distribution,
    )

    # Validate enrollment targets if supplied during exam creation
    validated_candidate_ids = []
    if exam_in.enrolled_candidate_ids:
        validated_candidate_ids = validate_enrollment_targets(
            db,
            candidate_ids=exam_in.enrolled_candidate_ids,
        )

    exam_id = f"exm_{uuid.uuid4().hex[:12]}"

    new_exam = models.Exam(
        id=exam_id,
        title=exam_in.title.strip(),
        instructions=exam_in.instructions or "",
        start_time=start_utc,
        end_time=end_utc,
        duration_minutes=exam_in.duration_minutes,
        total_marks=total_marks,
        status="draft",
        results_published=False,
        randomize_questions=exam_in.randomize_questions,
        randomize_options=exam_in.randomize_options,
        balanced_difficulty=exam_in.balanced_difficulty,
        difficulty_distribution=exam_in.difficulty_distribution,
        created_by=current_user.id,
    )
    db.add(new_exam)
    db.flush()

    # Link questions
    if ordered_questions:
        for idx, q in enumerate(ordered_questions):
            eq = models.ExamQuestion(
                exam_id=exam_id,
                question_id=q.id,
                display_order=idx + 1,
            )
            db.add(eq)

    # Link candidates
    if validated_candidate_ids:
        for cid in validated_candidate_ids:
            en = models.ExamEnrollment(
                exam_id=exam_id,
                candidate_id=cid,
            )
            db.add(en)

    db.commit()
    db.refresh(new_exam)
    return format_exam_detail(new_exam, db, current_user)


@router.put("/{exam_id}", response_model=schemas.ExamDetailResponse)
@router.patch("/{exam_id}", response_model=schemas.ExamDetailResponse)
def update_exam(
    exam_id: str,
    exam_in: schemas.ExamUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam '{exam_id}' not found",
        )

    check_exam_ownership(exam, current_user, action="modify")

    # Time normalization to compatible UTC-aware values
    current_start = ensure_utc(exam.start_time)
    current_end = ensure_utc(exam.end_time)

    target_start = (
        ensure_utc(exam_in.start_time)
        if exam_in.start_time is not None
        else current_start
    )
    target_end = (
        ensure_utc(exam_in.end_time)
        if exam_in.end_time is not None
        else current_end
    )

    if target_end <= target_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_time must be after start_time",
        )

    if exam_in.duration_minutes is not None:
        if exam_in.duration_minutes <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="duration_minutes must be greater than 0",
            )

    # Validate question_ids FIRST before touching database
    ordered_questions = None
    new_total_marks = None
    if exam_in.question_ids is not None:
        ordered_questions, new_total_marks = validate_question_ids(db, exam_in.question_ids)

    # Validate enrollment targets if supplied during update
    validated_candidate_ids = None
    if exam_in.enrolled_candidate_ids is not None:
        validated_candidate_ids = validate_enrollment_targets(
            db,
            candidate_ids=exam_in.enrolled_candidate_ids,
        )

    # Lifecycle checks: prevent bypassing question count and schedule checks
    target_status = exam_in.status if exam_in.status is not None else exam.status
    target_q_count = (
        len(ordered_questions)
        if ordered_questions is not None
        else len(exam.exam_questions)
    )

    if target_status in ["published", "ongoing"]:
        if target_q_count == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot transition or maintain exam as published/ongoing with 0 questions",
            )
        if target_end <= target_start:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot publish exam: invalid time window (end_time must be after start_time)",
            )

    # Apply valid updates
    if exam_in.title is not None:
        exam.title = exam_in.title.strip()
    if exam_in.instructions is not None:
        exam.instructions = exam_in.instructions
    if exam_in.start_time is not None:
        exam.start_time = target_start
    if exam_in.end_time is not None:
        exam.end_time = target_end
    if exam_in.duration_minutes is not None:
        exam.duration_minutes = exam_in.duration_minutes

    if exam_in.status is not None:
        if exam_in.status == "published":
            now = datetime.now(timezone.utc)
            if target_start <= now <= target_end:
                exam.status = "ongoing"
            else:
                exam.status = "published"
        else:
            exam.status = exam_in.status

    if exam_in.randomize_questions is not None:
        exam.randomize_questions = exam_in.randomize_questions
    if exam_in.randomize_options is not None:
        exam.randomize_options = exam_in.randomize_options
    if exam_in.balanced_difficulty is not None:
        exam.balanced_difficulty = exam_in.balanced_difficulty
    if "difficulty_distribution" in exam_in.model_fields_set:
        exam.difficulty_distribution = exam_in.difficulty_distribution

    # If question_ids provided and validated, replace ExamQuestions
    if ordered_questions is not None:
        db.query(models.ExamQuestion).filter(models.ExamQuestion.exam_id == exam_id).delete()
        for idx, q in enumerate(ordered_questions):
            eq = models.ExamQuestion(
                exam_id=exam_id,
                question_id=q.id,
                display_order=idx + 1,
            )
            db.add(eq)

    if (
        ordered_questions is not None
        or exam_in.balanced_difficulty is not None
        or "difficulty_distribution" in exam_in.model_fields_set
    ):
        if ordered_questions is not None:
            pool_questions = ordered_questions
        else:
            q_ids = [eq.question_id for eq in exam.exam_questions]
            if q_ids:
                q_rows = db.query(models.Question).filter(models.Question.id.in_(q_ids)).all()
                q_map = {q.id: q for q in q_rows}
                pool_questions = [q_map[qid] for qid in q_ids if qid in q_map]
            else:
                pool_questions = []
        exam.total_marks = compute_exam_total_marks(
            pool_questions,
            exam.balanced_difficulty,
            exam.difficulty_distribution,
        )

    # If enrolled_candidate_ids provided, update enrollments
    if validated_candidate_ids is not None:
        db.query(models.ExamEnrollment).filter(models.ExamEnrollment.exam_id == exam_id).delete()
        for cid in validated_candidate_ids:
            en = models.ExamEnrollment(
                exam_id=exam_id,
                candidate_id=cid,
            )
            db.add(en)

    db.commit()
    db.refresh(exam)
    return format_exam_detail(exam, db, current_user)


@router.delete("/{exam_id}")
def delete_exam(
    exam_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam '{exam_id}' not found",
        )

    check_exam_ownership(exam, current_user, action="delete")

    # Protect completed/real attempts from erasure (Problem Statement Sec 3.8)
    has_real_attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.exam_id == exam_id,
            models.Attempt.is_sandbox == False,
        )
        .first()
    )
    if has_real_attempts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete an examination that has recorded candidate attempts.",
        )

    # Clean up any temporary sandbox preview attempts before deleting the exam
    sandbox_attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.exam_id == exam_id,
            models.Attempt.is_sandbox == True,
        )
        .all()
    )
    for sbx in sandbox_attempts:
        db.delete(sbx)

    db.delete(exam)
    db.commit()
    return {"deleted": True, "id": exam_id}


@router.post("/{exam_id}/enroll", response_model=schemas.ExamEnrollResponse)
def enroll_candidates(
    exam_id: str,
    payload: schemas.ExamEnrollRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam '{exam_id}' not found",
        )

    check_exam_ownership(exam, current_user, action="enroll candidates in")

    # Validate all candidate targets (both IDs and emails)
    candidate_ids_to_add = validate_enrollment_targets(
        db,
        candidate_ids=payload.candidate_ids,
        emails=payload.emails,
    )

    # Existing enrollments
    existing_enrolled = {
        en.candidate_id
        for en in db.query(models.ExamEnrollment.candidate_id)
        .filter(models.ExamEnrollment.exam_id == exam_id)
        .all()
    }

    new_to_insert = set(candidate_ids_to_add) - existing_enrolled
    for cid in new_to_insert:
        db.add(models.ExamEnrollment(exam_id=exam_id, candidate_id=cid))

    db.commit()

    all_enrolled = [
        en.candidate_id
        for en in db.query(models.ExamEnrollment.candidate_id)
        .filter(models.ExamEnrollment.exam_id == exam_id)
        .all()
    ]

    return schemas.ExamEnrollResponse(
        exam_id=exam_id,
        enrolled_count=len(all_enrolled),
        enrolled_candidate_ids=all_enrolled,
    )


@router.post("/{exam_id}/publish", response_model=schemas.ExamDetailResponse)
def publish_exam(
    exam_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam '{exam_id}' not found",
        )

    check_exam_ownership(exam, current_user, action="publish")

    # Validation: question_count > 0
    question_count = (
        db.query(models.ExamQuestion)
        .filter(models.ExamQuestion.exam_id == exam_id)
        .count()
    )
    if question_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot publish an exam with 0 questions",
        )

    # Validation: start_time < end_time
    start_utc = ensure_utc(exam.start_time)
    end_utc = ensure_utc(exam.end_time)
    if end_utc <= start_utc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot publish exam: invalid time window (end_time must be after start_time)",
        )

    now = datetime.now(timezone.utc)
    if start_utc <= now <= end_utc:
        exam.status = "ongoing"
    else:
        exam.status = "published"

    db.commit()
    db.refresh(exam)
    return format_exam_detail(exam, db, current_user)


@router.post("/{exam_id}/status", response_model=schemas.ExamDetailResponse)
def update_exam_status(
    exam_id: str,
    payload: schemas.ExamStatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam '{exam_id}' not found",
        )

    check_exam_ownership(exam, current_user, action="change status of")

    if payload.status in ["published", "ongoing"]:
        question_count = (
            db.query(models.ExamQuestion)
            .filter(models.ExamQuestion.exam_id == exam_id)
            .count()
        )
        if question_count == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot transition exam to published/ongoing with 0 questions",
            )
        start_utc = ensure_utc(exam.start_time)
        end_utc = ensure_utc(exam.end_time)
        if end_utc <= start_utc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot transition exam: invalid time window",
            )

    exam.status = payload.status
    db.commit()
    db.refresh(exam)
    return format_exam_detail(exam, db, current_user)
