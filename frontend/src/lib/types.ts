export type UserRole = "admin" | "examiner" | "candidate";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export type Difficulty = "easy" | "medium" | "hard";
export type QuestionType = "single_mcq" | "multi_select" | "written";
export type MarkingScheme = "exact" | "partial";

export interface QuestionOption {
  id: string;
  text: string;
}

export interface Question {
  id: string;
  topic: string;
  difficulty: Difficulty;
  question_type: QuestionType;
  prompt: string;
  options: QuestionOption[];
  correct_option_ids: string[];
  marks: number;
  negative_marks: number;
  marking_scheme: MarkingScheme;
  explanation?: string | null;
  created_by?: string | null;
  created_at: string;
}

export type ExamStatus = "draft" | "published" | "ongoing" | "completed";
export type AvailabilityStatus = "available_now" | "upcoming" | "completed";

export interface DifficultyDistribution {
  easy: number;
  medium: number;
  hard: number;
}

export interface Exam {
  id: string;
  title: string;
  instructions: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  total_marks: number;
  status: ExamStatus;
  results_published: boolean;
  randomize_questions: boolean;
  randomize_options: boolean;
  balanced_difficulty: boolean;
  difficulty_distribution: DifficultyDistribution | null;
  question_count: number;
  question_ids: string[];
  enrolled_candidate_count: number;
  enrolled_candidate_ids: string[];
  created_by?: string | null;
  created_at: string;
  // Candidate-specific fields
  availability_status?: AvailabilityStatus;
  my_attempt_id?: string | null;
  my_attempt_status?: "in_progress" | "submitted" | "graded" | null;
  my_score?: number | null;
  // Examiner detail fields
  questions?: Question[];
  enrolled_candidates?: Array<{ id: string; full_name: string; email: string }>;
}

export interface AttemptQuestion {
  snapshot_id: string;
  question_id: string;
  order: number;
  topic: string;
  difficulty: Difficulty;
  question_type: QuestionType;
  prompt: string;
  options: QuestionOption[];
  marks: number;
  negative_marks: number;
  marking_scheme: MarkingScheme;
}

export interface SavedAnswer {
  question_id: string;
  selected_option_ids: string[];
  written_text: string | null;
  is_marked_for_review: boolean;
  last_saved_at?: string;
}

export interface Announcement {
  id: string;
  exam_id?: string;
  message: string;
  created_at: string;
}

export interface AttemptWorkspaceResponse {
  attempt_id: string;
  exam_id: string;
  exam_title: string;
  exam_instructions: string;
  is_sandbox: boolean;
  status: "in_progress" | "submitted" | "graded";
  server_now: string;
  started_at: string;
  expires_at: string;
  remaining_seconds: number;
  duration_minutes: number;
  total_marks: number;
  questions: AttemptQuestion[];
  saved_answers: SavedAnswer[];
  active_announcements: Announcement[];
}

export interface IncidentEventInput {
  type?: string;
  event_type: string;
  timestamp: string;
  details: string;
}

export interface SyncAnswerInput {
  question_id: string;
  selected_option_ids: string[];
  written_text: string | null;
  is_marked_for_review: boolean;
  client_timestamp: string;
}

export interface SyncRequest {
  client_timestamp: string;
  answers: SyncAnswerInput[];
  incident_events: IncidentEventInput[];
}

export interface SyncResponse {
  attempt_id: string;
  status: "in_progress" | "submitted" | "graded";
  server_now: string;
  expires_at: string;
  remaining_seconds: number;
  synced_count: number;
  saved_answers: SavedAnswer[];
  active_announcements: Announcement[];
}

export interface SubmitResponse {
  attempt_id: string;
  status: "submitted" | "graded";
  submitted_at: string;
  objective_score: number;
  manual_score: number;
  total_score: number;
  max_score: number;
  verification_code: string;
  message: string;
}

export interface MonitorIncident {
  id: string;
  event_type: string;
  timestamp: string;
  details: string;
}

export interface MonitorCandidate {
  candidate_id: string;
  candidate_name: string;
  candidate_email: string;
  attempt_id: string | null;
  status: string;
  answered_count: number;
  total_questions: number;
  started_at: string | null;
  expires_at: string | null;
  last_sync_at: string | null;
  connection_status: "online" | "interrupted" | "submitted" | "not_started";
  incident_flags_count: number;
  recent_incidents: MonitorIncident[];
}

export interface MonitorResponse {
  exam_id: string;
  exam_title: string;
  exam_status: ExamStatus;
  server_now: string;
  summary: {
    total_enrolled: number;
    active_count: number;
    submitted_count: number;
    interrupted_count: number;
    not_started_count: number;
  };
  candidates: MonitorCandidate[];
  announcements: Announcement[];
}

export interface SubmissionResponseItem {
  question_id: string;
  order: number;
  topic: string;
  difficulty: Difficulty;
  question_type: QuestionType;
  prompt: string;
  options: QuestionOption[];
  correct_option_ids: string[];
  selected_option_ids: string[];
  written_text: string | null;
  marks: number;
  negative_marks: number;
  awarded_marks: number | null;
  is_manually_graded: boolean;
  feedback: string | null;
}

export interface SubmissionItem {
  attempt_id: string;
  exam_id: string;
  candidate_id: string;
  candidate_name: string;
  candidate_email: string;
  status: "in_progress" | "submitted" | "graded";
  started_at: string;
  submitted_at: string | null;
  objective_score: number;
  manual_score: number;
  total_score: number;
  max_score: number;
  verification_code: string | null;
  responses: SubmissionResponseItem[];
}

export interface GradeItemInput {
  question_id: string;
  awarded_marks: number;
  feedback?: string | null;
}

export interface ResultBreakdownItem {
  question_id: string;
  order: number;
  topic: string;
  difficulty: Difficulty;
  question_type: QuestionType;
  prompt: string;
  options: QuestionOption[];
  correct_option_ids: string[];
  selected_option_ids: string[];
  written_text: string | null;
  marks: number;
  awarded_marks: number;
  feedback: string | null;
}

export interface ResultResponse {
  attempt_id: string;
  exam_id: string;
  exam_title: string;
  candidate_name: string;
  candidate_email: string;
  status: "submitted" | "graded";
  results_published: boolean;
  started_at: string;
  submitted_at: string;
  objective_score: number;
  manual_score: number;
  total_score: number;
  max_score: number;
  percentage: number;
  grade: string;
  verification_code: string;
  verify_url: string;
  pdf_download_url: string;
  breakdown: ResultBreakdownItem[];
}

export interface AnalyticsResponse {
  exam_id: string;
  exam_title: string;
  total_submissions: number;
  average_score: number;
  median_score: number;
  min_score: number;
  max_score: number;
  max_possible_score: number;
  pass_rate_percentage: number;
  score_distribution: Array<{ bin: string; range: string; count: number }>;
  topic_performance: Array<{
    topic: string;
    accuracy_rate_percentage: number;
    average_marks: number;
  }>;
  question_analytics: Array<{
    question_id: string;
    order: number;
    prompt: string;
    topic: string;
    question_type: QuestionType;
    configured_difficulty: Difficulty;
    observed_difficulty: Difficulty;
    empirical_difficulty_index: number;
    total_appearances: number;
    skip_count: number;
    skip_rate_percentage: number;
    correct_count: number;
    accuracy_rate_percentage: number;
    average_awarded_marks: number;
    max_marks: number;
    most_common_wrong_option: string | null;
  }>;
}

export interface ImportErrorItem {
  row: number;
  field: string;
  reason: string;
  message: string;
}

export interface ImportResponse {
  imported_count: number;
  failed_count: number;
  errors: ImportErrorItem[];
}

export interface VerifyResponse {
  valid: boolean;
  verification_code: string;
  candidate_masked_name?: string;
  masked_candidate_name?: string;
  exam_title?: string;
  total_score?: number;
  max_score?: number;
  percentage?: number;
  grade?: string;
  issued_at?: string;
  status?: string;
  message?: string;
}
