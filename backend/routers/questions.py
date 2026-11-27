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

    if question_in.topic is not None:
        question.topic = question_in.topic.strip()
    if question_in.difficulty is not None:
        question.difficulty = question_in.difficulty
    if question_in.question_type is not None:
        question.question_type = question_in.question_type
    if question_in.prompt is not None:
        question.prompt = question_in.prompt.strip()
    if question_in.options is not None:
        question.options = [opt.model_dump() for opt in question_in.options]
    if question_in.correct_option_ids is not None:
        question.correct_option_ids = question_in.correct_option_ids
    if question_in.marks is not None:
        question.marks = question_in.marks
    if question_in.negative_marks is not None:
        question.negative_marks = question_in.negative_marks
    if question_in.marking_scheme is not None:
        question.marking_scheme = question_in.marking_scheme
    if question_in.explanation is not None:
        question.explanation = question_in.explanation

    # Validate updated state
    opt_ids = {opt["id"] if isinstance(opt, dict) else opt.id for opt in question.options}
    if question.question_type == "single_mcq":
        if len(question.options) < 2:
            raise HTTPException(status_code=400, detail="single_mcq must have at least 2 options")
        if len(question.correct_option_ids) != 1 or not set(question.correct_option_ids).issubset(opt_ids):
            raise HTTPException(status_code=400, detail="single_mcq must have exactly 1 valid correct option")
    elif question.question_type == "multi_select":
        if len(question.options) < 2:
            raise HTTPException(status_code=400, detail="multi_select must have at least 2 options")
        if len(question.correct_option_ids) < 1 or not set(question.correct_option_ids).issubset(opt_ids):
            raise HTTPException(status_code=400, detail="multi_select must have at least 1 valid correct option")
    elif question.question_type == "written":
        question.options = []
        question.correct_option_ids = []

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

    db.delete(question)
    db.commit()
    return {"deleted": True, "id": question_id}
