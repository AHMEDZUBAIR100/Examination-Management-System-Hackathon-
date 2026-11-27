# Web-e-Thon Execution Playbook: Secure Examination Management System

**Repository:** `https://github.com/AHMEDZUBAIR100/Examination-Management-System-Hackathon-.git`  
**Team Size:** 2 People (Person A: Backend & Data/Security | Person B: Frontend & UX/Exam Workspace)  
**Timebox:** 8–10 Hours  
**Orchestration Tool:** Herdr (Parallel CLI Agents)  
**Tech Stack (Zero-Paid-API Constraint Compliant):**
* **Backend (`/backend`):** FastAPI (Python), SQLite (WAL mode) via SQLAlchemy, JWT Auth (`python-jose`, `passlib[bcrypt]` / `bcrypt`), `reportlab` (PDF generation), `qrcode` + `Pillow` (verifiable QR reports).
* **Frontend (`/frontend`):** Next.js (App Router, TypeScript), Tailwind CSS, Lucide Icons, `recharts` (analytics), `localStorage` / `IndexedDB` (offline queue, customizable workspace preferences & digital scratchpad).

---

## 1. Strategic Problem Breakdown (Maximizing the 100-Mark Rubric)

To hit every requirement in the 7-page PDF without running out of time, all 38 requirements are grouped into **four execution waves** across strict folder boundaries:

| Rubric Category | Marks | How We Nail It |
| :--- | :--- | :--- |
| **Core Functionality** (Sec 03) | 30 | **3.1** RBAC (`admin`, `examiner`, `candidate`) enforced server-side, **3.2** Exam Lifecycle (`draft` → `published` → `ongoing` → `completed`), **3.3** Question Bank (`single_mcq`, `multi_select`, `written` + randomized questions/options + frozen snapshots), **3.4** Candidate Enrollment & Window Enforcement, **3.5** Auto-saving Exam Interface with Refresh Recovery & Server-Authoritative Timer, **3.6** Live Monitoring + Broadcast Announcements + Non-Conclusive Incident Logs, **3.7** Auto + Manual Grading with Max-Marks Validation, **3.8** Controlled Result Publishing & Summaries. |
| **UI/UX & Product Design** (Sec 08) | 20 | Crisp institutional design (slate/indigo `#1E3A8A`/emerald palette—avoiding generic AI purple gradients), distinct role dashboards, high-contrast accessible exam workspace with question status palette (`Answered`, `Unanswered`, `Marked for Review`, `Answered & Marked`). |
| **Technical Quality** (Sec 06) | 20 | Server-side clock enforcement (immune to client device clock tampering), immutable attempt snapshots (`AttemptQuestionSnapshot` freezes question & marking scheme at exam start), idempotent answer auto-save (`POST /attempts/{id}/sync`), strict backend RBAC guards. |
| **Secondary Features** (Sec 04) | 15 | **4.1** Network-aware offline sync queue & status badge, **4.2** Downloadable PDF scorecards, **4.3** Examiner Sandbox mode (`is_sandbox=True` excluded from real stats), **4.4** CSV/JSON bulk import with row-level error reporting, **4.5** Question difficulty/skip/wrong-option analytics, **4.6** SHA-256 + QR public verification (`/verify/{code}` without PII leak), **4.7** Workspace theme/font/layout persistence, **4.8** Built-in Digital Scratchpad (Canvas + rough notes). |
| **Open Innovation** (Sec 05) | 15 | **5.2 Stratified Difficulty Balancing** (randomized exams draw equal difficulty weights across `(difficulty, topic)` strata so every student gets a mathematically fair paper) + **5.3 Failure-Resilient Sync & Grace-Token Reconnection** (offline answers queue locally and auto-flush on reconnect; verified disconnect events log server-side without granting clock exploits). |

---

## 2. Folder Ownership & Conflict-Free Boundaries

* **Person A owns `/backend` ONLY.** (Database models, FastAPI endpoints, grading engine, CSV/JSON parser, PDF/QR generator, seed script, E2E test script).
* **Person B owns `/frontend` ONLY.** (Next.js pages, role layouts, Exam Workspace, offline sync engine, scratchpad, charts, public verification page).
* **Shared Root Files (Locked in Hour 0):** `SPEC.md` and `README.md`. Neither person modifies the other's directory.

---

## 3. Step-by-Step GitHub Branching Workflow

### Step 0: Initialize Repo & `dev` Branch (Person A — Completed)
```bash
git remote add origin https://github.com/AHMEDZUBAIR100/Examination-Management-System-Hackathon-.git
git push -u origin main
git push -u origin dev
```

### Step 1: Create Isolated Feature Branches (Both — Minute 0:30)
* **Person A runs:**
  ```bash
  git checkout dev && git pull origin dev
  git checkout -b feat/backend-core
  git push -u origin feat/backend-core
  ```
* **Person B runs:**
  ```bash
  git clone https://github.com/AHMEDZUBAIR100/Examination-Management-System-Hackathon-.git
  cd Examination-Management-System-Hackathon-
  git checkout dev && git pull origin dev
  git checkout -b feat/frontend-core
  git push -u origin feat/frontend-core
  ```

### Step 2: Commit & Push After Each Herdr Agent Wave
```bash
git status                  # Verify ONLY your folder (/backend OR /frontend) is modified
git add .
git commit -m "feat: <describe completed module>"
git push -u origin <your-branch-name>
```

### Step 3: Integration Checkpoint 1 (Hour 3:30) & Checkpoint 2 (Hour 6:30)
1. On GitHub, open a **Pull Request**: `base: dev` ← `compare: feat/backend-core` and merge it.
2. Open a second **Pull Request**: `base: dev` ← `compare: feat/frontend-core` and merge it.
3. Both team members sync `dev` and cut a fresh branch for Wave 2:
   ```bash
   git checkout dev
   git pull origin dev
   git checkout -b feat/wave2-backend   # (Person B uses feat/wave2-frontend)
   ```

### Step 4: Final Freeze & Promote to `main` (Hour 7:15)
1. Merge final Wave 2 PRs into `dev` and run full end-to-end tests (`python backend/test_e2e.py`).
2. Open a Pull Request on GitHub: `base: main` ← `compare: dev` and merge.
3. Pull `main` on the demo machine (`git checkout main && git pull origin main`). **Do not push any commits after the hackathon deadline.**

---

## 4. Herdr Agent Prompts & Expected Outcomes

> **Note:** `SPEC.md` (v2.0.0) is already generated and locked in the root directory. Both Person A and Person B can immediately start **Phase 1** below!

---

### PHASE 0: Contract Lock (`SPEC.md` — Already Completed in Root)

#### Prompt 0: System Architect (`SPEC.md` Generator)
```text
You are the Lead Systems Architect for a 10-hour hackathon project: "Secure Examination Management System".
Create or update `SPEC.md` in the project root. Do NOT create application code yet.

Define the complete API contract, SQLAlchemy database schema (10 tables), pre-seeded demo credentials, CSV bulk import column headers, and JSON request/response payloads covering:
1. Roles: `admin`, `examiner`, `candidate` with JWT Bearer auth (`POST /auth/login`, `GET /auth/me`, `/admin/users`, `GET /candidates`).
2. Question Bank (`/questions` full CRUD): supports `single_mcq`, `multi_select`, `written`, `topic`, `difficulty` (`easy`, `medium`, `hard`), `marks`, `negative_marks`, `marking_scheme` (`exact` | `partial`), `options` (list of `{id, text}`), and `correct_option_ids` (never returned to candidates during exams).
3. Exams (`/exams` full CRUD + `POST /exams/{id}/enroll`, `POST /exams/{id}/publish`, `POST /exams/{id}/status`): `title`, `instructions`, `start_time`, `end_time`, `duration_minutes`, `status` (`draft`, `published`, `ongoing`, `completed`), `results_published`, `randomize_questions`, `randomize_options`, `balanced_difficulty` (Innovation 5.2), `difficulty_distribution`, `question_ids`, `enrolled_candidate_ids`.
4. Attempts (`/attempts`):
   - `POST /exams/{id}/start?sandbox=false` & `GET /attempts/{id}`: Creates/returns an immutable attempt snapshot (`AttemptQuestionSnapshot` freezes assigned questions, shuffled option order, and marking scheme), enforces availability window & enrollment, returns `attempt_id`, `server_now`, `expires_at`, `remaining_seconds`, sanitized `questions`, `saved_answers`, and `active_announcements`.
   - `POST /attempts/{id}/sync`: Batch idempotent answer upsert (`{client_timestamp, answers: [{question_id, selected_option_ids, written_text, is_marked_for_review}], incident_events: [{type, event_type, timestamp, details}]}`). Rejects/auto-finalizes answers past `expires_at + 10s` network grace buffer.
   - `POST /attempts/{id}/submit`: Finalizes attempt, auto-grades objective questions (`single_mcq` and exact/partial `multi_select`), generates SHA-256 `verification_code`, sets status to `submitted` or `graded`.
5. Live Monitoring (`GET /exams/{id}/monitor`, `GET /exams/{id}/announcements`, `POST /exams/{id}/announcements`): Active attempts progress, heartbeat status (`online` vs `interrupted`), non-conclusive incident logs, and examiner broadcast messages.
6. Grading & Results (`GET /exams/{id}/submissions`, `POST /attempts/{id}/grade`, `POST /exams/{id}/publish-results`, `GET /attempts/{id}/result`, `GET /exams/{id}/analytics`, `GET /reports/{attempt_id}/pdf`, `GET /verify/{verification_code}`).
7. Bulk Import (`POST /import/users`, `POST /import/questions`) accepting CSV/JSON and returning `{imported_count, failed_count, errors: [{row, field, reason, message}]}`.
```

---

### PHASE 1: Parallel Core MVP (Hours 0:30 – 3:30)

#### Person A — Backend Agent 1: Database, Auth, Users, Question Bank & Exam Core
*Run in `/backend` on branch `feat/backend-core`.*
```text
Read `SPEC.md` (v2.0.0) in the root directory thoroughly. You own ONLY the `/backend` directory. Do NOT touch `/frontend`.

Build the FastAPI + SQLAlchemy (SQLite with WAL mode `PRAGMA journal_mode=WAL;` and `check_same_thread=False`) foundation in `/backend`:
1. Set up clean project structure:
   - `/backend/requirements.txt` (`fastapi`, `uvicorn[standard]`, `sqlalchemy`, `pydantic`, `python-jose[cryptography]`, `passlib[bcrypt]`, `bcrypt`, `python-multipart`, `reportlab`, `qrcode`, `pillow`, `httpx`, `pytest`)
   - `/backend/database.py`, `/backend/models.py` (implement all 10 tables defined in `SPEC.md` Section 2: `User`, `Question`, `Exam`, `ExamQuestion`, `ExamEnrollment`, `Attempt`, `AttemptQuestionSnapshot`, `AttemptAnswer`, `IncidentEvent`, `Announcement`), `/backend/schemas.py`, `/backend/auth.py`
   - `/backend/routers/auth.py`, `/backend/routers/admin.py`, `/backend/routers/questions.py`, `/backend/routers/exams.py`
   - `/backend/main.py`
2. Implement JWT authentication (`POST /auth/login` accepting both JSON `{"email", "password"}` and OAuth2 form data, plus `GET /auth/me`) and strict backend RBAC dependencies (`get_current_user`, `require_admin`, `require_examiner_or_admin`, `require_candidate`). Never rely on frontend hiding for security.
3. Implement `/admin/users` CRUD (`GET`, `POST`, `PATCH`, `PUT`, `DELETE`) + `GET /candidates` (accessible to examiners and admins for enrolling candidates).
4. Implement `/questions` full CRUD (`GET /questions`, `GET /questions/{id}`, `POST /questions`, `PUT /questions/{id}`, `PATCH /questions/{id}`, `DELETE /questions/{id}`) supporting `topic`, `difficulty` (`easy`, `medium`, `hard`), `question_type` (`single_mcq`, `multi_select`, `written`), `marks`, `negative_marks`, `marking_scheme` (`exact`, `partial`), `options`, and `correct_option_ids`. Strip `correct_option_ids` from any candidate-accessible schema during active exams.
5. Implement `/exams` full CRUD (`GET /exams`, `GET /exams/{id}`, `POST /exams`, `PUT /exams/{id}`, `PATCH /exams/{id}`, `DELETE /exams/{id}`), candidate enrollment (`POST /exams/{id}/enroll`), and lifecycle transitions (`POST /exams/{id}/publish` and `POST /exams/{id}/status` for `draft` -> `published` -> `ongoing` -> `completed`) with validation (cannot publish an exam with 0 questions or `start_time >= end_time`). For candidates calling `GET /exams`, compute `availability_status` (`available_now`, `upcoming`, `completed`), `my_attempt_id`, `my_attempt_status`, and `my_score`.
6. Mount all routers at root (`/auth`, `/admin`, `/candidates`, `/questions`, `/exams`) AND also mount an `/api/v1` prefix alias in `main.py` as specified in `SPEC.md` Section 0. Configure CORS for `http://localhost:3000`, `http://127.0.0.1:3000`, and `*`, and include `GET /health`.

Verify the server starts cleanly with `uvicorn main:app --reload` and all routes work properly.
```

---

#### Person A — Backend Agent 2: Attempt Engine, Stratified Randomization & Grading Engine
*Run in `/backend` right after Backend Agent 1 creates `models.py` (or concurrently following `SPEC.md` Section 2).*
```text
Read `SPEC.md` (v2.0.0) and `/backend/models.py`. You own `/backend/routers/attempts.py`, `/backend/routers/grading.py`, and `/backend/services/exam_engine.py`, and registering them in `/backend/main.py`. Do NOT touch `/frontend`.

Implement the examination delivery, fairness innovation, and grading engine according to `SPEC.md` Sections 6 & 8:
1. **Stratified Difficulty Balancing (Innovation 5.2):** When `POST /exams/{id}/start` is called and `balanced_difficulty` is enabled, group the exam's question pool by `(difficulty, topic)` strata (respecting `difficulty_distribution` quotas if set, or stratifying evenly across `easy`, `medium`, `hard` and topics) so every candidate gets an identical difficulty weight distribution while randomizing specific questions and option order (`randomize_options`).
2. **Immutable Attempt Snapshot & Server Clock:** At attempt start (`POST /exams/{id}/start?sandbox=false`), freeze the exact assigned questions, shuffled options, and marking rules inside `AttemptQuestionSnapshot`. Calculate `server_now` and `expires_at = min(started_at + duration_minutes, exam.end_time)` on the server. Also implement `GET /attempts/{id}` returning the exact same `AttemptWorkspaceResponse` payload so browser refreshes on `/exam/[attemptId]` restore progress and remaining server time seamlessly.
3. **Sandbox Support (Feature 4.3):** If `sandbox=true` (examiner/admin role only), set `is_sandbox=True` and bypass enrollment/schedule window checks. Sandbox attempts must be excluded from all class analytics, monitoring counts, and result lists.
4. **Idempotent Sync & Failure Resilience (Innovation 5.3):** `POST /attempts/{id}/sync` upserts `AttemptAnswer` rows safely on repeated retries, records `incident_events` (accepting either `type` or `event_type`), updates `last_sync_at`, and enforces `server_now <= expires_at + 10s`. If accessed after `expires_at + 10s`, auto-finalize and auto-grade the attempt. Return `server_now`, `expires_at`, `remaining_seconds`, `saved_answers`, and `active_announcements`.
5. **Auto & Manual Grading Engine (Core 3.7 & 3.8):**
   - `POST /attempts/{id}/submit`: Finalizes the attempt, auto-grades `single_mcq` and `multi_select` (supporting both `exact` and `partial` marking schemes and `negative_marks`), generates the SHA-256 `verification_code` (`VRF-...`), and sets status to `graded` (if no written questions) or `submitted` (if written questions exist).
   - `GET /exams/{id}/submissions`: Returns all non-sandbox attempts with full question-by-question responses for the examiner grading studio.
   - `POST /attempts/{id}/grade`: Allows examiners to manually score written responses with strict bounds validation (`0 <= awarded_marks <= snapshot.marks`), updates `manual_score` and `total_score`, and marks attempt `graded`.
   - `POST /exams/{id}/publish-results`: Sets `exam.results_published = True` and `exam.status = "completed"`.
   - `GET /attempts/{id}/result`: Returns the detailed candidate scorecard and question breakdown (enforcing that candidates can only view their own attempt after `results_published == True`).

Register `attempts` and `grading` routers in `/backend/main.py` (both at root and `/api/v1`).
```

---

#### Person B — Frontend Agent 1: App Shell, Auth, Admin & Examiner Dashboards
*Run in `/frontend` on branch `feat/frontend-core`.*
```text
Read `SPEC.md` (v2.0.0) in the root directory thoroughly. You own ONLY the `/frontend` directory. Do NOT touch `/backend`.

Repository: https://github.com/AHMEDZUBAIR100/Examination-Management-System-Hackathon-.git
Branch: feat/frontend-core

Initialize a Next.js (App Router, TypeScript, Tailwind CSS, Lucide Icons) app in `/frontend` with a clean, authoritative academic design (slate/white surfaces, deep indigo primary `#1E3A8A`, emerald/amber/rose semantic badges—no generic AI purple gradients):
1. Build a typed API client (`src/lib/api.ts`) matching `SPEC.md` (`http://localhost:8000`) with automatic JWT attachment (`Authorization: Bearer <token>`), 401 redirect handling, and a seamless `USE_MOCK_DATA` fallback (using realistic mock data matching `SPEC.md`) so every screen works immediately even when backend is offline.
2. Build `/login` with email/password form AND quick one-click demo credential autofill buttons matching `SPEC.md` Section 1.1 (`admin@exam.edu` / `Admin123!`, `examiner@exam.edu` / `Examiner123!`, `candidate@exam.edu` / `Candidate123!`).
3. Build **Admin Portal (`/admin`)**: User table (`GET /admin/users`), create user modal (`POST /admin/users`), role switcher (`admin`, `examiner`, `candidate`), and active status toggle (`PATCH /admin/users/{id}`).
4. Build **Examiner Portal (`/examiner`)**:
   - Dashboard listing exams by status (`draft`, `published`, `ongoing`, `completed`) with quick actions (Publish Exam, Launch Sandbox Preview `POST /exams/{id}/start?sandbox=true` -> redirects to `/exam/[attemptId]`, Monitor Live, Grade Submissions, Analytics).
   - **Question Bank (`/examiner/questions`)**: Filter by topic/difficulty/type, create/edit modal (`POST /questions`, `PUT /questions/{id}`, `DELETE /questions/{id}`) supporting `single_mcq`, `multi_select` (`exact` vs `partial` marking scheme), and `written` questions.
   - **Exam Builder (`/examiner/exams/new` & `/examiner/exams/[id]/edit`)**: Configure title, instructions, schedule (`start_time`, `end_time`), `duration_minutes`, `randomize_questions`, `randomize_options`, **Stratified Difficulty Balancing (`balanced_difficulty`)** toggle + optional difficulty distribution quota, select questions from the bank, and enroll candidates (`GET /candidates`, `POST /exams/{id}/enroll`).

Ensure responsive layout, clear visual hierarchy, and zero TypeScript build errors.
```

---

#### Person B — Frontend Agent 2: Failure-Resilient Examination Workspace
*Run in `/frontend` concurrently with Frontend Agent 1.*
```text
Read `SPEC.md` (v2.0.0) in the root directory. You own ONLY `/frontend/src/app/exam/[attemptId]/*` and `/frontend/src/components/exam/*`. Do NOT touch `/backend`.

Build the high-reliability Candidate Examination Workspace fulfilling Core 3.5 and Secondary Features 4.1, 4.3, 4.7, 4.8, and Innovation 5.3:
1. **Refresh Recovery & Sandbox Banner:** On mount at `/exam/[attemptId]`, call `GET /attempts/{attemptId}` to load questions, `saved_answers`, `server_now`, `expires_at`, and `is_sandbox`. If `is_sandbox === true`, show a high-visibility top banner: *"SANDBOX PREVIEW MODE — Responses will not affect real examination statistics"* with an "Exit Sandbox" button back to `/examiner`.
2. **Server-Synced Countdown Timer:** Compute clock offset using `server_now` from `/start`, `GET /attempts/{id}`, and `/sync` responses (`remaining = expires_at - (Date.now() + serverOffset)`) so local device clock tampering cannot add extra time. Auto-submit via `POST /attempts/{id}/submit` when remaining time reaches `00:00`.
3. **Question Navigation Palette:** Grid showing question numbers color-coded by state: `Answered` (emerald), `Marked for Review` (amber), `Answered & Marked` (indigo ring), `Unanswered` (slate). Support Single MCQ (radio), Multi-Select (checkboxes), and Written response (rich textarea with word/character counter).
4. **Network-Aware Offline Queue (Feature 4.1 & Innovation 5.3):** Monitor `navigator.onLine` + periodic/on-change sync status badge (`Synced ✓`, `Saving...`, `Offline — Queued Locally (N changes)`). Persist unsynced answers in `localStorage` keyed by `attemptId` and automatically flush to `POST /attempts/{id}/sync` when connectivity returns, logging an `offline_reconnect` incident event.
5. **Customizable Workspace (Feature 4.7):** Top toolbar allowing candidates to switch font size (`Normal`, `Large`, `Extra Large`), color theme (`Institutional Light`, `Warm Sepia`, `High-Contrast Dark`), and layout mode (`Split View` vs `Focused Single-Column`), persisted in `localStorage`.
6. **Digital Scratchpad (Feature 4.8):** Collapsible slide-over drawer inside the exam workspace with BOTH a freehand HTML5 Canvas drawing pad (pen colors, stroke width, eraser, clear canvas) AND a rough-notes text scratchpad, auto-saved in `localStorage` per attempt.
7. **Live Announcements Banner & Integrity Listener:** Display incoming examiner `active_announcements` from `/sync` responses in a dismissible toast/banner, and log `visibilitychange` (`tab_hidden`) / `window_blur` / `fullscreen_exit` events into the `incident_events` array sent on `/sync`.
8. **Review & Submit Modal:** Summary table of answered vs. unanswered vs. marked-for-review questions before calling `POST /attempts/{id}/submit`.
```

---

### PHASE 2: Secondary Features, Monitoring & Seed Data (Hours 3:30 – 6:30)

*First, merge `feat/backend-core` and `feat/frontend-core` into `dev`, pull `dev`, and run these Wave 2 prompts.*

#### Person A — Backend Agent 3: Monitoring, Bulk CSV/JSON Import, Analytics, Verifiable PDFs & Seed Script
*Run in `/backend` on branch `feat/wave2-backend`.*
```text
Read `SPEC.md` (v2.0.0) and existing `/backend` files. You own `/backend/routers/monitoring.py`, `/backend/routers/reports.py`, `/backend/routers/imports.py`, and `/backend/seed.py`, plus registering the routers in `/backend/main.py`. Do NOT touch `/frontend`.

Implement the remaining Secondary Features (Sec 04) and realistic demo seeding according to `SPEC.md` Sections 7, 8, 9, and 10:
1. **Live Monitoring & Announcements (Core 3.6 — `routers/monitoring.py`):**
   - `GET /exams/{id}/monitor`: Returns summary counts and all non-sandbox attempts with `answered_count`, `total_questions`, `last_sync_at`, `connection_status` (`online` if synced <=25s ago, `submitted` if finalized, else `interrupted`), and non-conclusive incident flags (`recent_incidents`).
   - `GET /exams/{id}/announcements` & `POST /exams/{id}/announcements`: Allows examiners to broadcast live announcements to active candidates.
2. **Bulk Data Import (Feature 4.4 — `routers/imports.py`):**
   - `POST /import/users` and `POST /import/questions`: Accept `.csv` or `.json` file uploads (`multipart/form-data` or JSON array) matching the exact CSV column headers in `SPEC.md` Section 9.1. Validate every row (duplicate emails, invalid difficulty/question_type, missing correct options), insert valid rows, and return `{imported_count, failed_count, errors: [{row, field, reason, message}]}`.
3. **Question & Exam Analytics (Feature 4.5 — in `routers/reports.py` or `routers/grading.py`):**
   - `GET /exams/{id}/analytics`: Compute `total_submissions`, `average_score`, `median_score`, `min_score`, `max_score`, `pass_rate_percentage`, `score_distribution` histogram, `topic_performance`, and `question_analytics` (`skip_rate_percentage`, `accuracy_rate_percentage`, `empirical_difficulty_index`, `observed_difficulty`, `most_common_wrong_option`) strictly excluding `is_sandbox=True` attempts.
4. **Verifiable PDF Scorecard & Public Verification (Features 4.2 & 4.6 — `routers/reports.py`):**
   - `GET /reports/{attempt_id}/pdf`: Generate a crisp institutional PDF report (`reportlab`) with candidate info, exam title, score summary, question-by-question breakdown table, SHA-256 `verification_code`, and embedded QR code (`qrcode`) pointing to `http://localhost:3000/verify/{verification_code}`. Enforce RBAC (owning candidate after `results_published == True`, or examiner/admin; support both Bearer header and `?token=` query param).
   - `GET /verify/{verification_code}`: Public endpoint returning `{valid: true, verification_code, candidate_masked_name, masked_candidate_name, exam_title, total_score, max_score, percentage, grade, issued_at, status}` without exposing private PII.
5. **Comprehensive Seed Script (`/backend/seed.py`):**
   - Create an idempotent runnable script `python seed.py` (and optionally call it on startup if DB is empty) that populates the exact locked demo credentials from `SPEC.md` Section 1.1 (`admin@exam.edu`, `examiner@exam.edu`, `examiner2@exam.edu`, `candidate@exam.edu`, `candidate2@exam.edu`..`candidate15@exam.edu`), 25 categorized questions across `easy`/`medium`/`hard` and 3 types (`single_mcq`, `multi_select`, `written`), 1 Completed Exam with 12 graded attempts & published results (ready for PDF download, QR verify & Analytics charts), 1 Ongoing Exam with all candidates enrolled and 2 active attempts (ready for Live Monitoring & Candidate Offline Demo), and 1 Draft Exam.

Register all routers in `/backend/main.py` (both at root and `/api/v1`) and run `python seed.py` to verify.
```

---

#### Person B — Frontend Agent 3: Live Monitoring Room, Grading Studio, Analytics, Bulk Import & Verification Page
*Run in `/frontend` on branch `feat/wave2-frontend`.*
```text
Read `SPEC.md` (v2.0.0) and existing `/frontend` files. You own `/frontend/src/app/examiner/exams/[id]/*`, `/frontend/src/app/examiner/import/*`, `/frontend/src/app/candidate/*`, and `/frontend/src/app/verify/*`. Do NOT touch `/backend`.

Wire the frontend to the live backend API (`http://localhost:8000` with fallback if needed) and build the remaining screens according to `SPEC.md` Sections 7–10:
1. **Examiner Live Monitoring Console (`/examiner/exams/[id]/monitor`):**
   - Real-time polling (every 5s) of `GET /exams/{id}/monitor` displaying summary cards, active candidates table, progress bars (`answered_count / total_questions`), connection health badges (`Online`, `Interrupted`, `Submitted`), and an expandable incident event drawer explicitly labeled: *"Review Indicators Only — Not Conclusive Evidence of Misconduct"* (per PDF Section 3.6).
   - Live Announcement broadcaster (`POST /exams/{id}/announcements`) + feed of sent announcements.
2. **Examiner Grading & Results Studio (`/examiner/exams/[id]/grade`):**
   - Fetch `GET /exams/{id}/submissions`. Show candidate attempts list on the left and full question-by-question response viewer on the right.
   - Display auto-graded objective scores and provide manual score inputs + feedback box for `written` responses with strict validation (`0 <= awarded_marks <= marks`), saving via `POST /attempts/{id}/grade`.
   - Include a "Publish Official Results" button (`POST /exams/{id}/publish-results`) with confirmation summary.
3. **Examiner Question Analytics & Bulk Import (`/examiner/exams/[id]/analytics` & `/examiner/import`):**
   - Charts (`recharts`) fed by `GET /exams/{id}/analytics` showing Score Distribution Histogram, Topic Accuracy, and a Per-Question Performance Table highlighting Skip Rate %, Accuracy %, Configured vs. Observed Difficulty, and Most Common Wrong Option.
   - Drag-and-drop CSV/JSON upload page (`POST /import/users` and `POST /import/questions`) with one-click "Download Sample Users CSV" and "Download Sample Questions CSV" buttons matching `SPEC.md` Section 9.1 headers, plus a clear row-by-row validation error table (`row`, `field`, `message`).
4. **Candidate Dashboard & Official Scorecard (`/candidate` & `/candidate/results/[attemptId]`):**
   - Candidate portal (`GET /exams`) with tabs/sections for `Available Now`, `Upcoming`, and `Completed` exams, instructions preview, and "Start / Resume Examination" button (`POST /exams/{id}/start`).
   - Result scorecard view (`GET /attempts/{attemptId}/result`) displaying score summary, percentage, grade badge, question-by-question breakdown with examiner feedback, "Download Official PDF Report" button (`GET /reports/{attemptId}/pdf`), and copyable Verification Code linking to `/verify/[code]`.
5. **Public Certificate Verification Page (`/verify/[code]` & `/verify`):**
   - Clean public lookup page (`GET /verify/{code}`) verifying authenticity of any issued PDF report via QR link or manual code input, showing masked candidate name (`A**** S****`), exam title, score, timestamp, and an official green cryptographic verification seal.
```

---

### PHASE 3: End-to-End Integration, QA & Submission Prep (Hours 6:30 – 8:00)

#### Joint Agent Prompt: End-to-End Smoke Test & `README.md` Generator
*Run once both Wave 2 branches are merged into `dev`.*
```text
Inspect the entire repository (`/backend`, `/frontend`, and `SPEC.md`).
1. Write an automated Python integration test script `/backend/test_e2e.py` using `fastapi.testclient` (or `httpx`) that verifies the full 38-requirement lifecycle end-to-end:
   - Login as Admin (`admin@exam.edu`), Examiner (`examiner@exam.edu`), and Candidate (`candidate@exam.edu`)
   - Bulk import questions via CSV (`POST /import/questions`), including verifying row-level error reporting on an invalid row
   - Create & publish an exam with `balanced_difficulty=True` (Innovation 5.2) and enroll candidates
   - Run an Examiner Sandbox attempt (`POST /exams/{id}/start?sandbox=true`) and confirm it is excluded from `GET /exams/{id}/monitor` and `GET /exams/{id}/analytics`
   - Start a real Candidate attempt, verify `correct_option_ids` is stripped from the payload, simulate an offline batch sync (`POST /attempts/{id}/sync`) with an `offline_reconnect` incident, and submit (`POST /attempts/{id}/submit`)
   - Verify Candidate A cannot access Candidate B's attempt (`403 Forbidden`) and cannot view results before publication (`403 Forbidden`)
   - Manually grade a written question (`POST /attempts/{id}/grade`), validate out-of-bounds marks rejection (`400`/`422`), and publish results (`POST /exams/{id}/publish-results`)
   - Download the PDF report (`GET /reports/{attempt_id}/pdf` -> verify `%PDF` header) and verify its `verification_code` on the public endpoint (`GET /verify/{code}` -> `valid: true` with masked candidate name).
2. Generate a crisp, judge-ready `README.md` in the root directory fulfilling PDF Section 07:
   - Project overview & system architecture diagram
   - Step-by-step setup & run commands for `/backend` and `/frontend`
   - Table of pre-seeded test credentials for `Admin`, `Examiner`, and `Candidate`
   - Detailed explanation of design decisions & trade-offs for **Open Innovation Challenge 5.2 (Stratified Difficulty Balancing)** and **Challenge 5.3 (Failure-Resilient Offline Sync & Server-Authoritative Clock)**
   - Complete checklist mapping all Core Requirements (3.1–3.8) and all 8 Secondary Features (4.1–4.8).

Run `pytest backend/test_e2e.py` (or `python backend/test_e2e.py`) and fix any failing assertions.
```

---

## 5. 15-Minute Live Demo Script (How to Present to Judges)

1. **0:00 – 2:00 (Architecture & Innovation Pitch):** Show `README.md` briefly—highlight zero paid API dependencies, server-authoritative clock, **Stratified Difficulty Balancing (5.2)**, and **Failure-Resilient Offline Sync (5.3)**.
2. **2:00 – 5:00 (Admin & Examiner Flow):** Log in as Examiner (`examiner@exam.edu`) → show Bulk CSV Question Import (including intentional bad row error handling) → show Exam Creation with **Balanced Difficulty** → launch **Sandbox Preview** to prove zero pollution of real stats.
3. **5:00 – 9:30 (Candidate Exam & Offline Failure Demo):** Log in as Candidate (`candidate@exam.edu`) → customize workspace theme/font → open **Digital Scratchpad** (draw & take notes) → answer 2 questions → **turn off Wi-Fi / DevTools Offline mode** → answer 2 more questions (show `"Offline — Queued Locally"` badge) → restore network and show automatic sync flush.
4. **9:30 – 12:30 (Live Monitoring, Grading & Analytics):** Switch to Examiner Monitor tab → show live progress, non-conclusive disconnect indicator, and send a live broadcast announcement → submit exam → manually grade written response in Grading Studio → publish results → show **Question Analytics** charts.
5. **12:30 – 15:00 (Verifiable PDF & Security Proof):** Download Candidate PDF report → open the QR verification URL `/verify/{code}` in an incognito window to prove tamper-evident verification without leaking PII.
