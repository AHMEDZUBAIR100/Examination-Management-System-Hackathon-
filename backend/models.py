import datetime
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import relationship
from database import Base


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)  # "admin" | "examiner" | "candidate"
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    created_questions = relationship("Question", back_populates="creator")
    created_exams = relationship("Exam", back_populates="creator")
    created_announcements = relationship("Announcement", back_populates="creator")
    enrollments = relationship("ExamEnrollment", back_populates="candidate", cascade="all, delete-orphan")
    attempts = relationship("Attempt", back_populates="candidate", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(String, primary_key=True, index=True)
    topic = Column(String, index=True, nullable=False)
    difficulty = Column(String, index=True, nullable=False)  # "easy" | "medium" | "hard"
    question_type = Column(String, nullable=False)  # "single_mcq" | "multi_select" | "written"
    prompt = Column(Text, nullable=False)
    options = Column(JSON, default=list, nullable=False)  # [{"id": "opt_1", "text": "..."}]
    correct_option_ids = Column(JSON, default=list, nullable=False)  # ["opt_1"]
    marks = Column(Float, default=1.0, nullable=False)
    negative_marks = Column(Float, default=0.0, nullable=False)
    marking_scheme = Column(String, default="exact", nullable=False)  # "exact" | "partial"
    explanation = Column(Text, nullable=True)
    created_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    creator = relationship("User", back_populates="created_questions")
    exam_associations = relationship("ExamQuestion", back_populates="question", cascade="all, delete-orphan")


class Exam(Base):
    __tablename__ = "exams"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    instructions = Column(Text, default="", nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    total_marks = Column(Float, default=0.0, nullable=False)
    status = Column(String, default="draft", nullable=False)  # "draft" | "published" | "ongoing" | "completed"
    results_published = Column(Boolean, default=False, nullable=False)
    randomize_questions = Column(Boolean, default=True, nullable=False)
    randomize_options = Column(Boolean, default=True, nullable=False)
    balanced_difficulty = Column(Boolean, default=True, nullable=False)
    difficulty_distribution = Column(JSON, nullable=True)  # {"easy": int, "medium": int, "hard": int}
    created_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    creator = relationship("User", back_populates="created_exams")
    exam_questions = relationship("ExamQuestion", back_populates="exam", cascade="all, delete-orphan", order_by="ExamQuestion.display_order")
    enrollments = relationship("ExamEnrollment", back_populates="exam", cascade="all, delete-orphan")
    attempts = relationship("Attempt", back_populates="exam", cascade="all, delete-orphan")
    announcements = relationship("Announcement", back_populates="exam", cascade="all, delete-orphan")


class ExamQuestion(Base):
    __tablename__ = "exam_questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exam_id = Column(String, ForeignKey("exams.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id = Column(String, ForeignKey("questions.id", ondelete="CASCADE"), index=True, nullable=False)
    display_order = Column(Integer, default=0, nullable=False)

    exam = relationship("Exam", back_populates="exam_questions")
    question = relationship("Question", back_populates="exam_associations")


class ExamEnrollment(Base):
    __tablename__ = "exam_enrollments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exam_id = Column(String, ForeignKey("exams.id", ondelete="CASCADE"), index=True, nullable=False)
    candidate_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    enrolled_at = Column(DateTime, default=utc_now, nullable=False)

    exam = relationship("Exam", back_populates="enrollments")
    candidate = relationship("User", back_populates="enrollments")


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(String, primary_key=True, index=True)
    exam_id = Column(String, ForeignKey("exams.id", ondelete="CASCADE"), index=True, nullable=False)
    candidate_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    is_sandbox = Column(Boolean, default=False, nullable=False)
    status = Column(String, default="in_progress", nullable=False)  # "in_progress" | "submitted" | "graded"
    started_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    submitted_at = Column(DateTime, nullable=True)
    last_sync_at = Column(DateTime, default=utc_now, nullable=False)
    objective_score = Column(Float, default=0.0, nullable=False)
    manual_score = Column(Float, default=0.0, nullable=False)
    total_score = Column(Float, default=0.0, nullable=False)
    max_score = Column(Float, default=0.0, nullable=False)
    verification_code = Column(String, unique=True, index=True, nullable=True)

    exam = relationship("Exam", back_populates="attempts")
    candidate = relationship("User", back_populates="attempts")
    snapshots = relationship("AttemptQuestionSnapshot", back_populates="attempt", cascade="all, delete-orphan", order_by="AttemptQuestionSnapshot.display_order")
    answers = relationship("AttemptAnswer", back_populates="attempt", cascade="all, delete-orphan")
    incident_events = relationship("IncidentEvent", back_populates="attempt", cascade="all, delete-orphan")


class AttemptQuestionSnapshot(Base):
    __tablename__ = "attempt_question_snapshots"

    id = Column(String, primary_key=True, index=True)
    attempt_id = Column(String, ForeignKey("attempts.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id = Column(String, nullable=False)
    display_order = Column(Integer, nullable=False)
    topic = Column(String, nullable=False)
    difficulty = Column(String, nullable=False)
    question_type = Column(String, nullable=False)
    prompt = Column(Text, nullable=False)
    options = Column(JSON, nullable=False)  # Shuffled options presented to candidate
    correct_option_ids = Column(JSON, nullable=False)  # Frozen answer key
    marks = Column(Float, nullable=False)
    negative_marks = Column(Float, nullable=False)
    marking_scheme = Column(String, default="exact", nullable=False)

    attempt = relationship("Attempt", back_populates="snapshots")


class AttemptAnswer(Base):
    __tablename__ = "attempt_answers"

    id = Column(String, primary_key=True, index=True)
    attempt_id = Column(String, ForeignKey("attempts.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id = Column(String, index=True, nullable=False)
    selected_option_ids = Column(JSON, default=list, nullable=False)
    written_text = Column(Text, nullable=True)
    is_marked_for_review = Column(Boolean, default=False, nullable=False)
    awarded_marks = Column(Float, nullable=True)
    is_auto_graded = Column(Boolean, default=False, nullable=False)
    is_manually_graded = Column(Boolean, default=False, nullable=False)
    examiner_feedback = Column(Text, nullable=True)
    client_timestamp = Column(String, nullable=True)
    last_saved_at = Column(DateTime, default=utc_now, nullable=False)

    attempt = relationship("Attempt", back_populates="answers")


class IncidentEvent(Base):
    __tablename__ = "incident_events"

    id = Column(String, primary_key=True, index=True)
    attempt_id = Column(String, ForeignKey("attempts.id", ondelete="CASCADE"), index=True, nullable=False)
    event_type = Column(String, nullable=False)
    timestamp = Column(String, nullable=False)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    attempt = relationship("Attempt", back_populates="incident_events")


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(String, primary_key=True, index=True)
    exam_id = Column(String, ForeignKey("exams.id", ondelete="CASCADE"), index=True, nullable=False)
    message = Column(Text, nullable=False)
    created_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    exam = relationship("Exam", back_populates="announcements")
    creator = relationship("User", back_populates="created_announcements")
