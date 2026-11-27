import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from database import get_db
import models
import schemas
from auth import require_examiner

router = APIRouter(prefix="/questions", tags=["Question Bank"])


@router.get("", response_model=List[schemas.QuestionResponse])
def list_questions(
    topic: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    question_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    query = db.query(models.Question)
    if topic:
        query = query.filter(models.Question.topic == topic)
    if difficulty:
        query = query.filter(models.Question.difficulty == difficulty)
    if question_type:
        query = query.filter(models.Question.question_type == question_type)
    if search:
        search_fmt = f"%{search.strip()}%"
        query = query.filter(
            or_(models.Question.prompt.ilike(search_fmt), models.Question.topic.ilike(search_fmt))
        )

    questions = query.order_by(models.Question.created_at.desc()).offset(skip).limit(limit).all()
    return questions


@router.get("/{question_id}", response_model=schemas.QuestionResponse)
def get_question(
    question_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    question = db.query(models.Question).filter(models.Question.id == question_id).first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question '{question_id}' not found",
        )
    return question


@router.post("", response_model=schemas.QuestionResponse, status_code=status.HTTP_201_CREATED)
def create_question(
    question_in: schemas.QuestionCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    question_id = f"qst_{uuid.uuid4().hex[:12]}"

    options_data = [opt.model_dump() for opt in question_in.options]

    new_question = models.Question(
        id=question_id,
        topic=question_in.topic.strip(),
        difficulty=question_in.difficulty,
        question_type=question_in.question_type,
        prompt=question_in.prompt.strip(),
        options=options_data,
        correct_option_ids=question_in.correct_option_ids,
        marks=question_in.marks,
        negative_marks=question_in.negative_marks,
        marking_scheme=question_in.marking_scheme,
        explanation=question_in.explanation,
        created_by=current_user.id,
    )

    db.add(new_question)
    db.commit()
    db.refresh(new_question)
    return new_question


@router.put("/{question_id}", response_model=schemas.QuestionResponse)
@router.patch("/{question_id}", response_model=schemas.QuestionResponse)
def update_question(
    question_id: str,
    question_in: schemas.QuestionUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    question = db.query(models.Question).filter(models.Question.id == question_id).first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question '{question_id}' not found",
        )

    # Compute prospective full updated state first before touching ORM object
    target_topic = (
        question_in.topic.strip()
        if question_in.topic is not None
        else question.topic
    )
    target_difficulty = (
        question_in.difficulty
        if question_in.difficulty is not None
        else question.difficulty
    )
    target_question_type = (
        question_in.question_type
        if question_in.question_type is not None
        else question.question_type
    )
    target_prompt = (
        question_in.prompt.strip()
        if question_in.prompt is not None
        else question.prompt
    )
    target_options = (
        [opt.model_dump() for opt in question_in.options]
        if question_in.options is not None
        else list(question.options or [])
    )
    target_correct_option_ids = (
        question_in.correct_option_ids
        if question_in.correct_option_ids is not None
        else list(question.correct_option_ids or [])
    )
    target_marks = (
        question_in.marks
        if question_in.marks is not None
        else question.marks
    )
    target_negative_marks = (
        question_in.negative_marks
        if question_in.negative_marks is not None
        else question.negative_marks
    )
    target_marking_scheme = (
        question_in.marking_scheme
        if question_in.marking_scheme is not None
        else question.marking_scheme
    )
    target_explanation = (
        question_in.explanation
        if "explanation" in question_in.model_fields_set
        else question.explanation
    )

    # Validate overall prospective state
    if not target_topic:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="topic cannot be empty")
    if not target_prompt:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="prompt cannot be empty")
    if target_marks <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="marks must be greater than 0")
    if target_negative_marks < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="negative_marks cannot be negative")

    opt_ids = {opt["id"] if isinstance(opt, dict) else opt.id for opt in target_options}

    if target_question_type == "single_mcq":
        if len(target_options) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="single_mcq question must have at least 2 options",
            )
        if len(target_correct_option_ids) != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="single_mcq question must have exactly 1 correct option ID",
            )
        if not set(target_correct_option_ids).issubset(opt_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="correct_option_ids must correspond to provided options",
            )
    elif target_question_type == "multi_select":
        if len(target_options) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="multi_select question must have at least 2 options",
            )
        if len(target_correct_option_ids) < 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="multi_select question must have at least 1 correct option ID",
            )
        if not set(target_correct_option_ids).issubset(opt_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="correct_option_ids must correspond to provided options",
            )
    elif target_question_type == "written":
        target_options = []
        target_correct_option_ids = []

    # All validations passed; safely apply changes to the persistent model
    marks_changed = question.marks != target_marks
    difficulty_changed = question.difficulty != target_difficulty
    question.topic = target_topic
    question.difficulty = target_difficulty
    question.question_type = target_question_type
    question.prompt = target_prompt
    question.options = target_options
    question.correct_option_ids = target_correct_option_ids
    question.marks = target_marks
    question.negative_marks = target_negative_marks
    question.marking_scheme = target_marking_scheme
    question.explanation = target_explanation

    db.flush()

    # If question marks or difficulty changed, recalculate total_marks on any exam assigned this question
    if marks_changed or difficulty_changed:
        from routers.exams import compute_exam_total_marks

        affected_exam_ids = [
            eq.exam_id
            for eq in db.query(models.ExamQuestion.exam_id)
            .filter(models.ExamQuestion.question_id == question_id)
            .distinct()
            .all()
        ]
        for eid in affected_exam_ids:
            exam_obj = db.query(models.Exam).filter(models.Exam.id == eid).first()
            if exam_obj:
                q_ids = [eq.question_id for eq in exam_obj.exam_questions]
                if q_ids:
                    exam_questions = (
                        db.query(models.Question)
                        .filter(models.Question.id.in_(q_ids))
                        .all()
                    )
                    q_map = {q.id: q for q in exam_questions}
                    ordered_exam_questions = [q_map[qid] for qid in q_ids if qid in q_map]
                    exam_obj.total_marks = compute_exam_total_marks(
                        ordered_exam_questions,
                        exam_obj.balanced_difficulty,
                        exam_obj.difficulty_distribution,
                    )
                else:
                    exam_obj.total_marks = 0.0

    db.commit()
    db.refresh(question)
    return question


@router.delete("/{question_id}")
def delete_question(
    question_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    question = db.query(models.Question).filter(models.Question.id == question_id).first()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Question '{question_id}' not found",
        )

    # Prevent deleting a question while it is assigned to any examination
    assigned_link = (
        db.query(models.ExamQuestion)
        .filter(models.ExamQuestion.question_id == question_id)
        .first()
    )
    if assigned_link:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete question while it is assigned to an examination. Remove it from the examination first.",
        )

    db.delete(question)
    db.commit()
    return {"deleted": True, "id": question_id}
