import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from database import get_db
import models
import schemas
from auth import (
    require_admin,
    require_examiner,
    get_current_active_user,
    get_password_hash,
)

router = APIRouter(tags=["Admin & User Management"])


@router.get("/admin/users", response_model=List[schemas.UserResponse])
def list_users(
    role: Optional[str] = Query(None, description="Filter by role: admin | examiner | candidate"),
    search: Optional[str] = Query(None, description="Search by name or email"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    # SPEC Rule: Allowed roles: admin, and examiner when querying ?role=candidate for enrollment
    if current_user.role == "examiner":
        if role != "candidate":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Examiners may only query users with ?role=candidate",
            )
    elif current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    query = db.query(models.User)
    if role:
        query = query.filter(models.User.role == role)
    if search:
        search_fmt = f"%{search.strip()}%"
        query = query.filter(
            or_(models.User.full_name.ilike(search_fmt), models.User.email.ilike(search_fmt))
        )

    users = query.offset(skip).limit(limit).all()
    return users


@router.get("/candidates", response_model=List[schemas.UserResponse])
def get_candidates(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_examiner),
):
    # Convenience alias for examiner and admin to fetch all active candidates for Exam Builder enrollment
    return (
        db.query(models.User)
        .filter(models.User.role == "candidate", models.User.is_active == True)
        .order_by(models.User.full_name.asc())
        .all()
    )


@router.post("/admin/users", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    user_in: schemas.UserCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    normalized_email = user_in.email.strip().lower()
    existing = db.query(models.User).filter(models.User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with email '{normalized_email}' already exists",
        )

    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    hashed_pw = get_password_hash(user_in.password)

    new_user = models.User(
        id=user_id,
        email=normalized_email,
        full_name=user_in.full_name.strip(),
        hashed_password=hashed_pw,
        role=user_in.role,
        is_active=user_in.is_active,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.patch("/admin/users/{user_id}", response_model=schemas.UserResponse)
@router.put("/admin/users/{user_id}", response_model=schemas.UserResponse)
def update_user(
    user_id: str,
    user_in: schemas.UserUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_user.id:
        if user_in.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate your own admin account",
            )
        if user_in.role is not None and user_in.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote your own admin account",
            )

    if user_in.email is not None:
        normalized_email = user_in.email.strip().lower()
        if normalized_email != user.email:
            existing = db.query(models.User).filter(models.User.email == normalized_email).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User with email '{normalized_email}' already exists",
                )
            user.email = normalized_email

    if user_in.full_name is not None:
        user.full_name = user_in.full_name.strip()

    if user_in.role is not None:
        user.role = user_in.role

    if user_in.is_active is not None:
        user.is_active = user_in.is_active

    if user_in.password:
        user.hashed_password = get_password_hash(user_in.password)

    db.commit()
    db.refresh(user)
    return user


@router.delete("/admin/users/{user_id}")
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_admin),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own admin account",
        )

    # Protect completed/real attempts from erasure (Problem Statement Sec 3.8)
    has_real_attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.candidate_id == user_id,
            models.Attempt.is_sandbox == False,
        )
        .first()
    )
    if has_real_attempts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete user with recorded examination attempts. Deactivate the account instead to retain attempt history.",
        )

    # Clean up any temporary sandbox preview attempts owned by this user
    sandbox_attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.candidate_id == user_id,
            models.Attempt.is_sandbox == True,
        )
        .all()
    )
    for sbx in sandbox_attempts:
        db.delete(sbx)

    # Nullify created_by references before deleting user to avoid FK constraint failures
    db.query(models.Question).filter(models.Question.created_by == user_id).update(
        {models.Question.created_by: None}, synchronize_session=False
    )
    db.query(models.Exam).filter(models.Exam.created_by == user_id).update(
        {models.Exam.created_by: None}, synchronize_session=False
    )
    db.query(models.Announcement).filter(models.Announcement.created_by == user_id).update(
        {models.Announcement.created_by: None}, synchronize_session=False
    )

    db.delete(user)
    db.commit()
    return {"deleted": True, "id": user_id}
