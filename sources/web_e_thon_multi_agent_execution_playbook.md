# Web-e-Thon 8-Hour Execution Playbook: Secure Examination Management System

**Team Size:** 2 People (Person A: Backend & Data/Security | Person B: Frontend & UX/Exam Workspace)  
**Timebox:** 8 Hours  
**Orchestration Tool:** Herdr (Parallel CLI Agents)  
**Tech Stack (Zero-Paid-API Constraint Compliant):**
* **Backend (`/backend`):** FastAPI (Python), SQLite/PostgreSQL via SQLAlchemy, JWT Auth (`python-jose`, `passlib`), `reportlab` or `weasyprint` (PDF generation), `qrcode` (verifiable reports).
* **Frontend (`/frontend`):** Next.js (App Router, TypeScript), Tailwind CSS, Lucide Icons, `recharts` (analytics), `browser-idb` / `localStorage` (offline queue & scratchpad).

---

## 1. Strategic Problem Breakdown (Maximizing the 100-Mark Rubric)

To hit every requirement in the 7-page PDF without running out of time, all 38 requirements are grouped into **four execution waves** across strict folder boundaries:

| Rubric Category | Marks | How We Nail It |
| :--- | :--- | :--- |
| **Core Functionality** (Sec 03) | 30 | RBAC (`Admin`, `Examiner`, `Candidate`), Exam Lifecycle (`draft` → `published` → `ongoing` → `completed`), Question Bank (Single MCQ, Multi-Select, Written), Server-authoritative timer, Live Monitoring + Broadcast Announcements, Auto + Manual Grading, Controlled Result Publishing. |
| **UI/UX & Product Design** (Sec 08) | 20 | Crisp institutional design (slate/indigo/emerald palette—avoid generic AI purple gradients), distinct role dashboards, high-contrast accessible exam workspace with question status palette (`Answered`, `Unanswered`, `Marked for Review`). |
| **Technical Quality** (Sec 06) | 20 | Server-side clock enforcement (immune to client clock tampering), immutable attempt snapshots (question & marking scheme frozen at exam start), idempotent answer auto-save, backend RBAC guards. |
| **Secondary Features** (Sec 04) | 15 | **4.1** Network-aware offline sync queue, **4.2** PDF scorecards, **4.3** Examiner Sandbox mode (`is_sandbox=True`), **4.4** CSV/JSON bulk import with row-level error reporting, **4.5** Question difficulty/skip analytics, **4.6** SHA-256 + QR verification endpoint (`/verify/{hash}`), **4.7** Workspace theme/font/layout persistence, **4.8** Built-in Digital Scratchpad. |
| **Open Innovation** (Sec 05) | 15 | **5.2 Stratified Difficulty Balancing** (randomized exams draw equal difficulty weights per topic so every student gets a mathematically fair paper) + **5.3 Failure-Resilient Sync & Grace-Token Reconnection** (offline answers queue locally in IndexedDB/localStorage and auto-flush on reconnect; verified disconnect events log server-side without granting clock exploits). |

---

## 2. Folder Ownership & Conflict-Free Boundaries

* **Person A owns `/backend` ONLY.** (Database models, FastAPI endpoints, grading engine, CSV parser, PDF/QR generator, seed script).
* **Person B owns `/frontend` ONLY.** (Next.js pages, role layouts, Exam Workspace, offline sync engine, scratchpad, charts, public verification page).
* **Shared Root Files (Locked in Hour 0):** `SPEC.md` and `README.md`. Neither person modifies the other's directory.

---

## 3. Step-by-Step GitHub Branching Workflow

### Step 0: Initialize Repo & `dev` Branch (Person A — Minute 0:00)
```bash
mkdir secure-exam-system && cd secure-exam-system
mkdir backend frontend
# Place SPEC.md in the root directory (generated in Phase 1 below)
git init
git add .
git commit -m "chore: initial repo structure and locked SPEC.md"
git branch -M main
git remote add origin https://github.com/AHMEDZUBAIR100/Examination-Management-System-Hackathon-.git
git push -u origin main

# Create integration branch
git checkout -b dev
git push -u origin dev
```

### Step 1: Create Isolated Feature Branches (Both — Minute 0:30)
* **Person A runs:**
  ```bash
  git checkout dev && git pull origin dev
  git checkout -b feat/backend-core
  ```
* **Person B runs:**
  ```bash
  git checkout dev && git pull origin dev
  git checkout -b feat/frontend-core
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
   git checkout -b feat/wave2-secondary-innovation
   ```

### Step 4: Final Freeze & Promote to `main` (Hour 7:15)
1. Merge final Wave 2 PRs into `dev` and run full end-to-end tests on one machine.
2. Open a Pull Request on GitHub: `base: main` ← `compare: dev` and merge.
3. Pull `main` on the demo machine (`git checkout main && git pull origin main`). **Do not push any commits after the hackathon deadline.**

---

## 4. Herdr Agent Prompts & Expected Outcomes

Run **Prompt 0** first to generate `SPEC.md` so both people's agents share identical JSON payloads and endpoint routes.

---

### PHASE 0: Contract Lock (Run Once at 0:00 — Person A)

#### Prompt 0: System Architect (`SPEC.md` Generator)
```text
You are the Lead Systems Architect for a 10-hour hackathon project: "Secure Examination Management System".
Create a single file named `SPEC.md` in the project root. Do NOT create application code yet.

Define the complete API contract, database schema, and JSON request/response payloads covering:
1. Roles: `admin`, `examiner`, `candidate` with JWT Bearer auth (`/auth/login`, `/auth/me`, `/admin/users`).
2. Question Bank (`/questions`): supports `single_mcq`, `multi_select`, `written`, `topic`, `difficulty` (`easy`, `medium`, `hard`), `marks`, `negative_marks`, `options` (list of `{id, text}`), and `correct_option_ids` (never returned to candidates).
3. Exams (`/exams`): `title`, `instructions`, `start_time`, `end_time`, `duration_minutes`, `status` (`draft`, `published`, `ongoing`, `completed`), `randomize_questions`, `randomize_options`, `balanced_difficulty` (Innovation 5.2), `enrolled_candidate_ids`.
4. Attempts (`/attempts`):
   - `POST /exams/{id}/start?sandbox=false`: Creates an immutable attempt snapshot (freezes assigned questions, option order, and marking scheme), enforces availability window & enrollment, returns `attempt_id`, `server_now`, `expires_at` (server-enforced), and sanitized questions (no answers).
   - `POST /attempts/{id}/sync`: Batch idempotent answer upsert (`{answers: [{question_id, selected_option_ids, written_text, client_timestamp}], incident_events: [{type, timestamp, details}]}`). Rejects answers past `expires_at + 10s` network grace buffer.
   - `POST /attempts/{id}/submit`: Finalizes attempt, auto-grades objective questions (`single_mcq` and partial/exact `multi_select`), sets status to `submitted` or `graded`.
5. Live Monitoring (`/exams/{id}/monitor` & `/exams/{id}/announcements`): Active attempts progress, heartbeat status, incident logs, and examiner broadcast messages.
6. Grading & Results (`/attempts/{id}/grade`, `/exams/{id}/publish-results`, `/exams/{id}/analytics`, `/reports/{attempt_id}/pdf`, `/verify/{verification_code}`).
7. Bulk Import (`/import/users`, `/import/questions`) accepting CSV/JSON and returning `{imported_count, errors: [{row, reason}]}`.

Ensure every endpoint path, HTTP method, query param, and JSON field name is explicitly typed so `/backend` and `/frontend` can be built in parallel with zero mismatches.
```
* **What happens with this:** Herdr writes `SPEC.md` in ~60 seconds. Commit and push this to `main` and `dev` immediately so Person B pulls it before launching their frontend agents.

---

### PHASE 1: Parallel Core MVP (Hours 0:30 – 3:30)

#### Person A — Backend Agent 1: Database, Auth & Exam/Question Core
*Run in `/backend` on branch `feat/backend-core`.*
```text
Read `SPEC.md` in the root directory. You own ONLY the `/backend` directory. Do NOT touch `/frontend`.

Build the FastAPI + SQLAlchemy (SQLite with WAL mode enabled for concurrency) foundation in `/backend`:
1. Set up clean project structure: `main.py`, `database.py`, `models.py`, `schemas.py`, `auth.py`, `routers/admin.py`, `routers/questions.py`, `routers/exams.py`.
2. Implement JWT authentication and strict backend RBAC dependencies (`require_admin`, `require_examiner`, `require_candidate`). Never rely on frontend hiding for security.
3. Implement `/admin/users` CRUD + role assignment + user activation toggle.
4. Implement `/questions` CRUD with `topic`, `difficulty` (`easy`, `medium`, `hard`), `question_type` (`single_mcq`, `multi_select`, `written`), `marks`, `negative_marks`, `options`, and `correct_option_ids`. Strip `correct_option_ids` from any candidate-accessible schema.
5. Implement `/exams` CRUD, candidate enrollment (`POST /exams/{id}/enroll`), and lifecycle transitions (`draft` -> `published` -> `ongoing` -> `completed`) with validation (e.g., cannot publish an exam with 0 questions or invalid time windows).
6. Configure CORS for `http://localhost:3000` and include a `/health` endpoint.

Verify the server starts cleanly with `uvicorn main:app --reload` and all routes appear properly in `/docs`.
```
* **What happens with this:** Creates your database layer, role-based security, question bank, and exam management APIs inside `/backend`.

---

#### Person A — Backend Agent 2: Attempt Engine, Stratified Randomization & Auto-Grading
*Run in `/backend` concurrently with Backend Agent 1 (or right after `models.py` is created).*
```text
Read `SPEC.md` and `/backend/models.py`. You own ONLY `/backend/routers/attempts.py`, `/backend/routers/grading.py`, and `/backend/services/exam_engine.py`.

Implement the core examination delivery, fairness innovation, and grading engine:
1. **Stratified Difficulty Balancing (Innovation 5.2):** When `POST /exams/{id}/start` is called and `balanced_difficulty` is enabled, select questions so every candidate gets an identical distribution of `easy`, `medium`, and `hard` questions across topics while still randomizing the specific questions and option order.
2. **Immutable Attempt Snapshot & Server Clock:** Freeze the exact assigned questions, shuffled option order, and marking rules inside `AttemptQuestionSnapshot` at attempt start. Calculate `expires_at = min(started_at + duration_minutes, exam.end_time)` on the server.
3. **Sandbox Support (Feature 4.3):** If `sandbox=true` (examiner role only), mark `is_sandbox=True`. Sandbox attempts must be excluded from all class analytics, monitoring counts, and result publications.
4. **Idempotent Sync & Failure Resilience (Innovation 5.3):** `POST /attempts/{id}/sync` upserts answers safely on repeated retries, records `incident_events` (tab switch, offline gap, reconnect) as non-conclusive audit logs, and enforces `server_now <= expires_at + 10s`. Auto-finalize expired attempts on access.
5. **Grading Engine:** Auto-grade `single_mcq` and `multi_select` (award proportional marks or strict exact match per question config, respecting `negative_marks`). Provide `POST /attempts/{id}/grade` for examiners to score `written` questions with validation (`0 <= awarded_marks <= max_marks`) and `POST /exams/{id}/publish-results` to release results.

Register the new routers in `/backend/main.py`.
```
* **What happens with this:** Builds the server-authoritative exam engine, stratified randomization (Innovation 5.2), offline sync ingestion (Innovation 5.3), sandbox flag, and grading pipeline.

---

#### Person B — Frontend Agent 1: App Shell, Auth, Admin & Examiner Dashboards
*Run in `/frontend` on branch `feat/frontend-core`.*
```text
Read `SPEC.md` in the root directory. You own ONLY the `/frontend` directory. Do NOT touch `/backend`.

Initialize a Next.js (App Router, TypeScript, Tailwind CSS) app in `/frontend` with a clean, authoritative academic design (slate/white surfaces, deep indigo primary `#1E3A8A`, emerald/amber/rose semantic badges—no generic AI gradients):
1. Build a typed API client (`src/lib/api.ts`) matching `SPEC.md` with automatic JWT attachment, token refresh/logout on 401, and a toggleable `USE_MOCK_DATA` fallback so all screens render immediately before backend merge.
2. Build `/login` with quick one-click demo credential autofill buttons for Admin, Examiner, and Candidate roles.
3. Build **Admin Portal (`/admin`)**: User table, create user modal, role switcher (`admin`, `examiner`, `candidate`), active status toggle.
4. Build **Examiner Portal (`/examiner`)**:
   - Dashboard listing exams by status (`draft`, `published`, `ongoing`, `completed`) with quick actions (Publish, Launch Sandbox Preview, Monitor Live, Grade Submissions).
   - **Question Bank (`/examiner/questions`)**: Filter by topic/difficulty/type, create/edit modal supporting Single MCQ, Multi-Select, and Written questions.
   - **Exam Builder (`/examiner/exams/new` & `[id]/edit`)**: Configure title, instructions, schedule, duration, randomization, **Stratified Difficulty Balancing** toggle, assign questions from bank, and enroll candidates.

Ensure responsive layout, clear visual hierarchy, and zero TypeScript build errors.
```
* **What happens with this:** Builds the entire frontend foundation, login flow, Admin user management, Question Bank UI, and Exam Builder UI.

---

#### Person B — Frontend Agent 2: Failure-Resilient Examination Workspace
*Run in `/frontend` concurrently with Frontend Agent 1.*
```text
Read `SPEC.md`. You own ONLY `/frontend/src/app/exam/[attemptId]/*` and `/frontend/src/components/exam/*`.

Build the high-reliability Candidate Examination Workspace fulfilling Core 3.5 and Secondary Features 4.1, 4.7, and 4.8:
1. **Server-Synced Countdown Timer:** Compute clock offset using `server_now` from `/start` and `/sync` responses so local device clock changes cannot cheat the timer. Auto-submit when remaining time hits `00:00`.
2. **Question Navigation Palette:** Grid showing question numbers color-coded by state: `Answered` (emerald), `Marked for Review` (amber), `Answered & Marked` (indigo ring), `Unanswered` (slate).
3. **Network-Aware Offline Queue (Feature 4.1 & Innovation 5.3):** Monitor `navigator.onLine` + heartbeat sync status (`Synced ✓`, `Saving...`, `Offline - Queued Locally (N changes)`). Store unsynced answers in `localStorage`/`IndexedDB` and automatically flush to `POST /attempts/{id}/sync` as soon as connectivity returns.
4. **Customizable Workspace (Feature 4.7):** Top toolbar allowing candidates to switch font size (`Normal`, `Large`, `XL`), color theme (`Light`, `Sepia`, `High-Contrast Dark`), and split/single-column layout, persisted in `localStorage`.
5. **Digital Scratchpad (Feature 4.8):** Collapsible slide-over drawer inside the exam workspace with both a freehand HTML5 Canvas drawing pad (pen, eraser, clear) and a quick rough-notes text area, auto-saved per attempt.
6. **Live Announcements Banner & Integrity Listener:** Display incoming examiner announcements in real time via polling `/sync`, and log `visibilitychange` / fullscreen exit events cleanly to the sync payload.
7. **Review & Submit Modal:** Summary table of answered vs. unanswered vs. marked questions before final submission.
```
* **What happens with this:** Delivers the highest-scoring UI component of the hackathon—an offline-resilient, customizable exam interface with a built-in scratchpad and server-synced timer.

---

### PHASE 2: Secondary Features, Monitoring & Seed Data (Hours 3:30 – 6:30)

*First, merge `feat/backend-core` and `feat/frontend-core` into `dev`, pull `dev`, and run these Wave 2 prompts.*

#### Person A — Backend Agent 3: Monitoring, Bulk CSV/JSON Import, Analytics & Verifiable PDFs
*Run in `/backend` on branch `feat/wave2-backend`.*
```text
Read `SPEC.md` and existing `/backend` files. You own ONLY `/backend/routers/monitoring.py`, `/backend/routers/reports.py`, `/backend/routers/imports.py`, and `/backend/seed.py`.

Implement the remaining Secondary Features (Sec 04) and realistic demo seeding:
1. **Live Monitoring & Announcements (Core 3.6):**
   - `GET /exams/{id}/monitor`: Returns all non-sandbox active/submitted attempts, answered count, last heartbeat timestamp, connection status (`online` if synced <20s ago else `interrupted`), and non-conclusive incident flags.
   - `POST /exams/{id}/announcements` & `GET /exams/{id}/announcements`: Allows examiner to broadcast live messages to active candidates.
2. **Bulk Data Import (Feature 4.4):**
   - `POST /import/users` and `POST /import/questions`: Accept `.csv` or `.json` file upload. Validate every row (duplicate emails, invalid difficulty/question_type, missing correct option), insert valid records, and return `{imported_count, failed_count, errors: [{row, field, message}]}`.
3. **Question & Exam Analytics (Feature 4.5):**
   - `GET /exams/{id}/analytics`: Compute score distribution histogram, average/min/max scores, and per-question metrics (skip rate, accuracy rate, empirical difficulty index) excluding `is_sandbox=True` attempts.
4. **Verifiable PDF Scorecard Generation (Features 4.2 & 4.6):**
   - `GET /reports/{attempt_id}/pdf`: Generate a clean, institutional PDF report (`reportlab`) containing candidate name, exam title, section/question score breakdown, timestamp, unique SHA-256 `verification_code`, and embedded QR code pointing to `/verify/{verification_code}`. Enforce RBAC (only the owning candidate after publication, or examiner/admin).
   - `GET /verify/{verification_code}`: Public endpoint returning `{valid: true, candidate_masked_name, exam_title, total_score, max_score, issued_at}` without exposing private PII.
5. **Comprehensive Seed Script (`seed.py`):** Create a runnable script `python seed.py` that populates: 1 Admin, 2 Examiners, 15 Candidates, 25 categorized questions across `easy`/`medium`/`hard`, 1 Completed Exam with graded attempts & analytics, 1 Ongoing Exam ready for live demo, and 1 Draft Exam.

Register all routers in `/backend/main.py`.
```
* **What happens with this:** Completes every single backend secondary feature (PDF reports, QR verification, bulk CSV/JSON import, live monitoring, question analytics) and creates a 1-command demo database seeder.

---

#### Person B — Frontend Agent 3: Live Monitoring Room, Grading Studio, Analytics & Verification Page
*Run in `/frontend` on branch `feat/wave2-frontend`.*
```text
Read `SPEC.md` and existing `/frontend` files. You own ONLY `/frontend/src/app/examiner/exams/[id]/*`, `/frontend/src/app/candidate/*`, and `/frontend/src/app/verify/*`.

Build the remaining Examiner, Candidate, and Public Verification screens wired to the live backend API (`USE_MOCK_DATA = false`):
1. **Examiner Live Monitoring Console (`/examiner/exams/[id]/monitor`):**
   - Real-time polling (every 5s) displaying active candidates, progress bars (`answered / total`), connection health badges (`Connected`, `Reconnecting`), and incident event log drawer (explicitly labeled as *"Review Indicators — Not Conclusive Misconduct"* per Section 3.6).
   - Live Announcement broadcaster box + list of sent announcements.
2. **Examiner Grading & Results Studio (`/examiner/exams/[id]/grade`):**
   - Side-by-side view of candidate attempts showing auto-graded objective scores and input boxes to manually grade written responses with max-marks validation.
   - "Publish Results" confirmation button with exam-wide summary preview.
3. **Examiner Analytics & Bulk Import (`/examiner/exams/[id]/analytics` & `/examiner/import`):**
   - Charts (`recharts`) showing score distribution and per-question accuracy/skip rates (highlighting hardest and most-skipped questions).
   - Drag-and-drop CSV/JSON upload modal with downloadable sample CSV templates and a clear row-by-row validation error table.
4. **Candidate Dashboard & Scorecard (`/candidate` & `/candidate/results/[attemptId]`):**
   - Tabs for `Available Now`, `Upcoming`, and `Completed` exams with clear status badges and a "Launch Exam" button.
   - Result breakdown view with a "Download Official PDF Report" button and copyable Verification ID.
5. **Public Certificate Verification Page (`/verify/[code]` & `/verify`):**
   - Clean public lookup page verifying authenticity of any issued PDF report via QR code link or manual code entry.
```
* **What happens with this:** Wires the entire frontend to the live backend and builds the Examiner Live Monitor, Manual Grading UI, Question Analytics charts, Bulk Import UI, Candidate Portal, and QR Verification page.

---

### PHASE 3: End-to-End Integration, QA & Submission Prep (Hours 6:30 – 8:00)

#### Joint Agent Prompt: End-to-End Smoke Test & `README.md` Generator
*Run once both Wave 2 branches are merged into `dev`.*
```text
Inspect the entire repository (`/backend` and `/frontend`).
1. Write an automated Python integration test script `/backend/test_e2e.py` using `httpx` or `fastapi.testclient` that verifies the full lifecycle end-to-end:
   - Login as Admin, Examiner, Candidate
   - Bulk import questions via CSV
   - Create & publish exam with `balanced_difficulty=True`
   - Run Examiner Sandbox attempt and confirm it does NOT pollute analytics
   - Start real Candidate attempt, simulate offline batch sync, submit, manually grade written question, publish results
   - Download PDF report and verify its `verification_code` on `/verify/{code}`
   - Confirm Candidate A cannot access Candidate B's attempt or answers (403 Forbidden).
2. Generate a crisp, judge-ready `README.md` in the root directory containing:
   - Project overview & architecture diagram (ASCII)
   - Setup & run commands for `/backend` and `/frontend`
   - Pre-seeded test credentials (`Admin`, `Examiner`, `Candidate`)
   - Detailed explanation of how we solved **Open Innovation Challenge 5.2 (Stratified Difficulty Balancing)** and **5.3 (Failure-Resilient Offline Sync & Server-Authoritative Clock)**, plus a checklist mapping all 8 Secondary Features.

Run `python backend/test_e2e.py` and fix any failing assertions.
```
* **What happens with this:** Automatically verifies all 38 requirements in one automated test run, catches any permission or serialization bugs before judges see them, and writes a complete `README.md` fulfilling Section 07 submission rules.

---

## 5. 15-Minute Live Demo Script (How to Present to Judges)

1. **0:00 – 2:00 (Architecture & Innovation Pitch):** Show `README.md` briefly—highlight zero paid API dependencies, server-authoritative clock, **Stratified Difficulty Balancing (5.2)**, and **Failure-Resilient Offline Sync (5.3)**.
2. **2:00 – 5:00 (Admin & Examiner Flow):** Log in as Examiner → show Bulk CSV Question Import (including intentional bad row error handling) → show Exam Creation with **Balanced Difficulty** → launch **Sandbox Preview** to prove zero pollution of real stats.
3. **5:00 – 9:30 (Candidate Exam & Offline Failure Demo):** Log in as Candidate → customize workspace theme/font → open **Digital Scratchpad** → answer 2 questions → **turn off Wi-Fi / DevTools Offline mode** → answer 2 more questions (show `"Offline - Queued Locally"` badge) → restore network and show automatic sync flush.
4. **9:30 – 12:30 (Live Monitoring, Grading & Analytics):** Switch to Examiner Monitor tab → show live progress, non-conclusive disconnect indicator, and send a live broadcast announcement → submit exam → manually grade written response → publish results → show **Question Analytics** chart.
5. **12:30 – 15:00 (Verifiable PDF & Security Proof):** Download Candidate PDF report → open the QR verification URL `/verify/{code}` in an incognito window to prove tamper-evident verification without leaking PII.