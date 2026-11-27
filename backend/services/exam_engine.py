import random
import hashlib
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session

import models


def select_and_balance_questions(
    exam: models.Exam,
    assigned_questions: List[models.Question],
) -> List[Tuple[models.Question, List[Dict[str, Any]]]]:
    """
    Implements Stratified Difficulty Balancing (Innovation 5.2):
    Groups question pool by (difficulty, topic) and draws balanced representation
    while randomizing specific questions and option order.
    Returns list of tuples: (Question, shuffled_options).
    """
    if not assigned_questions:
        return []

    pool = list(assigned_questions)

    # 1. Stratified Selection / Ordering
    if exam.balanced_difficulty:
        if exam.difficulty_distribution and any(v > 0 for v in exam.difficulty_distribution.values()):
            # Quota-based stratified sampling across topics
            selected: List[models.Question] = []
            for diff in ["easy", "medium", "hard"]:
                quota = exam.difficulty_distribution.get(diff, 0)
                if quota <= 0:
                    continue
                diff_pool = [q for q in pool if q.difficulty == diff]
                if not diff_pool:
                    continue

                # Group by topic and shuffle within each topic
                topics_map: Dict[str, List[models.Question]] = {}
                for q in diff_pool:
                    topics_map.setdefault(q.topic, []).append(q)
                for q_list in topics_map.values():
                    random.shuffle(q_list)

                # Round-robin selection across topics to hit quota
                topic_keys = list(topics_map.keys())
                random.shuffle(topic_keys)
                picked = 0
                idx = 0
                while picked < quota and any(len(lst) > 0 for lst in topics_map.values()):
                    curr_topic = topic_keys[idx % len(topic_keys)]
                    if topics_map[curr_topic]:
                        selected.append(topics_map[curr_topic].pop(0))
                        picked += 1
                    idx += 1
            ordered_pool = selected
        else:
            # Stratified grouping by (difficulty, topic) with independent stratum shuffling
            strata: Dict[Tuple[str, str], List[models.Question]] = {}
            for q in pool:
                strata.setdefault((q.difficulty, q.topic), []).append(q)

            # Shuffle within each stratum
            for q_list in strata.values():
                random.shuffle(q_list)

            # Assemble tiers: easy -> medium -> hard, round-robin through topics in tier
            ordered_pool = []
            for diff in ["easy", "medium", "hard"]:
                diff_strata = {k[1]: v for k, v in strata.items() if k[0] == diff and v}
                topic_keys = list(diff_strata.keys())
                if not topic_keys:
                    continue
                while any(len(lst) > 0 for lst in diff_strata.values()):
                    for t in topic_keys:
                        if diff_strata[t]:
                            ordered_pool.append(diff_strata[t].pop(0))
    elif exam.randomize_questions:
        ordered_pool = random.sample(pool, len(pool))
    else:
        # Preserve ExamQuestion display_order
        eq_order = {eq.question_id: eq.display_order for eq in exam.exam_questions}
        ordered_pool = sorted(pool, key=lambda q: eq_order.get(q.id, 0))

    # 2. Options Randomization
    result: List[Tuple[models.Question, List[Dict[str, Any]]]] = []
    for q in ordered_pool:
        raw_options = list(q.options or [])
        if exam.randomize_options and q.question_type in ["single_mcq", "multi_select"]:
            shuffled_options = list(raw_options)
            random.shuffle(shuffled_options)
        else:
            shuffled_options = list(raw_options)
        result.append((q, shuffled_options))

    return result


def auto_grade_question(
    question_type: str,
    marking_scheme: str,
    marks: float,
    negative_marks: float,
    correct_option_ids: List[str],
    selected_option_ids: List[str],
) -> Tuple[float, bool]:
    """
    Auto-grades an objective question according to SPEC 6.2 rules.
    Returns (awarded_marks, is_auto_graded).
    """
    if question_type == "written":
        return 0.0, False

    selected = list(selected_option_ids or [])
    correct = list(correct_option_ids or [])

    if question_type == "single_mcq":
        if not selected:
            return 0.0, True
        if selected == correct:
            return float(marks), True
        return -float(negative_marks) if negative_marks else 0.0, True

    if question_type == "multi_select":
        if not selected:
            return 0.0, True
        selected_set = set(selected)
        correct_set = set(correct)

        # If any selected option is NOT in correct options -> wrong selection penalization
        if not selected_set.issubset(correct_set):
            return -float(negative_marks) if negative_marks else 0.0, True

        # All selected options are in correct_set
        if marking_scheme == "exact":
            if selected_set == correct_set:
                return float(marks), True
            return 0.0, True
        elif marking_scheme == "partial":
            if len(correct_set) > 0:
                fraction = len(selected_set) / len(correct_set)
                return round(float(marks) * fraction, 2), True
            return 0.0, True
        else:
            return float(marks) if selected_set == correct_set else 0.0, True

    return 0.0, False


def generate_verification_code(attempt_id: str, candidate_id: str, timestamp_str: str) -> str:
    """
    Generates deterministic, unique SHA-256 derived verification code e.g. 'VRF-8F92A1C4B7E2'.
    """
    digest = hashlib.sha256(f"{attempt_id}:{candidate_id}:{timestamp_str}".encode("utf-8")).hexdigest()
    return f"VRF-{digest[:12].upper()}"


def compute_letter_grade(percentage: float) -> str:
    """
    Calculates academic letter grade badge based on score percentage.
    """
    if percentage >= 90.0:
        return "A+"
    elif percentage >= 80.0:
        return "A"
    elif percentage >= 70.0:
        return "B"
    elif percentage >= 60.0:
        return "C"
    elif percentage >= 50.0:
        return "D"
    return "F"


def grade_attempt(
    db: Session,
    attempt: models.Attempt,
    force_status: Optional[str] = None,
) -> models.Attempt:
    """
    Executes objective grading and score re-calculation for an attempt.
    Updates objective_score, manual_score, total_score, status, and verification_code.
    """
    snapshots = {s.question_id: s for s in attempt.snapshots}
    answers = {a.question_id: a for a in attempt.answers}

    objective_score = 0.0
    manual_score = 0.0
    has_unmarked_written = False

    for qid, snap in snapshots.items():
        ans = answers.get(qid)
        selected_ids = ans.selected_option_ids if ans else []

        if snap.question_type in ["single_mcq", "multi_select"]:
            if ans and ans.is_manually_graded and ans.awarded_marks is not None:
                # Preserve examiner manual score override
                awarded = float(ans.awarded_marks)
                is_auto = False
            else:
                awarded, is_auto = auto_grade_question(
                    question_type=snap.question_type,
                    marking_scheme=snap.marking_scheme,
                    marks=snap.marks,
                    negative_marks=snap.negative_marks,
                    correct_option_ids=snap.correct_option_ids,
                    selected_option_ids=selected_ids,
                )
            if not ans:
                ans = models.AttemptAnswer(
                    id=f"ans_{attempt.id}_{qid}",
                    attempt_id=attempt.id,
                    question_id=qid,
                    selected_option_ids=selected_ids,
                    awarded_marks=awarded,
                    is_auto_graded=is_auto,
                )
                db.add(ans)
                answers[qid] = ans
            else:
                ans.awarded_marks = awarded
                ans.is_auto_graded = is_auto
            objective_score += awarded
        elif snap.question_type == "written":
            if ans and ans.is_manually_graded and ans.awarded_marks is not None:
                manual_score += ans.awarded_marks
            else:
                has_unmarked_written = True
                if ans and ans.awarded_marks is None:
                    ans.awarded_marks = 0.0

    attempt.objective_score = round(objective_score, 2)
    attempt.manual_score = round(manual_score, 2)
    attempt.total_score = max(0.0, round(attempt.objective_score + attempt.manual_score, 2))

    if not attempt.verification_code:
        sub_time = attempt.submitted_at or datetime.now(timezone.utc)
        attempt.verification_code = generate_verification_code(
            attempt_id=attempt.id,
            candidate_id=attempt.candidate_id,
            timestamp_str=sub_time.isoformat(),
        )

    # Status: force_status if provided, else check un-graded written questions
    if force_status:
        attempt.status = force_status
    elif not has_unmarked_written:
        attempt.status = "graded"
    else:
        attempt.status = "submitted"

    db.commit()
    db.refresh(attempt)
    return attempt


def check_and_finalize_if_expired(db: Session, attempt: models.Attempt) -> bool:
    """
    If attempt is in_progress and server_now > expires_at + 10s grace buffer,
    auto-finalizes and grades the attempt. Returns True if finalized, False otherwise.
    """
    if attempt.status != "in_progress":
        return False

    now = datetime.now(timezone.utc)
    expires_at = attempt.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    # 10s grace buffer
    if now.timestamp() > expires_at.timestamp() + 10.0:
        attempt.submitted_at = expires_at
        grade_attempt(db, attempt)
        return True

    return False
