import io
import os
import statistics
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional
from xml.sax.saxutils import escape

import jwt
import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from auth import ALGORITHM, get_secret_key, require_examiner
from database import get_db
import models
import schemas
import services.exam_engine as exam_engine

router = APIRouter(tags=["Analytics, PDF Reports & Verification"])

FRONTEND_VERIFY_BASE_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def check_exam_ownership(exam: models.Exam, current_user: models.User, action: str = "view analytics for"):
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


def mask_candidate_name(full_name: str) -> str:
    """
    Masks candidate name to avoid exposing private PII on public verification endpoints.
    Example: 'Alice Smith' -> 'A**** S****'
    """
    parts = (full_name or "").strip().split()
    if not parts:
        return "C****"
    return " ".join(f"{p[0]}****" for p in parts if p)


def get_user_from_header_or_query(
    request: Request,
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> models.User:
    """
    Authenticates via Authorization: Bearer <jwt> header OR ?token=<jwt> query param
    so direct browser download links (<a href="/reports/{id}/pdf?token=...">) work seamlessly.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    raw_token = token
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()

    if not raw_token:
        raise credentials_exception

    try:
        payload = jwt.decode(raw_token, get_secret_key(), algorithms=[ALGORITHM])
        user_id: Optional[str] = payload.get("sub")
        if not user_id:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )
    return user


def _is_skipped(snap: models.AttemptQuestionSnapshot, ans: Optional[models.AttemptAnswer]) -> bool:
    if ans is None:
        return True
    if snap.question_type == "written":
        return ans.written_text is None or ans.written_text.strip() == ""
    return not ans.selected_option_ids or len(ans.selected_option_ids) == 0


def _observed_difficulty(empirical_index: float) -> str:
    if empirical_index >= 0.70:
        return "easy"
    if empirical_index >= 0.40:
        return "medium"
    return "hard"


@router.get("/exams/{exam_id}/analytics", response_model=schemas.ExamAnalyticsResponse)
def get_exam_analytics(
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

    check_exam_ownership(exam, current_user, action="view analytics for")

    # Fetch non-sandbox attempts and auto-finalize any expired in-progress attempts
    all_real_attempts = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.exam_id == exam.id,
            models.Attempt.is_sandbox == False,
        )
        .all()
    )
    for att in all_real_attempts:
        if att.status == "in_progress":
            exam_engine.check_and_finalize_if_expired(db, att)

    submitted_attempts = [att for att in all_real_attempts if att.status in ["submitted", "graded"]]
    total_submissions = len(submitted_attempts)

    attempt_max = max((float(att.max_score or 0.0) for att in submitted_attempts), default=0.0)
    max_possible = attempt_max if attempt_max > 0.0 else float(exam.total_marks or 0.0)

    # Build 5-bin score distribution histogram
    bin_specs = [
        ("0-20%", 0.0, 20.0),
        ("21-40%", 20.0, 40.0),
        ("41-60%", 40.0, 60.0),
        ("61-80%", 60.0, 80.0),
        ("81-100%", 80.0, 100.0),
    ]
    bin_counts = [0, 0, 0, 0, 0]

    if total_submissions > 0:
        scores = [float(att.total_score) for att in submitted_attempts]
        avg_score = round(sum(scores) / total_submissions, 2)
        med_score = round(float(statistics.median(scores)), 2)
        min_score = round(min(scores), 2)
        max_score = round(max(scores), 2)

        passed = 0
        for att in submitted_attempts:
            denom = float(att.max_score) if att.max_score > 0 else max_possible
            pct = (float(att.total_score) / denom) * 100.0 if denom > 0 else 0.0
            if pct >= 50.0:
                passed += 1
            if pct <= 20.0:
                bin_counts[0] += 1
            elif pct <= 40.0:
                bin_counts[1] += 1
            elif pct <= 60.0:
                bin_counts[2] += 1
            elif pct <= 80.0:
                bin_counts[3] += 1
            else:
                bin_counts[4] += 1
        pass_rate = round((passed / total_submissions) * 100.0, 1)
    else:
        avg_score = 0.0
        med_score = 0.0
        min_score = 0.0
        max_score = 0.0
        pass_rate = 0.0

    score_distribution: List[schemas.ScoreDistributionBin] = []
    for idx, (label, low_pct, high_pct) in enumerate(bin_specs):
        low_val = round(max_possible * (low_pct / 100.0), 1)
        high_val = round(max_possible * (high_pct / 100.0), 1)
        range_str = f"{low_val:g}-{high_val:g}"
        score_distribution.append(
            schemas.ScoreDistributionBin(bin=label, range=range_str, count=bin_counts[idx])
        )

    # Aggregate per-question and per-topic metrics across all snapshots
    question_stats: Dict[str, dict] = {}
    topic_stats: Dict[str, dict] = {}

    eq_order_map = {eq.question_id: eq.display_order for eq in exam.exam_questions}

    for att in submitted_attempts:
        answers_map = {a.question_id: a for a in att.answers}
        for snap in att.snapshots:
            qid = snap.question_id
            ans = answers_map.get(qid)

            if qid not in question_stats:
                question_stats[qid] = {
                    "question_id": qid,
                    "order": eq_order_map.get(qid, snap.display_order),
                    "prompt": snap.prompt,
                    "topic": snap.topic,
                    "question_type": snap.question_type,
                    "configured_difficulty": snap.difficulty,
                    "max_marks": float(snap.marks),
                    "total_appearances": 0,
                    "skip_count": 0,
                    "correct_count": 0,
                    "awarded_sum": 0.0,
                    "wrong_options": Counter(),
                }

            qs = question_stats[qid]
            qs["total_appearances"] += 1

            skipped = _is_skipped(snap, ans)
            if skipped:
                qs["skip_count"] += 1

            awarded = float(ans.awarded_marks) if (ans and ans.awarded_marks is not None) else 0.0
            qs["awarded_sum"] += awarded

            if snap.question_type == "written":
                is_correct = snap.marks > 0 and (awarded / float(snap.marks)) >= 0.5
            else:
                is_correct = snap.marks > 0 and awarded >= float(snap.marks)
            if is_correct:
                qs["correct_count"] += 1

            if snap.question_type in ["single_mcq", "multi_select"] and not skipped and ans:
                correct_set = set(snap.correct_option_ids or [])
                opt_text_map = {
                    (o.get("id") if isinstance(o, dict) else o.id): (o.get("text") if isinstance(o, dict) else o.text)
                    for o in (snap.options or [])
                }
                for sel_id in (ans.selected_option_ids or []):
                    if sel_id not in correct_set:
                        qs["wrong_options"][opt_text_map.get(sel_id, sel_id)] += 1

            t_key = snap.topic
            if t_key not in topic_stats:
                topic_stats[t_key] = {
                    "topic": t_key,
                    "appearances": 0,
                    "correct": 0,
                    "awarded_sum": 0.0,
                    "max_marks_sum": 0.0,
                }
            ts = topic_stats[t_key]
            ts["appearances"] += 1
            ts["awarded_sum"] += awarded
            ts["max_marks_sum"] += float(snap.marks)
            if is_correct:
                ts["correct"] += 1

    topic_performance = [
        schemas.TopicPerformanceItem(
            topic=ts["topic"],
            accuracy_rate_percentage=round((max(0.0, ts["awarded_sum"]) / ts["max_marks_sum"]) * 100.0, 1)
            if ts["max_marks_sum"] > 0
            else 0.0,
            average_marks=round(ts["awarded_sum"] / ts["appearances"], 2)
            if ts["appearances"] > 0
            else 0.0,
        )
        for ts in sorted(topic_stats.values(), key=lambda x: x["topic"])
    ]

    question_analytics: List[schemas.QuestionAnalyticsItem] = []
    for qs in sorted(question_stats.values(), key=lambda x: x["order"]):
        apps = qs["total_appearances"]
        avg_awarded = round(qs["awarded_sum"] / apps, 2) if apps > 0 else 0.0
        skip_rate = round((qs["skip_count"] / apps) * 100.0, 1) if apps > 0 else 0.0
        acc_rate = round((qs["correct_count"] / apps) * 100.0, 1) if apps > 0 else 0.0
        emp_idx = round(max(0.0, min(1.0, avg_awarded / qs["max_marks"])), 2) if qs["max_marks"] > 0 else 0.0
        obs_diff = _observed_difficulty(emp_idx)
        most_common_wrong = qs["wrong_options"].most_common(1)[0][0] if qs["wrong_options"] else None

        question_analytics.append(
            schemas.QuestionAnalyticsItem(
                question_id=qs["question_id"],
                order=qs["order"],
                prompt=qs["prompt"],
                topic=qs["topic"],
                question_type=qs["question_type"],
                configured_difficulty=qs["configured_difficulty"],
                observed_difficulty=obs_diff,
                empirical_difficulty_index=emp_idx,
                total_appearances=apps,
                skip_count=qs["skip_count"],
                skip_rate_percentage=skip_rate,
                correct_count=qs["correct_count"],
                accuracy_rate_percentage=acc_rate,
                average_awarded_marks=avg_awarded,
                max_marks=qs["max_marks"],
                most_common_wrong_option=most_common_wrong,
            )
        )

    return schemas.ExamAnalyticsResponse(
        exam_id=exam.id,
        exam_title=exam.title,
        total_submissions=total_submissions,
        average_score=avg_score,
        median_score=med_score,
        min_score=min_score,
        max_score=max_score,
        max_possible_score=max_possible,
        pass_rate_percentage=pass_rate,
        score_distribution=score_distribution,
        topic_performance=topic_performance,
        question_analytics=question_analytics,
    )


def _generate_scorecard_pdf(attempt: models.Attempt) -> bytes:
    """
    Generates an institutional PDF performance report using ReportLab with an
    embedded QR code linking to /verify/{verification_code}.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=f"Scorecard_{attempt.id}",
    )

    styles = getSampleStyleSheet()
    indigo = colors.HexColor("#1E3A8A")
    slate_dark = colors.HexColor("#0F172A")
    slate_muted = colors.HexColor("#475569")
    slate_bg = colors.HexColor("#F8FAFC")
    border_col = colors.HexColor("#CBD5E1")

    header_style = ParagraphStyle(
        "InstitutionHeader",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        textColor=indigo,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "InstitutionSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=slate_muted,
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=slate_dark,
        spaceBefore=12,
        spaceAfter=6,
    )
    normal_style = ParagraphStyle(
        "BodyNormal",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=slate_dark,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=slate_dark,
    )

    exam = attempt.exam
    candidate = attempt.candidate
    cand_name = candidate.full_name if candidate else "Candidate"
    cand_email = candidate.email if candidate else ""
    submitted_dt = ensure_utc(attempt.submitted_at or attempt.last_sync_at or attempt.started_at)
    submitted_str = submitted_dt.strftime("%Y-%m-%d %H:%M:%S UTC")

    max_score = float(attempt.max_score or 0.0)
    total_score = float(attempt.total_score or 0.0)
    percentage = round((total_score / max_score) * 100.0, 1) if max_score > 0 else 0.0
    grade = exam_engine.compute_letter_grade(percentage)
    pass_status = "PASS" if percentage >= 50.0 else "FAIL"
    verification_code = attempt.verification_code or "PENDING"

    elements = [
        Paragraph("OFFICIAL EXAMINATION PERFORMANCE REPORT", header_style),
        Paragraph("Secure Examination Management System — Cryptographically Verifiable Scorecard", subtitle_style),
    ]

    meta_rows = [
        ["Candidate Name", Paragraph(escape(str(cand_name or "")), cell_style), "Attempt ID", attempt.id],
        ["Candidate Email", Paragraph(escape(str(cand_email or "")), cell_style), "Submitted (UTC)", submitted_str],
        ["Examination", Paragraph(escape(str(exam.title or "")), cell_style), "Attempt Status", attempt.status.upper()],
    ]
    meta_table = Table(meta_rows, colWidths=[1.3 * inch, 2.2 * inch, 1.3 * inch, 2.3 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), slate_bg),
                ("BACKGROUND", (2, 0), (2, -1), slate_bg),
                ("TEXTCOLOR", (0, 0), (-1, -1), slate_dark),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 14))

    summary_rows = [
        ["Total Score", "Percentage", "Grade Badge", "Result Status"],
        [f"{total_score:.2f} / {max_score:.2f}", f"{percentage:.1f}%", grade, pass_status],
    ]
    summary_table = Table(summary_rows, colWidths=[1.8 * inch, 1.8 * inch, 1.7 * inch, 1.8 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), indigo),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9.5),
                ("FONTSIZE", (0, 1), (-1, 1), 12),
                ("BACKGROUND", (0, 1), (-1, 1), slate_bg),
                ("GRID", (0, 0), (-1, -1), 0.75, indigo),
                ("TOPPADDING", (0, 1), (-1, 1), 8),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Question-by-Question Breakdown", section_style))
    sorted_snapshots = sorted(attempt.snapshots, key=lambda s: s.display_order)
    answers_map = {a.question_id: a for a in attempt.answers}

    q_rows = [["#", "Topic", "Type", "Max Marks", "Awarded", "Status"]]
    for snap in sorted_snapshots:
        ans = answers_map.get(snap.question_id)
        awarded = float(ans.awarded_marks) if (ans and ans.awarded_marks is not None) else 0.0
        if _is_skipped(snap, ans):
            q_status = "Skipped"
        elif snap.question_type == "written":
            q_status = "Graded" if (ans and ans.is_manually_graded) else "Pending Review"
        elif awarded >= float(snap.marks):
            q_status = "Correct"
        elif awarded > 0:
            q_status = "Partial"
        else:
            q_status = "Incorrect"

        q_rows.append(
            [
                str(snap.display_order),
                Paragraph(escape(str(snap.topic or "")), cell_style),
                snap.question_type.replace("_", " ").title(),
                f"{float(snap.marks):.2f}",
                f"{awarded:.2f}",
                q_status,
            ]
        )

    q_table = Table(
        q_rows,
        colWidths=[0.45 * inch, 2.05 * inch, 1.3 * inch, 1.0 * inch, 1.0 * inch, 1.3 * inch],
    )
    q_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (3, 0), (4, -1), "RIGHT"),
                ("ALIGN", (5, 0), (5, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, slate_bg]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(q_table)
    elements.append(Spacer(1, 18))

    verify_url = f"{FRONTEND_VERIFY_BASE_URL}/verify/{verification_code}"
    qr = qrcode.QRCode(version=1, box_size=4, border=2)
    qr.add_data(verify_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)

    qr_flowable = Image(qr_buf, width=1.15 * inch, height=1.15 * inch)
    footer_text = Paragraph(
        f"<b>Cryptographic Verification</b><br/>"
        f"Verification Code: <b>{escape(str(verification_code))}</b><br/>"
        f"Verify Online: {escape(verify_url)}<br/>"
        f"<i>Scan the QR code or visit the URL above to confirm the authenticity of this report.</i>",
        normal_style,
    )
    footer_table = Table([[qr_flowable, footer_text]], colWidths=[1.35 * inch, 5.75 * inch])
    footer_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), slate_bg),
                ("BOX", (0, 0), (-1, -1), 0.75, border_col),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(footer_table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


@router.get("/reports/{attempt_id}/pdf")
def download_attempt_pdf(
    attempt_id: str,
    current_user: models.User = Depends(get_user_from_header_or_query),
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

    # RBAC Enforcement
    if current_user.role == "candidate":
        if attempt.candidate_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot download another candidate's report",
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
                detail="You do not have permission to download this report",
            )

    if attempt.status == "in_progress":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot generate PDF report for an in-progress attempt.",
        )

    if not attempt.verification_code:
        sub_time = ensure_utc(attempt.submitted_at or datetime.now(timezone.utc))
        attempt.verification_code = exam_engine.generate_verification_code(
            attempt_id=attempt.id,
            candidate_id=attempt.candidate_id,
            timestamp_str=sub_time.isoformat(),
        )
        db.commit()
        db.refresh(attempt)

    pdf_bytes = _generate_scorecard_pdf(attempt)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Scorecard_{attempt.id}.pdf"'},
    )


@router.get("/verify/{verification_code}", response_model=schemas.VerificationResponse)
def verify_report(
    verification_code: str,
    db: Session = Depends(get_db),
):
    code_clean = verification_code.strip()
    attempt = (
        db.query(models.Attempt)
        .filter(
            models.Attempt.verification_code == code_clean,
            models.Attempt.is_sandbox == False,
            models.Attempt.status.in_(["submitted", "graded"]),
        )
        .first()
    )
    if not attempt:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "valid": False,
                "verification_code": code_clean,
                "message": "Verification code not found or record does not exist.",
            },
        )

    candidate = attempt.candidate
    masked = mask_candidate_name(candidate.full_name if candidate else "Candidate")
    max_score = float(attempt.max_score or 0.0)
    total_score = float(attempt.total_score or 0.0)
    percentage = round((total_score / max_score) * 100.0, 1) if max_score > 0 else 0.0
    grade = exam_engine.compute_letter_grade(percentage)
    issued_at = ensure_utc(attempt.submitted_at or attempt.last_sync_at or attempt.started_at)

    return schemas.VerificationResponse(
        valid=True,
        verification_code=attempt.verification_code,
        candidate_masked_name=masked,
        masked_candidate_name=masked,
        exam_title=attempt.exam.title if attempt.exam else "Examination",
        total_score=total_score,
        max_score=max_score,
        percentage=percentage,
        grade=grade,
        issued_at=issued_at,
        status="Verified Authentic Record",
    )
