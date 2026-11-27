from datetime import datetime
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator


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
