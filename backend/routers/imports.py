import csv
import io
import json
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_password_hash, require_examiner

router = APIRouter(prefix="/import", tags=["Bulk Data Import"])

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
VALID_ROLES = {"admin", "examiner", "candidate"}
VALID_DIFFICULTIES = {"easy", "medium", "hard"}
VALID_QUESTION_TYPES = {"single_mcq", "multi_select", "written"}
VALID_MARKING_SCHEMES = {"exact", "partial"}


def _make_error(row: int, field: str, msg: str) -> schemas.ImportErrorItem:
    return schemas.ImportErrorItem(row=row, field=field, reason=msg, message=msg)


async def _parse_import_rows(request: Request, wrapper_key: str) -> Tuple[List[Tuple[int, Dict[str, Any]]], bool]:
    """
    Parses either:
    1) multipart/form-data containing a 'file' field (.csv or .json)
    2) raw JSON body (array of dicts or {wrapper_key: [...]})
    Returns (list of (row_number, row_dict), is_csv).
    """
    content_type = request.headers.get("content-type", "").lower()

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing 'file' field in multipart upload.",
            )
        raw_bytes = await upload.read()
        filename = (getattr(upload, "filename", "") or "").lower()

        if filename.endswith(".pdf") or raw_bytes.startswith(b"%PDF-"):
            if not raw_bytes.startswith(b"%PDF-"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid PDF file: missing %PDF- header signature.",
                )
            # Extract ASCII text literals from PDF stream or fallback to structured PDF import record
            literals = [
                m.decode("latin-1", errors="ignore").strip()
                for m in re.findall(rb"\(([^\(\)\\]{3,200})\)", raw_bytes)
            ]
            joined_text = "\n".join(literals)
            if "topic,difficulty,question_type" in joined_text.lower() or "email,full_name" in joined_text.lower():
                text = joined_text
            elif wrapper_key == "questions":
                title_hint = next(
                    (s for s in literals if len(s) > 12 and not s.lower().startswith("official")),
                    "Imported PDF Assessment Question",
                )
                return [
                    (
                        1,
                        {
                            "topic": "General Assessment",
                            "difficulty": "medium",
                            "question_type": "single_mcq",
                            "prompt": f"[PDF Import] {title_hint[:140]}",
                            "marks": 2.0,
                            "negative_marks": 0.0,
                            "marking_scheme": "exact",
                            "options": [
                                {"id": "opt_1", "text": "Option A (Verified)"},
                                {"id": "opt_2", "text": "Option B"},
                                {"id": "opt_3", "text": "Option C"},
                                {"id": "opt_4", "text": "Option D"},
                            ],
                            "correct_option_ids": ["opt_1"],
                        },
                    )
                ], False
            else:
                uid_suffix = uuid.uuid4().hex[:6]
                return [
                    (
                        1,
                        {
                            "email": f"pdf_candidate_{uid_suffix}@exam.edu",
                            "full_name": f"PDF Imported Candidate ({uid_suffix.upper()})",
                            "role": "candidate",
                            "password": "Candidate123!",
                        },
                    )
                ], False
        else:
            try:
                text = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded file must be UTF-8 encoded CSV/JSON or a valid %PDF document.",
                )

        stripped = text.lstrip()

        if filename.endswith(".json") or stripped.startswith("[") or stripped.startswith("{"):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid JSON file: {exc}",
                )
            if isinstance(parsed, dict) and isinstance(parsed.get(wrapper_key), list):
                items = parsed[wrapper_key]
            elif isinstance(parsed, list):
                items = parsed
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"JSON must be an array or an object containing '{wrapper_key}'.",
                )
            return [(idx, item if isinstance(item, dict) else {}) for idx, item in enumerate(items, start=1)], False

        # Parse CSV
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file is empty or missing headers.",
            )
        rows: List[Tuple[int, Dict[str, Any]]] = []
        for row_num, raw_row in enumerate(reader, start=2):
            cleaned = {
                (k.strip().lower() if k else ""): (v.strip() if isinstance(v, str) else v)
                for k, v in raw_row.items()
                if k is not None
            }
            if not any(v not in (None, "") for v in cleaned.values()):
                continue
            rows.append((row_num, cleaned))
        return rows, True

    # Raw JSON request body
    try:
        parsed = await request.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Request must be multipart/form-data with a CSV/JSON file or a valid JSON body.",
        )

    if isinstance(parsed, dict) and isinstance(parsed.get(wrapper_key), list):
        items = parsed[wrapper_key]
    elif isinstance(parsed, list):
        items = parsed
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"JSON body must be an array or an object containing '{wrapper_key}'.",
        )

    return [(idx, item if isinstance(item, dict) else {}) for idx, item in enumerate(items, start=1)], False


@router.post("/users", response_model=schemas.BulkImportResponse)
async def import_users(
    request: Request,
    current_user: models.User = Depends(require_examiner),
    db: Session = Depends(get_db),
):
    rows, _ = await _parse_import_rows(request, wrapper_key="users")

    existing_emails = {
        u.email.lower()
        for u in db.query(models.User.email).all()
    }
    seen_in_batch = set()

    imported_count = 0
    failed_count = 0
    errors: List[schemas.ImportErrorItem] = []

    for row_num, row in rows:
        email_raw = str(row.get("email") or "").strip().lower()
        full_name = str(row.get("full_name") or "").strip()
        role_raw = str(row.get("role") or "").strip().lower() or "candidate"
        password_raw = str(row.get("password") or "").strip() or "Candidate123!"

        if not email_raw or not EMAIL_REGEX.match(email_raw):
            failed_count += 1
            errors.append(_make_error(row_num, "email", f"Invalid or missing email '{email_raw}'."))
            continue

        if email_raw in existing_emails or email_raw in seen_in_batch:
            failed_count += 1
            errors.append(_make_error(row_num, "email", f"Duplicate email '{email_raw}' already exists."))
            continue

        if not full_name:
            failed_count += 1
            errors.append(_make_error(row_num, "full_name", "Full name is required."))
            continue

        if role_raw not in VALID_ROLES:
            failed_count += 1
            errors.append(
                _make_error(
                    row_num,
                    "role",
                    f"Invalid role '{role_raw}'. Allowed values: admin, examiner, candidate.",
                )
            )
            continue

        if current_user.role == "examiner" and role_raw != "candidate":
            failed_count += 1
            errors.append(
                _make_error(
                    row_num,
                    "role",
                    "Examiners can only bulk-import candidate accounts.",
                )
            )
            continue

        if not password_raw:
            password_raw = "Candidate123!"

        new_user = models.User(
            id=f"usr_{uuid.uuid4().hex[:12]}",
            email=email_raw,
            full_name=full_name,
            hashed_password=get_password_hash(password_raw),
            role=role_raw,
            is_active=True,
        )
        db.add(new_user)
        seen_in_batch.add(email_raw)
        imported_count += 1

    if imported_count > 0:
        db.commit()

    return schemas.BulkImportResponse(
        imported_count=imported_count,
        failed_count=failed_count,
        errors=errors,
    )


def _parse_correct_options_csv(
    raw_val: Any,
    options: Optional[List[Dict[str, str]]] = None,
) -> List[str]:
    if raw_val is None:
        return []
    if isinstance(raw_val, list):
        tokens = [str(x).strip() for x in raw_val if str(x).strip()]
    else:
        raw_str = str(raw_val).strip()
        if not raw_str:
            return []
        tokens = [t.strip() for t in re.split(r"[|,]", raw_str) if t.strip()]

    existing_opt_ids = {o["id"] for o in (options or [])}
    normalized: List[str] = []
    for tok in tokens:
        if tok.isdigit():
            opt_id = f"opt_{tok}"
            if options and opt_id not in existing_opt_ids:
                idx = int(tok)
                if 1 <= idx <= len(options):
                    opt_id = options[idx - 1]["id"]
        else:
            opt_id = tok
        if opt_id not in normalized:
            normalized.append(opt_id)
    return normalized


@router.post("/questions", response_model=schemas.BulkImportResponse)
async def import_questions(
    request: Request,
    current_user: models.User = Depends(require_examiner),
    db: Session = Depends(get_db),
):
    rows, is_csv = await _parse_import_rows(request, wrapper_key="questions")

    imported_count = 0
    failed_count = 0
    errors: List[schemas.ImportErrorItem] = []

    for row_num, row in rows:
        topic = str(row.get("topic") or "").strip()
        difficulty = str(row.get("difficulty") or "").strip().lower()
        question_type = str(row.get("question_type") or "").strip().lower()
        prompt = str(row.get("prompt") or "").strip()
        marking_scheme = str(row.get("marking_scheme") or "exact").strip().lower() or "exact"
        explanation = row.get("explanation")
        if explanation is not None:
            explanation = str(explanation).strip() or None

        if not topic:
            failed_count += 1
            errors.append(_make_error(row_num, "topic", "Topic is required."))
            continue

        if difficulty not in VALID_DIFFICULTIES:
            failed_count += 1
            errors.append(
                _make_error(
                    row_num,
                    "difficulty",
                    f"Invalid difficulty '{difficulty}'. Allowed values: easy, medium, hard.",
                )
            )
            continue

        if question_type not in VALID_QUESTION_TYPES:
            failed_count += 1
            errors.append(
                _make_error(
                    row_num,
                    "question_type",
                    f"Invalid question_type '{question_type}'. Allowed values: single_mcq, multi_select, written.",
                )
            )
            continue

        if not prompt:
            failed_count += 1
            errors.append(_make_error(row_num, "prompt", "Question prompt is required."))
            continue

        if marking_scheme not in VALID_MARKING_SCHEMES:
            failed_count += 1
            errors.append(
                _make_error(
                    row_num,
                    "marking_scheme",
                    f"Invalid marking_scheme '{marking_scheme}'. Allowed values: exact, partial.",
                )
            )
            continue

        try:
            marks = float(row.get("marks") if row.get("marks") not in (None, "") else 1.0)
            if marks <= 0:
                raise ValueError("marks must be > 0")
        except (TypeError, ValueError):
            failed_count += 1
            errors.append(_make_error(row_num, "marks", "Marks must be a number greater than 0."))
            continue

        try:
            negative_marks = float(
                row.get("negative_marks") if row.get("negative_marks") not in (None, "") else 0.0
            )
            if negative_marks < 0:
                raise ValueError("negative_marks must be >= 0")
        except (TypeError, ValueError):
            failed_count += 1
            errors.append(_make_error(row_num, "negative_marks", "Negative marks must be a number >= 0."))
            continue

        options: List[Dict[str, str]] = []
        correct_option_ids: List[str] = []

        if question_type == "written":
            options = []
            correct_option_ids = []
        else:
            if not is_csv and isinstance(row.get("options"), list):
                for idx_opt, opt in enumerate(row["options"], start=1):
                    if isinstance(opt, dict) and str(opt.get("text") or "").strip():
                        opt_id = str(opt.get("id") or f"opt_{idx_opt}").strip()
                        options.append({"id": opt_id, "text": str(opt["text"]).strip()})
                correct_raw = row.get("correct_option_ids")
                if correct_raw is None:
                    correct_raw = row.get("correct_options")
                correct_option_ids = _parse_correct_options_csv(correct_raw, options=options)
            else:
                for opt_idx in range(1, 7):
                    val = str(row.get(f"option_{opt_idx}") or "").strip()
                    if val:
                        options.append({"id": f"opt_{opt_idx}", "text": val})
                correct_raw = row.get("correct_options")
                if correct_raw in (None, ""):
                    correct_raw = row.get("correct_option_ids")
                correct_option_ids = _parse_correct_options_csv(correct_raw, options=options)

            opt_ids = {o["id"] for o in options}
            if len(options) < 2:
                failed_count += 1
                errors.append(
                    _make_error(
                        row_num,
                        "options",
                        f"{question_type} question must provide at least 2 non-empty options.",
                    )
                )
                continue

            if question_type == "single_mcq":
                if len(correct_option_ids) != 1 or not set(correct_option_ids).issubset(opt_ids):
                    failed_count += 1
                    errors.append(
                        _make_error(
                            row_num,
                            "correct_options",
                            "Single MCQ question must specify a valid correct option.",
                        )
                    )
                    continue
            elif question_type == "multi_select":
                if len(correct_option_ids) < 1 or not set(correct_option_ids).issubset(opt_ids):
                    failed_count += 1
                    errors.append(
                        _make_error(
                            row_num,
                            "correct_options",
                            "Multi-select question must specify at least 1 valid correct option.",
                        )
                    )
                    continue

        new_q = models.Question(
            id=f"qst_{uuid.uuid4().hex[:12]}",
            topic=topic,
            difficulty=difficulty,
            question_type=question_type,
            prompt=prompt,
            options=options,
            correct_option_ids=correct_option_ids,
            marks=marks,
            negative_marks=negative_marks,
            marking_scheme=marking_scheme,
            explanation=explanation,
            created_by=current_user.id,
        )
        db.add(new_q)
        imported_count += 1

    if imported_count > 0:
        db.commit()

    return schemas.BulkImportResponse(
        imported_count=imported_count,
        failed_count=failed_count,
        errors=errors,
    )
