# Secure Examination Management System — Master Specification Contract (`SPEC.md`)

**Version:** 2.0.0 (Locked Production Contract)  
**Team Ownership:**
* **Person A (`/backend` ONLY):** FastAPI, SQLAlchemy (SQLite WAL), JWT Auth, RBAC, Exam & Attempt Engine, Stratified Difficulty Balancing (Innovation 5.2), Failure-Resilient Sync & Server Clock (Innovation 5.3), Grading Engine, Live Monitoring, Bulk CSV/JSON Import, Question Analytics, Verifiable PDF & QR Generator, `seed.py`.
* **Person B (`/frontend` ONLY):** Next.js (App Router, TypeScript, Tailwind CSS), Typed API Client with Mock Fallback, Admin/Examiner/Candidate Portals, Failure-Resilient Exam Workspace, Customizable Preferences, Digital Scratchpad, Live Monitor Room, Grading Studio, Recharts Analytics, Public QR Verification UI.

---

## 0. Global Networking, Base URL & Routing Rules

* **Backend Base URL:** `http://localhost:8000` (All routes below are mounted directly at root, e.g. `http://localhost:8000/auth/login`, AND optionally aliased under `/api/v1` so requests to either `/auth/login` or `/api/v1/auth/login` succeed).
* **Frontend Origin:** `http://localhost:3000` (Backend CORS must allow `http://localhost:3000`, `http://127.0.0.1:3000`, and `*` with credentials/headers).
* **Timestamps:** All timestamps are ISO-8601 UTC strings (e.g., `"2026-11-27T12:00:00Z"`).
* **Authentication Header:** `Authorization: Bearer <access_token>` (Supports both standard `OAuth2PasswordBearer` / JSON login).
* **Health Check:** `GET /health` → `200 OK` `{"status": "ok", "server_now": "2026-11-27T12:00:00Z"}`

---

## 1. Pre-Seeded Demo Credentials & Authentication (`/auth`)

### 1.1 Locked Demo Credentials (Used by `seed.py`, `/login` One-Click Buttons, and `test_e2e.py`)

Both `/backend/seed.py` and `/frontend/src/app/login` MUST use these exact credentials:

| Role | Email | Password | Full Name |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@exam.edu` | `Admin123!` | `System Administrator` |
| **Examiner 1** | `examiner@exam.edu` | `Examiner123!` | `Dr. Sarah Connor` |
| **Examiner 2** | `examiner2@exam.edu` | `Examiner123!` | `Prof. Alan Turing` |
| **Candidate 1 (Primary Demo)** | `candidate@exam.edu` | `Candidate123!` | `Alice Smith` |
| **Candidate 2..15** | `candidate2@exam.edu` .. `candidate15@exam.edu` | `Candidate123!` | `Candidate 2` .. `Candidate 15` |

### 1.2 Auth Endpoints

#### `POST /auth/login`
Accepts JSON body `{"email": "...", "password": "..."}` (also accepts form data `username`/`password` for Swagger UI `/docs` compatibility).
* **Request (JSON):**
  ```json
  {
    "email": "examiner@exam.edu",
    "password": "Examiner123!"
  }
  ```
* **Response `200 OK`:**
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer",
    "user": {
      "id": "usr_examiner_1",
      "email": "examiner@exam.edu",
      "full_name": "Dr. Sarah Connor",
      "role": "examiner",
      "is_active": true,
      "created_at": "2026-11-27T08:00:00Z"
    }
  }
  ```
* **Errors:** `401 Unauthorized` (`{"detail": "Invalid email or password"}`), `403 Forbidden` (`{"detail": "User account is deactivated"}`).

#### `GET /auth/me`
Returns the currently authenticated user profile from the Bearer token.
* **Response `200 OK`:**
  ```json
  {
    "id": "usr_examiner_1",
    "email": "examiner@exam.edu",
    "full_name": "Dr. Sarah Connor",
    "role": "examiner",
    "is_active": true,
    "created_at": "2026-11-27T08:00:00Z"
  }
  ```

---

## 2. Database Schema & ORM Contract (`/backend/models.py`)

SQLite must be configured with `PRAGMA journal_mode=WAL;` and `check_same_thread=False` in `database.py` to support concurrent polling during live exams.

### 2.1 Core Tables & Columns

1. **`User` (`tablename = "users"`)**
   * `id`: `String`, Primary Key (UUID or prefixed string e.g. `"usr_..."`)
   * `email`: `String`, Unique, Indexed, Not Null
   * `full_name`: `String`, Not Null
   * `hashed_password`: `String`, Not Null
   * `role`: `String`, Not Null (`"admin"` | `"examiner"` | `"candidate"`)
   * `is_active`: `Boolean`, Default `True`
   * `created_at`: `DateTime`, Default UTC now

2. **`Question` (`tablename = "questions"`)**
   * `id`: `String`, Primary Key (e.g. `"qst_..."`)
   * `topic`: `String`, Indexed, Not Null (e.g. `"Algorithms"`, `"Databases"`, `"Networks"`, `"Operating Systems"`)
   * `difficulty`: `String`, Indexed, Not Null (`"easy"` | `"medium"` | `"hard"`)
   * `question_type`: `String`, Not Null (`"single_mcq"` | `"multi_select"` | `"written"`)
   * `prompt`: `Text`, Not Null
   * `options`: `JSON`, Default `[]` — List of `{"id": "opt_1", "text": "..."}` (empty list `[]` for `"written"`)
   * `correct_option_ids`: `JSON`, Default `[]` — List of option ID strings (empty list `[]` for `"written"`). **NEVER exposed to candidates during an active exam.**
   * `marks`: `Float`, Not Null, Default `1.0`
   * `negative_marks`: `Float`, Not Null, Default `0.0`
   * `marking_scheme`: `String`, Default `"exact"` (`"exact"` | `"partial"` — controls multi-select auto-grading)
   * `explanation`: `Text`, Nullable (optional rationale shown after results are published)
   * `created_by`: `String`, ForeignKey(`users.id`), Nullable
   * `created_at`: `DateTime`, Default UTC now

3. **`Exam` (`tablename = "exams"`)**
   * `id`: `String`, Primary Key (e.g. `"exm_..."`)
   * `title`: `String`, Not Null
   * `instructions`: `Text`, Default `""`
   * `start_time`: `DateTime`, Not Null (UTC)
   * `end_time`: `DateTime`, Not Null (UTC)
   * `duration_minutes`: `Integer`, Not Null (e.g. `60`)
   * `total_marks`: `Float`, Not Null, Default `0.0` (auto-calculated from assigned questions or target quota)
   * `status`: `String`, Not Null, Default `"draft"` (`"draft"` | `"published"` | `"ongoing"` | `"completed"`)
   * `results_published`: `Boolean`, Default `False`
   * `randomize_questions`: `Boolean`, Default `True`
   * `randomize_options`: `Boolean`, Default `True`
   * `balanced_difficulty`: `Boolean`, Default `True` (**Open Innovation 5.2: Stratified Difficulty Balancing**)
   * `difficulty_distribution`: `JSON`, Nullable — Optional target quota `{"easy": int, "medium": int, "hard": int}`. If null/omitted, uses all assigned questions stratified evenly by `(topic, difficulty)`.
   * `created_by`: `String`, ForeignKey(`users.id`), Nullable
   * `created_at`: `DateTime`, Default UTC now

4. **`ExamQuestion` (`tablename = "exam_questions"`)**
   * `id`: `Integer`, Primary Key, Autoincrement
   * `exam_id`: `String`, ForeignKey(`exams.id`, ondelete="CASCADE"), Indexed
   * `question_id`: `String`, ForeignKey(`questions.id`, ondelete="CASCADE"), Indexed
   * `display_order`: `Integer`, Default `0`

5. **`ExamEnrollment` (`tablename = "exam_enrollments"`)**
   * `id`: `Integer`, Primary Key, Autoincrement
   * `exam_id`: `String`, ForeignKey(`exams.id`, ondelete="CASCADE"), Indexed
   * `candidate_id`: `String`, ForeignKey(`users.id`, ondelete="CASCADE"), Indexed
   * `enrolled_at`: `DateTime`, Default UTC now

6. **`Attempt` (`tablename = "attempts"`)**
   * `id`: `String`, Primary Key (e.g. `"att_..."`)
   * `exam_id`: `String`, ForeignKey(`exams.id`, ondelete="CASCADE"), Indexed
   * `candidate_id`: `String`, ForeignKey(`users.id`, ondelete="CASCADE"), Indexed
   * `is_sandbox`: `Boolean`, Default `False` (**Secondary Feature 4.3: Excluded from real stats/monitoring**)
   * `status`: `String`, Not Null, Default `"in_progress"` (`"in_progress"` | `"submitted"` | `"graded"`)
   * `started_at`: `DateTime`, Not Null
   * `expires_at`: `DateTime`, Not Null (`min(started_at + duration_minutes, exam.end_time)` for real attempts; `started_at + duration_minutes` for sandbox)
   * `submitted_at`: `DateTime`, Nullable
   * `last_sync_at`: `DateTime`, Default UTC now
   * `objective_score`: `Float`, Default `0.0`
   * `manual_score`: `Float`, Default `0.0`
   * `total_score`: `Float`, Default `0.0`
   * `max_score`: `Float`, Default `0.0`
   * `verification_code`: `String`, Unique, Indexed, Nullable (SHA-256 derived short/full verification hash generated on submission/grading, e.g. `"VRF-8F92A1C4B7E2"`)

7. **`AttemptQuestionSnapshot` (`tablename = "attempt_question_snapshots"`)**
   * *Immutable freeze of the question, shuffled options, and marking rules at the exact moment `/start` is called (Technical Requirement Section 06).*
   * `id`: `String`, Primary Key (e.g. `"snp_..."`)
   * `attempt_id`: `String`, ForeignKey(`attempts.id`, ondelete="CASCADE"), Indexed
   * `question_id`: `String`, Not Null
   * `display_order`: `Integer`, Not Null
   * `topic`: `String`, Not Null
   * `difficulty`: `String`, Not Null
   * `question_type`: `String`, Not Null
   * `prompt`: `Text`, Not Null
   * `options`: `JSON`, Not Null (Stored in the exact shuffled order presented to this candidate)
   * `correct_option_ids`: `JSON`, Not Null (Frozen copy of answer key at attempt start)
   * `marks`: `Float`, Not Null
   * `negative_marks`: `Float`, Not Null
   * `marking_scheme`: `String`, Not Null, Default `"exact"`

8. **`AttemptAnswer` (`tablename = "attempt_answers"`)**
   * `id`: `String`, Primary Key
   * `attempt_id`: `String`, ForeignKey(`attempts.id`, ondelete="CASCADE"), Indexed
   * `question_id`: `String`, Not Null, Indexed
   * `selected_option_ids`: `JSON`, Default `[]`
   * `written_text`: `Text`, Nullable
   * `is_marked_for_review`: `Boolean`, Default `False`
   * `awarded_marks`: `Float`, Nullable
   * `is_auto_graded`: `Boolean`, Default `False`
   * `is_manually_graded`: `Boolean`, Default `False`
   * `examiner_feedback`: `Text`, Nullable
   * `client_timestamp`: `String`, Nullable
   * `last_saved_at`: `DateTime`, Default UTC now

9. **`IncidentEvent` (`tablename = "incident_events"`)**
   * `id`: `String`, Primary Key
   * `attempt_id`: `String`, ForeignKey(`attempts.id`, ondelete="CASCADE"), Indexed
   * `event_type`: `String`, Not Null (`"tab_hidden"` | `"window_blur"` | `"fullscreen_exit"` | `"offline_gap"` | `"offline_reconnect"` | `"copy_attempt"`)
   * `timestamp`: `String`, Not Null
   * `details`: `Text`, Not Null
   * `created_at`: `DateTime`, Default UTC now

10. **`Announcement` (`tablename = "announcements"`)**
    * `id`: `String`, Primary Key
    * `exam_id`: `String`, ForeignKey(`exams.id`, ondelete="CASCADE"), Indexed
    * `message`: `Text`, Not Null
    * `created_by`: `String`, ForeignKey(`users.id`), Nullable
    * `created_at`: `DateTime`, Default UTC now

---

## 3. User & Candidate Administration API (`/admin/users` & `/candidates`)

### 3.1 Admin User Management
* **`GET /admin/users`** (Allowed roles: `admin`, and `examiner` when querying `?role=candidate` for enrollment)
  * **Query Params:** `role` (optional: `admin` | `examiner` | `candidate`), `search` (optional string), `skip` (default `0`), `limit` (default `100`)
  * **Response `200 OK`:**
    ```json
    [
      {
        "id": "usr_cand_1",
        "email": "candidate@exam.edu",
        "full_name": "Alice Smith",
        "role": "candidate",
        "is_active": true,
        "created_at": "2026-11-27T08:00:00Z"
      }
    ]
    ```
* **`GET /candidates`** (Convenience alias for `examiner` and `admin` to fetch all active candidates for Exam Builder enrollment)
  * **Response `200 OK`:** Same list of candidate User objects as above.
* **`POST /admin/users`** (Role: `admin`)
  * **Request:**
    ```json
    {
      "email": "newuser@exam.edu",
      "full_name": "Prof. Charles Xavier",
      "role": "examiner",
      "password": "Password123!",
      "is_active": true
    }
    ```
  * **Response `201 Created`:** User object.
* **`PATCH /admin/users/{id}`** & **`PUT /admin/users/{id}`** (Role: `admin`)
  * **Request:** *(All fields optional)*
    ```json
    {
      "full_name": "Prof. Charles Xavier",
      "role": "examiner",
      "is_active": false,
      "password": "OptionalNewPassword123!"
    }
    ```
  * **Response `200 OK`:** Updated User object.
* **`DELETE /admin/users/{id}`** (Role: `admin`)
  * **Response `200 OK`:** `{"deleted": true, "id": "usr_..."}`

---

## 4. Question Bank API (`/questions`)

*Accessible to `examiner` and `admin`. Candidates are strictly forbidden (`403 Forbidden`) from calling `/questions` directly.*

#### `GET /questions`
* **Query Params:** `topic` (optional), `difficulty` (`easy` | `medium` | `hard`), `question_type` (`single_mcq` | `multi_select` | `written`), `search` (optional), `skip` (default 0), `limit` (default 200)
* **Response `200 OK`:**
  ```json
  [
    {
      "id": "qst_1",
      "topic": "Algorithms",
      "difficulty": "medium",
      "question_type": "single_mcq",
      "prompt": "What is the amortized time complexity of appending to a dynamic array?",
      "options": [
        { "id": "opt_1", "text": "O(1)" },
        { "id": "opt_2", "text": "O(n)" },
        { "id": "opt_3", "text": "O(log n)" },
        { "id": "opt_4", "text": "O(n log n)" }
      ],
      "correct_option_ids": ["opt_1"],
      "marks": 2.0,
      "negative_marks": 0.5,
      "marking_scheme": "exact",
      "explanation": "Doubling capacity causes O(n) copy only every n steps, amortizing to O(1).",
      "created_at": "2026-11-27T08:00:00Z"
    }
  ]
  ```

#### `GET /questions/{id}`
* **Response `200 OK`:** Single Question object.

#### `POST /questions`
* **Request:**
  ```json
  {
    "topic": "Algorithms",
    "difficulty": "medium",
    "question_type": "single_mcq",
    "prompt": "What is the amortized time complexity of appending to a dynamic array?",
    "options": [
      { "id": "opt_1", "text": "O(1)" },
      { "id": "opt_2", "text": "O(n)" },
      { "id": "opt_3", "text": "O(log n)" },
      { "id": "opt_4", "text": "O(n log n)" }
    ],
    "correct_option_ids": ["opt_1"],
    "marks": 2.0,
    "negative_marks": 0.5,
    "marking_scheme": "exact",
    "explanation": "Optional explanation"
  }
  ```
* **Validation:**
  * For `single_mcq`, `options` must have $\ge 2$ items and `correct_option_ids` must have exactly 1 valid option ID.
  * For `multi_select`, `options` must have $\ge 2$ items and `correct_option_ids` must have $\ge 1$ valid option ID.
  * For `written`, `options` and `correct_option_ids` default to `[]`.
  * `marks > 0` and `negative_marks >= 0`.
* **Response `201 Created`:** Created Question object.

#### `PUT /questions/{id}` & `PATCH /questions/{id}`
* Updates question fields in the question bank. Does NOT mutate existing `AttemptQuestionSnapshot` rows of already started attempts.
* **Response `200 OK`:** Updated Question object.

#### `DELETE /questions/{id}`
* **Response `200 OK`:** `{"deleted": true, "id": "qst_1"}`

---

## 5. Examination Management API (`/exams`)

### 5.1 Lifecycle States
* `"draft"`: Editable by examiner; invisible to candidates.
* `"published"`: Scheduled and visible to enrolled candidates as `"upcoming"` (if `server_now < start_time`) or `"available_now"` (if `start_time <= server_now <= end_time`).
* `"ongoing"`: Active exam window (`start_time <= server_now <= end_time`) or transitioned manually by examiner. Candidates can start/resume attempts.
* `"completed"`: Exam window ended or closed by examiner. No new real attempts allowed.

### 5.2 Endpoints

#### `GET /exams`
* **If `examiner` or `admin`:** Returns all exams with full configuration, question IDs, and counts.
* **If `candidate`:** Returns ONLY non-draft exams where the candidate is enrolled, enriched with candidate-specific status fields (`availability_status`, `my_attempt_id`, `my_attempt_status`, `my_score`).
* **Response `200 OK`:**
  ```json
  [
    {
      "id": "exm_ongoing_1",
      "title": "Computer Science Comprehensive Assessment",
      "instructions": "Answer all questions carefully. Offline answers queue automatically.",
      "start_time": "2026-11-27T08:00:00Z",
      "end_time": "2026-11-28T20:00:00Z",
      "duration_minutes": 45,
      "total_marks": 25.0,
      "status": "ongoing",
      "results_published": false,
      "randomize_questions": true,
      "randomize_options": true,
      "balanced_difficulty": true,
      "difficulty_distribution": { "easy": 3, "medium": 3, "hard": 2 },
      "question_count": 8,
      "question_ids": ["qst_1", "qst_2", "qst_3"],
      "enrolled_candidate_count": 15,
      "enrolled_candidate_ids": ["usr_cand_1", "usr_cand_2"],
      "created_by": "usr_examiner_1",
      "created_at": "2026-11-27T08:00:00Z",
      "availability_status": "available_now",
      "my_attempt_id": "att_123",
      "my_attempt_status": "in_progress",
      "my_score": null
    }
  ]
  ```
  *(Note: `availability_status` for candidates is computed dynamically on the server as `"available_now"`, `"upcoming"`, or `"completed"` based on `server_now`, `exam.status`, and whether the candidate has already submitted their attempt).*

#### `GET /exams/{id}`
* Returns single exam detail. For `examiner`/`admin`, includes full `questions` list (full question objects) and `enrolled_candidates` list (`[{id, full_name, email}]`) alongside `question_ids` and `enrolled_candidate_ids`. For `candidate`, never exposes `questions` or `correct_option_ids` before attempt start.

#### `POST /exams` (Role: `examiner` | `admin`)
* **Request:**
  ```json
  {
    "title": "Distributed Systems Final",
    "instructions": "Use the built-in digital scratchpad for state diagrams.",
    "start_time": "2026-11-27T10:00:00Z",
    "end_time": "2026-11-28T18:00:00Z",
    "duration_minutes": 60,
    "randomize_questions": true,
    "randomize_options": true,
    "balanced_difficulty": true,
    "difficulty_distribution": null,
    "question_ids": ["qst_1", "qst_2", "qst_3"],
    "enrolled_candidate_ids": ["usr_cand_1", "usr_cand_2"]
  }
  ```
* **Response `201 Created`:** Created Exam object.

#### `PUT /exams/{id}` & `PATCH /exams/{id}` (Role: `examiner` | `admin`)
* Updates exam details, `question_ids`, `enrolled_candidate_ids`, `status`, or settings.
* **Response `200 OK`:** Updated Exam object.

#### `POST /exams/{id}/enroll` (Role: `examiner` | `admin`)
* Enrolls candidates into the exam (idempotent—ignores already enrolled candidates; supports `candidate_ids` or `emails`).
* **Request:**
  ```json
  {
    "candidate_ids": ["usr_cand_1", "usr_cand_2"],
    "emails": ["candidate3@exam.edu"]
  }
  ```
* **Response `200 OK`:**
  ```json
  {
    "exam_id": "exm_ongoing_1",
    "enrolled_count": 3,
    "enrolled_candidate_ids": ["usr_cand_1", "usr_cand_2", "usr_cand_3"]
  }
  ```

#### `POST /exams/{id}/publish` & `POST /exams/{id}/status` (Role: `examiner` | `admin`)
* `POST /exams/{id}/publish`: Validates `question_count > 0` and `start_time < end_time`, transitions exam to `"published"` (or `"ongoing"` if `start_time <= server_now <= end_time`).
* `POST /exams/{id}/status`: Request `{"status": "published" | "ongoing" | "completed" | "draft"}` to explicitly transition lifecycle state.
* **Response `200 OK`:** Updated Exam object.

---

## 6. Attempt Engine, Stratified Randomization & Offline Sync (`/attempts`)

### 6.1 Stratified Difficulty Balancing Algorithm (Open Innovation 5.2)
When `POST /exams/{id}/start` creates a new attempt:
1. Fetch the pool of questions assigned to the exam (or if `difficulty_distribution` is set, draw from the assigned pool grouped by difficulty `"easy"`, `"medium"`, `"hard"` and `topic`).
2. If `balanced_difficulty == True`:
   * Group available pool into strata by `(difficulty, topic)`.
   * If `difficulty_distribution` specifies exact quotas (e.g. `{"easy": 3, "medium": 3, "hard": 2}`), draw that exact number of questions per difficulty tier, round-robin across topics so every candidate receives the exact same difficulty and topic weight distribution.
   * If `difficulty_distribution` is null/empty, group the assigned questions into difficulty tiers (`easy`, `medium`, `hard`) and topic buckets, shuffling independently within each `(difficulty, topic)` stratum so difficulty balance is invariant across the exam timeline while question order within each stratum varies per candidate.
3. If `randomize_options == True`, shuffle the `options` array for each objective question before saving it into `AttemptQuestionSnapshot`.
4. Store the resulting sequence in `AttemptQuestionSnapshot` and calculate `max_score = sum(q.marks)`.

### 6.2 Endpoints

#### `POST /exams/{id}/start`
Starts a new attempt or returns the existing active attempt if already started.
* **Query Param:** `sandbox` (`boolean`, default `false`).
  * If `sandbox=true`: Requires `examiner` or `admin` role. Sets `is_sandbox=True`. Always creates a fresh sandbox attempt (or resumes active sandbox attempt) bypassing schedule window & enrollment restrictions.
  * If `sandbox=false`: Requires `candidate` role (or enrolled user), verifies candidate is enrolled in exam, verifies exam status is `"published"` or `"ongoing"` and `start_time <= server_now <= end_time`.
* **Server Clock Enforcement:**
  * `server_now = datetime.now(timezone.utc)`
  * `expires_at = min(started_at + timedelta(minutes=exam.duration_minutes), exam.end_time)` (for sandbox: `started_at + timedelta(minutes=exam.duration_minutes)`).
* **Response `200 OK` (`AttemptWorkspaceResponse`):**
  ```json
  {
    "attempt_id": "att_01H...",
    "exam_id": "exm_ongoing_1",
    "exam_title": "Computer Science Comprehensive Assessment",
    "exam_instructions": "Answer all questions carefully.",
    "is_sandbox": false,
    "status": "in_progress",
    "server_now": "2026-11-27T12:05:00Z",
    "started_at": "2026-11-27T12:05:00Z",
    "expires_at": "2026-11-27T12:50:00Z",
    "remaining_seconds": 2700,
    "duration_minutes": 45,
    "total_marks": 25.0,
    "questions": [
      {
        "snapshot_id": "snp_1",
        "question_id": "qst_1",
        "order": 1,
        "topic": "Algorithms",
        "difficulty": "medium",
        "question_type": "single_mcq",
        "prompt": "What is the amortized time complexity of appending to a dynamic array?",
        "options": [
          { "id": "opt_2", "text": "O(n)" },
          { "id": "opt_1", "text": "O(1)" },
          { "id": "opt_3", "text": "O(log n)" },
          { "id": "opt_4", "text": "O(n log n)" }
        ],
        "marks": 2.0,
        "negative_marks": 0.5,
        "marking_scheme": "exact"
      }
    ],
    "saved_answers": [
      {
        "question_id": "qst_1",
        "selected_option_ids": ["opt_1"],
        "written_text": null,
        "is_marked_for_review": false,
        "last_saved_at": "2026-11-27T12:06:10Z"
      }
    ],
    "active_announcements": [
      {
        "id": "anc_1",
        "message": "Welcome to the exam. Good luck!",
        "created_at": "2026-11-27T12:00:00Z"
      }
    ]
  }
  ```

#### `GET /attempts/{id}`
Fetches an existing attempt workspace by `attempt_id` (used when the candidate refreshes `/exam/[attemptId]` or resumes after browser restart).
* **Authorization:** Owning candidate, or `examiner`/`admin`.
* **Expiry Check:** If `attempt.status == "in_progress"` and `server_now > attempt.expires_at + 10s`, automatically finalizes and auto-grades the attempt before returning!
* **Response `200 OK`:** Exact same `AttemptWorkspaceResponse` payload as `POST /exams/{id}/start`.

#### `POST /attempts/{id}/sync`
Idempotent batch answer save, heartbeat, and incident event logger (**Open Innovation 5.3 & Feature 4.1**).
* **Grace Buffer Enforcement:**
  * If `server_now <= attempt.expires_at + timedelta(seconds=10)` and `attempt.status == "in_progress"`: Upserts all provided answers and logs `incident_events`.
  * If `server_now > attempt.expires_at + timedelta(seconds=10)`: Auto-submits and auto-grades the attempt using previously saved answers, and returns `"status": "submitted"` so the frontend gracefully redirects to submission summary.
* **Request:**
  ```json
  {
    "client_timestamp": "2026-11-27T12:15:30Z",
    "answers": [
      {
        "question_id": "qst_1",
        "selected_option_ids": ["opt_1"],
        "written_text": null,
        "is_marked_for_review": false,
        "client_timestamp": "2026-11-27T12:15:25Z"
      }
    ],
    "incident_events": [
      {
        "type": "tab_hidden",
        "event_type": "tab_hidden",
        "timestamp": "2026-11-27T12:14:00Z",
        "details": "Tab visibility hidden for 4 seconds"
      }
    ]
  }
  ```
  *(Note: Backend accepts either `type` or `event_type` on items in `incident_events` so neither naming convention can fail validation).*
* **Response `200 OK`:**
  ```json
  {
    "attempt_id": "att_01H...",
    "status": "in_progress",
    "server_now": "2026-11-27T12:15:31Z",
    "expires_at": "2026-11-27T12:50:00Z",
    "remaining_seconds": 2069,
    "synced_count": 1,
    "saved_answers": [
      {
        "question_id": "qst_1",
        "selected_option_ids": ["opt_1"],
        "written_text": null,
        "is_marked_for_review": false,
        "last_saved_at": "2026-11-27T12:15:31Z"
      }
    ],
    "active_announcements": [
      {
        "id": "anc_1",
        "message": "Clarification: Question 2 assumes 0-indexed arrays.",
        "created_at": "2026-11-27T12:10:00Z"
      }
    ]
  }
  ```

#### `POST /attempts/{id}/submit`
Finalizes an attempt, runs automatic objective grading, generates a unique `verification_code`, and sets `status`.
* **Request (Optional final answers flush):** Can be empty `{}` or contain `{"answers": [...]}` which are saved first if within expiry buffer.
* **Auto-Grading Rules (Core 3.7):**
  * **`single_mcq`**:
    * Empty selection (`[]`): `0.0` marks.
    * Matches `correct_option_ids`: `+marks`.
    * Wrong selection: `-negative_marks`.
  * **`multi_select`**:
    * Empty selection (`[]`): `0.0` marks.
    * If any selected option is NOT in `correct_option_ids`: `-negative_marks` (or `0.0` if `negative_marks == 0`).
    * If all selected options are in `correct_option_ids`:
      * When `marking_scheme == "exact"`: `+marks` if `set(selected) == set(correct)` else `0.0`.
      * When `marking_scheme == "partial"`: `round(marks * (len(selected) / len(correct)), 2)`.
  * **`written`**:
    * `awarded_marks = 0.0` initially, `is_manually_graded = False`.
  * **Attempt Status after Submit:**
    * If the exam has 0 `"written"` questions, `attempt.status` becomes `"graded"`.
    * If the exam has $\ge 1$ `"written"` questions, `attempt.status` becomes `"submitted"` (awaiting manual examiner review, though objective score is already computed).
  * **Total Score:** `attempt.total_score = max(0.0, round(objective_score + manual_score, 2))`
  * **Verification Code:** Generates deterministic or unique SHA-256 verification code: e.g., `"VRF-" + sha256(f"{attempt.id}:{attempt.candidate_id}:{attempt.submitted_at}").hexdigest()[:12].upper()`.
* **Response `200 OK`:**
  ```json
  {
    "attempt_id": "att_01H...",
    "status": "submitted",
    "submitted_at": "2026-11-27T12:40:00Z",
    "objective_score": 16.0,
    "manual_score": 0.0,
    "total_score": 16.0,
    "max_score": 25.0,
    "verification_code": "VRF-8F92A1C4B7E2",
    "message": "Examination attempt submitted and objective responses graded."
  }
  ```

---

## 7. Live Examination Monitoring & Broadcast Announcements

*Role: `examiner` | `admin`. Strictly excludes `is_sandbox == True` attempts.*

#### `GET /exams/{id}/monitor`
* **Connection Status Logic:**
  * If `attempt.status in ["submitted", "graded"]`: `"submitted"`
  * Else if `(server_now - attempt.last_sync_at).total_seconds() <= 25`: `"online"`
  * Else: `"interrupted"`
* **Response `200 OK`:**
  ```json
  {
    "exam_id": "exm_ongoing_1",
    "exam_title": "Computer Science Comprehensive Assessment",
    "exam_status": "ongoing",
    "server_now": "2026-11-27T12:20:00Z",
    "summary": {
      "total_enrolled": 15,
      "active_count": 10,
      "submitted_count": 3,
      "interrupted_count": 1,
      "not_started_count": 1
    },
    "candidates": [
      {
        "candidate_id": "usr_cand_1",
        "candidate_name": "Alice Smith",
        "candidate_email": "candidate@exam.edu",
        "attempt_id": "att_01H...",
        "status": "in_progress",
        "answered_count": 6,
        "total_questions": 8,
        "started_at": "2026-11-27T12:05:00Z",
        "expires_at": "2026-11-27T12:50:00Z",
        "last_sync_at": "2026-11-27T12:19:50Z",
        "connection_status": "online",
        "incident_flags_count": 1,
        "recent_incidents": [
          {
            "id": "inc_1",
            "event_type": "offline_reconnect",
            "timestamp": "2026-11-27T12:15:28Z",
            "details": "Review Indicator (Non-Conclusive): Network restored and 2 queued answers synced."
          }
        ]
      }
    ],
    "announcements": [
      {
        "id": "anc_1",
        "message": "15 minutes remaining.",
        "created_at": "2026-11-27T12:15:00Z"
      }
    ]
  }
  ```

#### `GET /exams/{id}/announcements`
* Accessible to `candidate`, `examiner`, `admin`.
* **Response `200 OK`:** List of `{ "id": "...", "exam_id": "...", "message": "...", "created_at": "..." }` ordered newest first.

#### `POST /exams/{id}/announcements` (Role: `examiner` | `admin`)
* **Request:** `{"message": "Notice: Question 4 diagram values are in milliseconds."}`
* **Response `201 Created`:** Created Announcement object.

---

## 8. Evaluation, Manual Grading, Results & Question Analytics

#### `GET /exams/{id}/submissions` (Role: `examiner` | `admin`)
Returns all non-sandbox attempts for the exam with full question-by-question responses for the Examiner Grading Studio (`/examiner/exams/[id]/grade`).
* **Response `200 OK`:**
  ```json
  [
    {
      "attempt_id": "att_01H...",
      "exam_id": "exm_ongoing_1",
      "candidate_id": "usr_cand_1",
      "candidate_name": "Alice Smith",
      "candidate_email": "candidate@exam.edu",
      "status": "submitted",
      "started_at": "2026-11-27T12:05:00Z",
      "submitted_at": "2026-11-27T12:40:00Z",
      "objective_score": 16.0,
      "manual_score": 4.0,
      "total_score": 20.0,
      "max_score": 25.0,
      "verification_code": "VRF-8F92A1C4B7E2",
      "responses": [
        {
          "question_id": "qst_written_1",
          "order": 8,
          "topic": "Distributed Systems",
          "difficulty": "hard",
          "question_type": "written",
          "prompt": "Explain how Raft prevents split-brain during network partitions.",
          "options": [],
          "correct_option_ids": [],
          "selected_option_ids": [],
          "written_text": "Raft requires a strict quorum majority ((N/2)+1) to elect a leader and commit log entries...",
          "marks": 5.0,
          "negative_marks": 0.0,
          "awarded_marks": 4.0,
          "is_manually_graded": true,
          "feedback": "Strong explanation of quorum intersection."
        }
      ]
    }
  ]
  ```

#### `POST /attempts/{id}/grade` (Role: `examiner` | `admin`)
Manually scores written responses (or overrides question scores) with strict max-marks validation.
* **Request:**
  ```json
  {
    "grades": [
      {
        "question_id": "qst_written_1",
        "awarded_marks": 4.5,
        "feedback": "Excellent analysis of Raft quorum intersection."
      }
    ]
  }
  ```
* **Validation:** For each item, `0 <= awarded_marks <= snapshot.marks`. Returns `400 Bad Request` or `422 Unprocessable Entity` if out of bounds.
* **Side Effect:** Recalculates `attempt.manual_score` and `attempt.total_score`. Sets `attempt.status = "graded"`.
* **Response `200 OK`:** Updated submission object with recalculated scores.

#### `POST /exams/{id}/publish-results` (Role: `examiner` | `admin`)
Publishes results to candidates.
* **Side Effect:** Sets `exam.results_published = True` and `exam.status = "completed"`. Marks any remainingsubmitted attempts as `"graded"`.
* **Response `200 OK`:**
  ```json
  {
    "exam_id": "exm_ongoing_1",
    "status": "completed",
    "results_published": true,
    "published_attempts_count": 14,
    "message": "Results published successfully."
  }
  ```

#### `GET /attempts/{id}/result` (Role: Owning `candidate` after publication, or `examiner` / `admin` anytime)
Used by Candidate Scorecard page (`/candidate/results/[attemptId]`).
* **Access Check:** If current user is a `candidate`, verifies `attempt.candidate_id == current_user.id` AND (`exam.results_published == True` or `attempt.is_sandbox == True`), otherwise returns `403 Forbidden`.
* **Response `200 OK`:**
  ```json
  {
    "attempt_id": "att_01H...",
    "exam_id": "exm_completed_1",
    "exam_title": "Database Systems Midterm",
    "candidate_name": "Alice Smith",
    "candidate_email": "candidate@exam.edu",
    "status": "graded",
    "results_published": true,
    "started_at": "2026-11-26T10:00:00Z",
    "submitted_at": "2026-11-26T10:42:00Z",
    "objective_score": 18.0,
    "manual_score": 4.5,
    "total_score": 22.5,
    "max_score": 25.0,
    "percentage": 90.0,
    "grade": "A+",
    "verification_code": "VRF-8F92A1C4B7E2",
    "verify_url": "/verify/VRF-8F92A1C4B7E2",
    "pdf_download_url": "/reports/att_01H.../pdf",
    "breakdown": [
      {
        "question_id": "qst_1",
        "order": 1,
        "topic": "Indexing",
        "difficulty": "medium",
        "question_type": "single_mcq",
        "prompt": "Which tree structure is most commonly used for relational database disk indexes?",
        "options": [
          { "id": "opt_1", "text": "B+ Tree" },
          { "id": "opt_2", "text": "Binary Search Tree" }
        ],
        "correct_option_ids": ["opt_1"],
        "selected_option_ids": ["opt_1"],
        "written_text": null,
        "marks": 2.0,
        "awarded_marks": 2.0,
        "feedback": null
      }
    ]
  }
  ```

#### `GET /exams/{id}/analytics` (Role: `examiner` | `admin`)
Computes exam-wide and question-level analytics (**Secondary Feature 4.5**). Strictly excludes `is_sandbox == True` attempts.
* **Response `200 OK`:**
  ```json
  {
    "exam_id": "exm_completed_1",
    "exam_title": "Database Systems Midterm",
    "total_submissions": 14,
    "average_score": 19.4,
    "median_score": 20.0,
    "min_score": 11.5,
    "max_score": 24.5,
    "max_possible_score": 25.0,
    "pass_rate_percentage": 85.7,
    "score_distribution": [
      { "bin": "0-20%", "range": "0-5", "count": 0 },
      { "bin": "21-40%", "range": "6-10", "count": 0 },
      { "bin": "41-60%", "range": "11-15", "count": 2 },
      { "bin": "61-80%", "range": "16-20", "count": 7 },
      { "bin": "81-100%", "range": "21-25", "count": 5 }
    ],
    "topic_performance": [
      { "topic": "Algorithms", "accuracy_rate_percentage": 82.5, "average_marks": 1.65 }
    ],
    "question_analytics": [
      {
        "question_id": "qst_1",
        "order": 1,
        "prompt": "Which tree structure is most commonly used for relational database disk indexes?",
        "topic": "Databases",
        "question_type": "single_mcq",
        "configured_difficulty": "medium",
        "observed_difficulty": "easy",
        "empirical_difficulty_index": 0.86,
        "total_appearances": 14,
        "skip_count": 1,
        "skip_rate_percentage": 7.1,
        "correct_count": 12,
        "accuracy_rate_percentage": 85.7,
        "average_awarded_marks": 1.71,
        "max_marks": 2.0,
        "most_common_wrong_option": "Binary Search Tree"
      }
    ]
  }
  ```

---

## 9. Bulk Data Import API (`/import`) — Secondary Feature 4.4

*Role: `examiner` | `admin`. Accepts `multipart/form-data` with a `file` field (`.csv` or `.json`) OR a raw JSON body.*

### 9.1 Supported File Formats & Template Columns

1. **Users Import (`POST /import/users`)**
   * **CSV Columns:** `email,full_name,role,password` (`role` defaults to `"candidate"`, `password` defaults to `"Candidate123!"` if omitted).
   * **JSON Format:** Array of `{"email": "...", "full_name": "...", "role": "candidate", "password": "..."}`.
2. **Questions Import (`POST /import/questions`)**
   * **CSV Columns:** `topic,difficulty,question_type,prompt,marks,negative_marks,option_1,option_2,option_3,option_4,correct_options,marking_scheme`
     * `correct_options` in CSV can be `"1"`, `"opt_1"`, `"1|2"`, or `"opt_1|opt_2"` (pipe or comma separated).
   * **JSON Format:** Array of Question objects matching `POST /questions`.

### 9.2 Response Schema (for both `/import/users` and `/import/questions`)
```json
{
  "imported_count": 18,
  "failed_count": 2,
  "errors": [
    {
      "row": 4,
      "field": "difficulty",
      "reason": "Invalid difficulty 'extreme'. Allowed values: easy, medium, hard.",
      "message": "Invalid difficulty 'extreme'. Allowed values: easy, medium, hard."
    },
    {
      "row": 9,
      "field": "correct_options",
      "reason": "Single MCQ question must specify a valid correct option.",
      "message": "Single MCQ question must specify a valid correct option."
    }
  ]
}
```
*(Note: Each error item includes BOTH `reason` and `message` with identical text so both Prompt 0 and Agent 3 consumers work seamlessly).*

---

## 10. Verifiable PDF Reports & Public QR Verification (Features 4.2 & 4.6)

#### `GET /reports/{attempt_id}/pdf`
Generates and returns an official `application/pdf` document (`Content-Disposition: attachment; filename="Scorecard_{attempt_id}.pdf"`).
* **Authorization:** Owning candidate (if `exam.results_published == True`), or `examiner`/`admin` anytime. (Also accepts `?token=<jwt>` query parameter so browser direct download links `<a href="...">` work easily alongside `fetch` with Bearer header).
* **PDF Contents (`reportlab`):**
  1. Institutional Header: *"OFFICIAL EXAMINATION PERFORMANCE REPORT"*
  2. Candidate Details: Full Name, Email, Attempt ID, Submission Timestamp (UTC).
  3. Exam Summary Box: Exam Title, Total Score / Max Score, Percentage, Grade Badge, Pass/Fail Status.
  4. Question-by-Question Breakdown Table: Question #, Topic, Type, Max Marks, Awarded Marks, Status.
  5. Cryptographic Verification Footer:
     * Unique Verification Code (`verification_code`, e.g., `VRF-8F92A1C4B7E2`)
     * Embedded QR Code (`qrcode`) encoding `http://localhost:3000/verify/{verification_code}`

#### `GET /verify/{verification_code}`
**Public Endpoint (No Auth Required)** — Verifies authenticity of any issued report without leaking private candidate PII (Technical Requirement Section 06 & Feature 4.6).
* **Response `200 OK`:**
  ```json
  {
    "valid": true,
    "verification_code": "VRF-8F92A1C4B7E2",
    "candidate_masked_name": "A**** S****",
    "masked_candidate_name": "A**** S****",
    "exam_title": "Database Systems Midterm",
    "total_score": 22.5,
    "max_score": 25.0,
    "percentage": 90.0,
    "grade": "A+",
    "issued_at": "2026-11-26T10:42:00Z",
    "status": "Verified Authentic Record"
  }
  ```
* **Response `404 Not Found` (if code does not exist):**
  ```json
  {
    "valid": false,
    "verification_code": "VRF-INVALID",
    "message": "Verification code not found or record does not exist."
  }
  ```
