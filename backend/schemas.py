from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator


def normalize_utc_datetime(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# --- User Schemas ---
UserRole = Literal["admin", "examiner", "candidate"]


class UserBase(BaseModel):
    email: str
    full_name: str
    role: UserRole
    is_active: bool = True


class UserCreate(BaseModel):
    email: str
    full_name: str
    role: UserRole = "candidate"
    password: str
    is_active: bool = True


class UserUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


# --- Auth Schemas ---
class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenData(BaseModel):
    user_id: Optional[str] = None
    role: Optional[str] = None


# --- Question Schemas ---
DifficultyType = Literal["easy", "medium", "hard"]
QuestionType = Literal["single_mcq", "multi_select", "written"]
MarkingSchemeType = Literal["exact", "partial"]


class QuestionOption(BaseModel):
    id: str
    text: str


class QuestionBase(BaseModel):
    topic: str
    difficulty: DifficultyType
    question_type: QuestionType
    prompt: str
    options: List[QuestionOption] = Field(default_factory=list)
    correct_option_ids: List[str] = Field(default_factory=list)
    marks: float = 1.0
    negative_marks: float = 0.0
    marking_scheme: MarkingSchemeType = "exact"
    explanation: Optional[str] = None


class QuestionCreate(QuestionBase):
    @model_validator(mode="after")
    def validate_question(self):
        if self.marks <= 0:
            raise ValueError("marks must be greater than 0")
        if self.negative_marks < 0:
            raise ValueError("negative_marks cannot be negative")

        opt_ids = {opt.id for opt in self.options}

        if self.question_type == "single_mcq":
            if len(self.options) < 2:
                raise ValueError("single_mcq must have at least 2 options")
            if len(self.correct_option_ids) != 1:
                raise ValueError("single_mcq must have exactly 1 correct option ID")
            if not set(self.correct_option_ids).issubset(opt_ids):
                raise ValueError("correct_option_ids must correspond to provided options")
        elif self.question_type == "multi_select":
            if len(self.options) < 2:
                raise ValueError("multi_select must have at least 2 options")
            if len(self.correct_option_ids) < 1:
                raise ValueError("multi_select must have at least 1 correct option ID")
            if not set(self.correct_option_ids).issubset(opt_ids):
                raise ValueError("correct_option_ids must correspond to provided options")
        elif self.question_type == "written":
            self.options = []
            self.correct_option_ids = []

        return self


class QuestionUpdate(BaseModel):
    topic: Optional[str] = None
    difficulty: Optional[DifficultyType] = None
    question_type: Optional[QuestionType] = None
    prompt: Optional[str] = None
    options: Optional[List[QuestionOption]] = None
    correct_option_ids: Optional[List[str]] = None
    marks: Optional[float] = None
    negative_marks: Optional[float] = None
    marking_scheme: Optional[MarkingSchemeType] = None
    explanation: Optional[str] = None

    @model_validator(mode="after")
    def validate_update(self):
        if self.marks is not None and self.marks <= 0:
            raise ValueError("marks must be greater than 0")
        if self.negative_marks is not None and self.negative_marks < 0:
            raise ValueError("negative_marks cannot be negative")
        return self


class QuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    topic: str
    difficulty: str
    question_type: str
    prompt: str
    options: List[QuestionOption]
    correct_option_ids: List[str]
    marks: float
    negative_marks: float
    marking_scheme: str
    explanation: Optional[str] = None
    created_by: Optional[str] = None
    created_at: datetime


class CandidateQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    topic: str
    difficulty: str
    question_type: str
    prompt: str
    options: List[QuestionOption]
    marks: float
    negative_marks: float
    marking_scheme: str


# --- Exam Schemas ---
ExamStatusType = Literal["draft", "published", "ongoing", "completed"]


class ExamBase(BaseModel):
    title: str
    instructions: str = ""
    start_time: datetime
    end_time: datetime
    duration_minutes: int
    randomize_questions: bool = True
    randomize_options: bool = True
    balanced_difficulty: bool = True
    difficulty_distribution: Optional[Dict[str, int]] = None
    question_ids: Optional[List[str]] = Field(default_factory=list)
    enrolled_candidate_ids: Optional[List[str]] = Field(default_factory=list)


class ExamCreate(ExamBase):
    @model_validator(mode="after")
    def validate_times(self):
        self.start_time = normalize_utc_datetime(self.start_time)
        self.end_time = normalize_utc_datetime(self.end_time)
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        if self.duration_minutes <= 0:
            raise ValueError("duration_minutes must be greater than 0")
        return self


class ExamUpdate(BaseModel):
    title: Optional[str] = None
    instructions: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    status: Optional[ExamStatusType] = None
    randomize_questions: Optional[bool] = None
    randomize_options: Optional[bool] = None
    balanced_difficulty: Optional[bool] = None
    difficulty_distribution: Optional[Dict[str, int]] = None
    question_ids: Optional[List[str]] = None
    enrolled_candidate_ids: Optional[List[str]] = None

    @model_validator(mode="after")
    def normalize_optional_times(self):
        if self.start_time is not None:
            self.start_time = normalize_utc_datetime(self.start_time)
        if self.end_time is not None:
            self.end_time = normalize_utc_datetime(self.end_time)
        if self.start_time is not None and self.end_time is not None:
            if self.end_time <= self.start_time:
                raise ValueError("end_time must be after start_time")
        return self


class ExamStatusUpdate(BaseModel):
    status: ExamStatusType


class ExamEnrollRequest(BaseModel):
    candidate_ids: Optional[List[str]] = None
    emails: Optional[List[str]] = None


class ExamEnrollResponse(BaseModel):
    exam_id: str
    enrolled_count: int
    enrolled_candidate_ids: List[str]


class EnrolledCandidateInfo(BaseModel):
    id: str
    full_name: str
    email: str


class ExamDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    instructions: str
    start_time: datetime
    end_time: datetime
    duration_minutes: int
    total_marks: float
    status: str
    results_published: bool
    randomize_questions: bool
    randomize_options: bool
    balanced_difficulty: bool
    difficulty_distribution: Optional[Dict[str, int]] = None
    question_count: int = 0
    question_ids: List[str] = Field(default_factory=list)
    questions: Optional[List[QuestionResponse]] = None
    enrolled_candidate_count: int = 0
    enrolled_candidate_ids: List[str] = Field(default_factory=list)
    enrolled_candidates: Optional[List[EnrolledCandidateInfo]] = None
    created_by: Optional[str] = None
    created_at: datetime
    # Candidate specific dynamically populated fields
    availability_status: Optional[str] = None
    my_attempt_id: Optional[str] = None
    my_attempt_status: Optional[str] = None
    my_score: Optional[float] = None


# --- Attempt Workspace Schemas ---
class AttemptQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    snapshot_id: str
    question_id: str
    order: int
    topic: str
    difficulty: str
    question_type: str
    prompt: str
    options: List[QuestionOption]  # Options shuffled for candidate; NO correct_option_ids!
    marks: float
    negative_marks: float
    marking_scheme: str


class SavedAnswerItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    question_id: str
    selected_option_ids: List[str] = Field(default_factory=list)
    written_text: Optional[str] = None
    is_marked_for_review: bool = False
    last_saved_at: Optional[datetime] = None


class AnnouncementItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    message: str
    created_at: datetime


class AttemptWorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_id: str
    exam_id: str
    exam_title: str
    exam_instructions: str
    is_sandbox: bool
    status: str
    server_now: datetime
    started_at: datetime
    expires_at: datetime
    remaining_seconds: int
    duration_minutes: int
    total_marks: float
    questions: List[AttemptQuestionResponse]
    saved_answers: List[SavedAnswerItem]
    active_announcements: List[AnnouncementItem]


# --- Sync & Submit Schemas ---
class SyncAnswerItem(BaseModel):
    question_id: str
    selected_option_ids: List[str] = Field(default_factory=list)
    written_text: Optional[str] = None
    is_marked_for_review: bool = False
    client_timestamp: Optional[str] = None


class IncidentEventItem(BaseModel):
    type: Optional[str] = None
    event_type: Optional[str] = None
    timestamp: Optional[str] = None
    details: Optional[str] = None


class AttemptSyncRequest(BaseModel):
    client_timestamp: Optional[str] = None
    answers: List[SyncAnswerItem] = Field(default_factory=list)
    incident_events: List[IncidentEventItem] = Field(default_factory=list)


class AttemptSyncResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_id: str
    status: str
    server_now: datetime
    expires_at: datetime
    remaining_seconds: int
    synced_count: int
    saved_answers: List[SavedAnswerItem]
    active_announcements: List[AnnouncementItem]


class AttemptSubmitRequest(BaseModel):
    answers: Optional[List[SyncAnswerItem]] = None


class AttemptSubmitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_id: str
    status: str
    submitted_at: datetime
    objective_score: float
    manual_score: float
    total_score: float
    max_score: float
    verification_code: str
    message: str


# --- Examiner Grading & Result Schemas ---
class SubmissionResponseItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    question_id: str
    order: int
    topic: str
    difficulty: str
    question_type: str
    prompt: str
    options: List[QuestionOption] = Field(default_factory=list)
    correct_option_ids: List[str] = Field(default_factory=list)
    selected_option_ids: List[str] = Field(default_factory=list)
    written_text: Optional[str] = None
    marks: float
    negative_marks: float
    awarded_marks: Optional[float] = None
    is_manually_graded: bool = False
    feedback: Optional[str] = None


class CandidateSubmission(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_id: str
    exam_id: str
    candidate_id: str
    candidate_name: str
    candidate_email: str
    status: str
    started_at: datetime
    submitted_at: Optional[datetime] = None
    objective_score: float
    manual_score: float
    total_score: float
    max_score: float
    verification_code: Optional[str] = None
    responses: List[SubmissionResponseItem]


class GradeItem(BaseModel):
    question_id: str
    awarded_marks: float
    feedback: Optional[str] = None


class GradeAttemptRequest(BaseModel):
    grades: List[GradeItem]


class PublishResultsResponse(BaseModel):
    exam_id: str
    status: str
    results_published: bool
    published_attempts_count: int
    message: str


class QuestionBreakdownItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    question_id: str
    order: int
    topic: str
    difficulty: str
    question_type: str
    prompt: str
    options: List[QuestionOption]
    correct_option_ids: List[str]
    selected_option_ids: List[str]
    written_text: Optional[str] = None
    marks: float
    awarded_marks: Optional[float] = None
    feedback: Optional[str] = None


class AttemptResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_id: str
    exam_id: str
    exam_title: str
    candidate_name: str
    candidate_email: str
    status: str
    results_published: bool
    started_at: datetime
    submitted_at: Optional[datetime] = None
    objective_score: float
    manual_score: float
    total_score: float
    max_score: float
    percentage: float
    grade: str
    verification_code: Optional[str] = None
    verify_url: Optional[str] = None
    pdf_download_url: Optional[str] = None
    breakdown: List[QuestionBreakdownItem]


# --- Phase 2: Live Monitoring & Announcements Schemas ---
class MonitorSummary(BaseModel):
    total_enrolled: int
    active_count: int
    submitted_count: int
    interrupted_count: int
    not_started_count: int


class IncidentLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    timestamp: str
    details: str


class MonitorCandidateItem(BaseModel):
    candidate_id: str
    candidate_name: str
    candidate_email: str
    attempt_id: Optional[str] = None
    status: str
    answered_count: int
    total_questions: int
    started_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    last_sync_at: Optional[datetime] = None
    connection_status: str
    incident_flags_count: int
    recent_incidents: List[IncidentLogItem] = Field(default_factory=list)


class ExamMonitorResponse(BaseModel):
    exam_id: str
    exam_title: str
    exam_status: str
    server_now: datetime
    summary: MonitorSummary
    candidates: List[MonitorCandidateItem]
    announcements: List[AnnouncementItem]


class AnnouncementCreateRequest(BaseModel):
    message: str


class AnnouncementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    exam_id: str
    message: str
    created_at: datetime


# --- Phase 2: Bulk Import Schemas ---
class ImportErrorItem(BaseModel):
    row: int
    field: str
    reason: str
    message: str


class BulkImportResponse(BaseModel):
    imported_count: int
    failed_count: int
    errors: List[ImportErrorItem] = Field(default_factory=list)


# --- Phase 2: Analytics & Public Verification Schemas ---
class ScoreDistributionBin(BaseModel):
    bin: str
    range: str
    count: int


class TopicPerformanceItem(BaseModel):
    topic: str
    accuracy_rate_percentage: float
    average_marks: float


class QuestionAnalyticsItem(BaseModel):
    question_id: str
    order: int
    prompt: str
    topic: str
    question_type: str
    configured_difficulty: str
    observed_difficulty: str
    empirical_difficulty_index: float
    total_appearances: int
    skip_count: int
    skip_rate_percentage: float
    correct_count: int
    accuracy_rate_percentage: float
    average_awarded_marks: float
    max_marks: float
    most_common_wrong_option: Optional[str] = None


class ExamAnalyticsResponse(BaseModel):
    exam_id: str
    exam_title: str
    total_submissions: int
    average_score: float
    median_score: float
    min_score: float
    max_score: float
    max_possible_score: float
    pass_rate_percentage: float
    score_distribution: List[ScoreDistributionBin]
    topic_performance: List[TopicPerformanceItem]
    question_analytics: List[QuestionAnalyticsItem]


class VerificationResponse(BaseModel):
    valid: bool
    verification_code: str
    candidate_masked_name: str
    masked_candidate_name: str
    exam_title: str
    total_score: float
    max_score: float
    percentage: float
    grade: str
    issued_at: datetime
    status: str

