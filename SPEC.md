# Secure Examination Management System - Specification Contract (SPEC.md)

**Version:** 1.0.0 (Locked at Hour 0:00)  
**Authors:** Person A (Backend/Security) & Person B (Frontend/UX)  
**Base URL:** `http://localhost:8000/api/v1`  
**Frontend Origin:** `http://localhost:3000`

---

## 1. Authentication & Role-Based Access Control (RBAC)

All secured endpoints require the header:  
`Authorization: Bearer <access_token>`

### 1.1 Roles
* `admin`: User administration, role changes, system health, audit logs.
* `examiner`: Exam creation, question management, live proctoring/monitoring, manual grading, result publication.
* `candidate`: Access enrolled exams, start attempt, submit answers, view own published results.

### 1.2 Auth Endpoints

#### `POST /auth/login`
Authenticates a user and issues a signed JWT.
* **Request:**
  ```json
  {
    "email": "examiner@exam.edu",
    "password": "Password123!"
  }
  ```
* **Response `200 OK`:**
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1Ni...",
    "token_type": "bearer",
    "user": {
      "id": "usr_01H...",
      "email": "examiner@exam.edu",
      "full_name": "Dr. Sarah Connor",
      "role": "examiner",
      "is_active": true
    }
  }
  ```
* **Error `401 Unauthorized`:** `{"detail": "Invalid credentials or account inactive"}`

#### `GET /auth/me`
Retrieves current authenticated profile.
* **Response `200 OK`:**
  ```json
  {
    "id": "usr_01H...",
    "email": "candidate1@student.edu",
    "full_name": "Alice Smith",
    "role": "candidate",
    "is_active": true
  }
  ```

---

## 2. Administrator API (`/admin`)

*Strictly requires `admin` role.*

#### `GET /admin/users`
List users with optional filtering.
* **Query Params:** `role` (optional: `admin` | `examiner` | `candidate`), `skip` (default 0), `limit` (default 50)
* **Response `200 OK`:**
  ```json
  [
    {
      "id": "usr_01H...",
      "email": "student1@exam.edu",
      "full_name": "John Doe",
      "role": "candidate",
      "is_active": true,
      "created_at": "2026-11-27T10:00:00Z"
    }
  ]
  ```

#### `POST /admin/users`
Create user account.
* **Request:**
  ```json
  {
    "email": "examiner2@exam.edu",
    "full_name": "Prof. Charles Xavier",
    "role": "examiner",
    "password": "InitialPassword123!",
    "is_active": true
  }
  ```
* **Response `201 Created`:** User object (without password hash).

#### `PATCH /admin/users/{id}`
Update role or activation status.
* **Request:**
  ```json
  {
    "role": "examiner",
    "is_active": false
  }
  ```
* **Response `200 OK`:** Updated user object.

---

## 3. Question Bank API (`/questions`)

*Read/Write restricted to `examiner` and `admin`.*

### Question Data Model
* `question_type`: `"single_mcq"` | `"multi_select"` | `"written"`
* `difficulty`: `"easy"` | `"medium"` | `"hard"`
* `options`: List of `{ "id": string, "text": string }` (empty for `"written"`)
* `correct_option_ids`: List of option IDs that are correct (stripped from candidate payloads)
* `marking_scheme`: `"exact"` | `"partial"` (applies to `multi_select`)

#### `GET /questions`
* **Query Params:** `topic` (string), `difficulty` (`easy`|`medium`|`hard`), `question_type`, `skip`, `limit`
* **Response `200 OK`:**
  ```json
  [
    {
      "id": "qst_01H...",
      "topic": "Algorithms",
      "difficulty": "medium",
      "question_type": "single_mcq",
      "prompt": "What is the amortized time complexity of inserting into a dynamic array?",
      "options": [
        { "id": "opt_1", "text": "O(1)" },
        { "id": "opt_2", "text": "O(N)" },
        { "id": "opt_3", "text": "O(log N)" },
        { "id": "opt_4", "text": "O(N^2)" }
      ],
      "correct_option_ids": ["opt_1"],
      "marks": 2.0,
      "negative_marks": 0.5,
      "marking_scheme": "exact",
      "created_at": "2026-11-27T10:00:00Z"
    }
  ]
  ```

#### `POST /questions`
Create a question.
* **Request:** Same payload structure as item in `GET /questions`.
* **Response `201 Created`:** Created question object.

---

## 4. Exam Management API (`/exams`)

### Exam Lifecycle States
`"draft"` → `"published"` → `"ongoing"` → `"completed"`

#### `GET /exams`
* **Examiner/Admin:** Returns all exams created by or accessible to examiner.
* **Candidate:** Returns exams where candidate is enrolled with status (`available_now`, `upcoming`, `completed`).
* **Response `200 OK`:**
  ```json
  [
    {
      "id": "exm_01H...",
      "title": "Computer Science Midterm Fall 2026",
      "instructions": "No calculators allowed. Offline sync active.",
      "start_time": "2026-11-27T12:00:00Z",
      "end_time": "2026-11-27T15:00:00Z",
      "duration_minutes": 60,
      "total_marks": 50.0,
      "status": "published",
      "randomize_questions": true,
      "randomize_options": true,
      "balanced_difficulty": true,
      "question_count": 25,
      "enrolled_candidate_count": 45,
      "created_by": "usr_01H..."
    }
  ]
  ```

#### `POST /exams` (Examiner/Admin)
* **Request:**
  ```json
  {
    "title": "Data Structures & Algorithms Final",
    "instructions": "All scratch work must be performed on the digital scratchpad.",
    "start_time": "2026-11-27T13:00:00Z",
    "end_time": "2026-11-27T16:00:00Z",
    "duration_minutes": 90,
    "randomize_questions": true,
    "randomize_options": true,
    "balanced_difficulty": true,
    "question_ids": ["qst_1", "qst_2", "qst_3"]
  }
  ```
* **Response `201 Created`:** Exam object.

#### `POST /exams/{id}/enroll` (Examiner/Admin)
Enroll candidates by user IDs or email list.
* **Request:** `{"candidate_ids": ["usr_1", "usr_2"]}`
* **Response `200 OK`:** `{"enrolled_count": 2}`

#### `POST /exams/{id}/publish` (Examiner/Admin)
Transitions state from `draft` to `published`. Validates:
- At least 1 question assigned.
- Valid start/end time window (`start_time < end_time`).

---

## 5. Candidate Examination & Attempt Engine (`/attempts`)

### 5.1 Immutable Snapshot & Server Clock

#### `POST /exams/{id}/start`
Initiates or resumes an attempt.
* **Query Params:** `sandbox` (boolean, default `false`). If `true`, requires `examiner` role.
* **Validation:**
  - Candidate is enrolled (or examiner if `sandbox=true`).
  - Current server time is within `start_time` and `end_time` (bypassed for sandbox).
  - One real attempt per candidate per exam. If an ongoing attempt exists, returns existing attempt.
* **Server Time Enforcement:**
  - `server_now`: Exact UTC timestamp from server.
  - `expires_at`: `min(started_at + duration_minutes, exam.end_time)`.
* **Response `200 OK` (Candidate View - Stripped Answers):**
  ```json
  {
    "attempt_id": "att_01H...",
    "exam_id": "exm_01H...",
    "is_sandbox": false,
    "status": "in_progress",
    "server_now": "2026-11-27T12:05:00Z",
    "started_at": "2026-11-27T12:05:00Z",
    "expires_at": "2026-11-27T13:05:00Z",
    "duration_minutes": 60,
    "questions": [
      {
        "snapshot_id": "snp_1",
        "question_id": "qst_1",
        "order": 1,
        "topic": "Algorithms",
        "question_type": "single_mcq",
        "prompt": "What is the amortized complexity?",
        "options": [
          { "id": "opt_2", "text": "O(N)" },
          { "id": "opt_1", "text": "O(1)" }
        ],
        "marks": 2.0,
        "negative_marks": 0.5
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
    ]
  }
  ```

### 5.2 Failure-Resilient Batch Sync & Heartbeat

#### `POST /attempts/{id}/sync`
Idempotent batch update for answers and audit incidents. Candidates can safely retry this request indefinitely.
* **Network Grace Period:** Answers accepted if `server_now <= expires_at + 10s`. If past buffer, attempt is auto-finalized.
* **Request:**
  ```json
  {
    "client_timestamp": "2026-11-27T12:15:30Z",
    "answers": [
      {
        "question_id": "qst_1",
        "selected_option_ids": ["opt_1"],
        "written_text": null,
        "is_marked_for_review": false
      }
    ],
    "incident_events": [
      {
        "event_type": "tab_hidden",
        "timestamp": "2026-11-27T12:14:00Z",
        "details": "Visibility hidden for 4 seconds"
      },
      {
        "event_type": "offline_reconnect",
        "timestamp": "2026-11-27T12:15:28Z",
        "details": "Flushed 3 queued answers after network reconnection"
      }
    ]
  }
  ```
* **Response `200 OK`:**
  ```json
  {
    "status": "in_progress",
    "server_now": "2026-11-27T12:15:31Z",
    "expires_at": "2026-11-27T13:05:00Z",
    "synced_count": 1,
    "active_announcements": [
      {
        "id": "anc_1",
        "message": "Notice: Question 3 typo corrected in prompt.",
        "created_at": "2026-11-27T12:10:00Z"
      }
    ]
  }
  ```

#### `POST /attempts/{id}/submit`
Candidate manually submits exam.
* **Response `200 OK`:**
  ```json
  {
    "attempt_id": "att_01H...",
    "status": "submitted",
    "submitted_at": "2026-11-27T12:45:00Z",
    "message": "Attempt submitted successfully."
  }
  ```

---

## 6. Live Monitoring & Announcements (`/exams/{id}/monitor`)

*Examiner/Admin only.*

#### `GET /exams/{id}/monitor`
Returns active candidates, progress metrics, and health flags.
* **Response `200 OK`:**
  ```json
  {
    "exam_id": "exm_01H...",
    "server_now": "2026-11-27T12:20:00Z",
    "candidates": [
      {
        "candidate_id": "usr_01H...",
        "candidate_name": "Alice Smith",
        "attempt_id": "att_01H...",
        "status": "in_progress",
        "answered_count": 18,
        "total_questions": 25,
        "last_sync_at": "2026-11-27T12:19:48Z",
        "connection_status": "online",
        "incident_flags_count": 1,
        "recent_incidents": [
          {
            "event_type": "offline_reconnect",
            "timestamp": "2026-11-27T12:15:28Z",
            "details": "Review Indicator: Network gap detected and recovered"
          }
        ]
      }
    ]
  }
  ```

#### `POST /exams/{id}/announcements`
Examiner broadcasts message to active exam participants.
* **Request:** `{"message": "15 minutes remaining. Please verify your scratchpad work."}`
* **Response `201 Created`:** Announcement object.

---

## 7. Grading & Results (`/grading` & `/exams/{id}/analytics`)

#### `GET /exams/{id}/submissions` (Examiner)
Returns list of submitted attempts with auto-graded scores and written response review status.

#### `POST /attempts/{id}/grade` (Examiner)
Manually award marks for written questions.
* **Request:**
  ```json
  {
    "grades": [
      {
        "question_id": "qst_written_1",
        "awarded_marks": 4.5,
        "feedback": "Clear explanation of Dijkstra invariant."
      }
    ]
  }
  ```
* **Validation:** `0 <= awarded_marks <= question.marks`.
* **Response `200 OK`:** Updated attempt score and status (`graded`).

#### `POST /exams/{id}/publish-results` (Examiner)
Releases results to candidates. Marks exam as completed.

#### `GET /exams/{id}/analytics` (Examiner)
Aggregates actual candidate performance (strictly excludes `is_sandbox=True`).
* **Response `200 OK`:**
  ```json
  {
    "total_submissions": 42,
    "average_score": 38.4,
    "min_score": 14.0,
    "max_score": 49.0,
    "score_distribution": [
      { "bin": "0-10", "count": 0 },
      { "bin": "11-20", "count": 2 },
      { "bin": "21-30", "count": 8 },
      { "bin": "31-40", "count": 20 },
      { "bin": "41-50", "count": 12 }
    ],
    "question_analytics": [
      {
        "question_id": "qst_1",
        "prompt": "What is the amortized complexity?",
        "skip_rate_percentage": 4.7,
        "accuracy_rate_percentage": 85.2,
        "observed_difficulty": "easy"
      }
    ]
  }
  ```

---

## 8. Bulk Import API (`/import`)

*Examiner/Admin only.*

#### `POST /import/users` & `POST /import/questions`
Accepts `multipart/form-data` with `.csv` or `.json` file.
* **Response `200 OK`:**
  ```json
  {
    "imported_count": 24,
    "failed_count": 1,
    "errors": [
      {
        "row": 14,
        "field": "correct_option_ids",
        "message": "Correct option ID 'opt_X' not present in options list"
      }
    ]
  }
  ```

---

## 9. Verifiable PDF Reports & Public Verification

#### `GET /reports/{attempt_id}/pdf`
Downloads cryptographic PDF report.
* **Access Control:** Candidate can download only their own attempt after results are published. Examiner/Admin can download any.
* **Contents:** Candidate name, exam title, sectional marks, total score, timestamp, SHA-256 verification hash, and embedded QR code pointing to `/verify/{verification_code}`.

#### `GET /verify/{verification_code}`
Public endpoint (No authentication required).
* **Response `200 OK`:**
  ```json
  {
    "valid": true,
    "masked_candidate_name": "A**** S****",
    "exam_title": "Computer Science Midterm Fall 2026",
    "issued_at": "2026-11-27T14:00:00Z",
    "total_score": 44.5,
    "max_score": 50.0,
    "status": "Official Verifiable Result"
  }
  ```
* **Error `404 Not Found`:** `{"valid": false, "message": "Verification code not found or invalid."}`

---

## 10. Open Innovation Specifications

### 10.1 Stratified Difficulty Balancing (Challenge 5.2)
* When an exam with `balanced_difficulty: true` is started via `POST /exams/{id}/start`, the backend pools questions by topic and difficulty (`easy`, `medium`, `hard`).
* Each candidate receives an equal quota per stratum (e.g. 3 Easy, 4 Medium, 2 Hard per topic), but the actual questions chosen within each stratum and their sequence are randomized.
* Guarantee: Every candidate faces an identical difficulty weight vector while questions are randomized.

### 10.2 Failure-Resilient Sync & Server Clock (Challenge 5.3)
* The candidate's client maintains an offline queue in `localStorage` or `IndexedDB`.
* Whenever connectivity is interrupted, answers continue to queue locally.
* On reconnection, `POST /attempts/{id}/sync` executes an idempotent upsert.
* Server clock difference (`server_now - client_timestamp`) is computed on `/start` and updated on each heartbeat. Even if a candidate adjusts their local device clock, the server clock calculation dictates `remaining_seconds = expires_at - server_now`.
* All network drops and reconnections are logged in `incident_events` for audit review without terminating valid attempts.
