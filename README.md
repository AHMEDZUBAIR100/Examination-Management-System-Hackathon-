# ExamCore — Secure Examination Management System

A full-stack, failure-resilient online examination platform built for **Technoverse 5.0 / Web-e-Thon**. Designed with **zero paid API dependencies**, server-authoritative timing, immutable attempt snapshots, stratified difficulty balancing (**Open Innovation 5.2**), offline sync resilience (**Open Innovation 5.3**), and cryptographically verifiable PDF scorecards.

---

## 1. System Architecture

```text
┌────────────────────────────────────────────────────────────────────────────┐
│                   Next.js 16 Frontend (http://localhost:3000)              │
│  ┌──────────────┐  ┌──────────────────┐  ┌──────────────────────────────┐  │
│  │ Admin Portal │  │ Examiner Studio  │  │ Candidate Exam Workspace     │  │
│  │ • RBAC Users │  │ • Question Bank  │  │ • Server-Synced Clock Offset │  │
│  │ • Activation │  │ • Exam Builder   │  │ • LocalStorage Offline Queue │  │
│  └──────────────┘  │ • Sandbox Mode   │  │ • Digital Scratchpad Drawer  │  │
│                    │ • Live Monitor   │  │ • Theme/Font/Layout Prefs    │  │
│                    │ • Grading Studio │  └──────────────────────────────┘  │
│                    │ • Analytics/CSV  │  ┌──────────────────────────────┐  │
│                    └──────────────────┘  │ Public QR Verification Page  │  │
│                                          │ • /verify/[code] (No PII)    │  │
│                                          └──────────────────────────────┘  │
└────────────────────────────────────┬───────────────────────────────────────┘
                                     │ REST JSON API + JWT Bearer Auth
                                     ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                   FastAPI Backend (http://localhost:8000)                  │
│  • Strict Backend RBAC Guards (require_admin, require_examiner, candidate) │
│  • Stratified Difficulty Balancing Engine (Open Innovation 5.2)            │
│  • Immutable AttemptQuestionSnapshot & Server Clock (Open Innovation 5.3)  │
│  • Auto-Grading (Single MCQ + Exact/Partial Multi-Select) & Manual Studio  │
│  • ReportLab PDF Scorecard + QR Generator & SHA-256 Verification Hash      │
└────────────────────────────────────┬───────────────────────────────────────┘
                                     │ SQLAlchemy ORM (WAL Mode)
                                     ▼
┌────────────────────────────────────────────────────────────────────────────┐
│               SQLite Database (exam_system.db, PRAGMA WAL)                 │
│  Users · Questions · Exams · ExamQuestions · ExamEnrollments · Attempts ·  │
│  AttemptQuestionSnapshots · AttemptAnswers · IncidentEvents · Announcements│
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Required Dependencies

All dependencies are 100% open-source and require **zero paid APIs or external billing**:

| Layer | Package / Dependency | Purpose |
| :--- | :--- | :--- |
| **Backend (`/requirements.txt`)** | `fastapi`, `uvicorn[standard]`, `pydantic` | High-performance REST API & schema validation |
| **Database** | `sqlalchemy` (SQLite with `PRAGMA journal_mode=WAL`) | Concurrent relational persistence & immutable snapshots |
| **Security & Auth** | `pyjwt`, `bcrypt`, `python-multipart` | Signed JWT Bearer tokens, password hashing & file uploads |
| **PDF & QR Verification** | `reportlab`, `qrcode`, `pillow` | Official PDF scorecards & embedded verification QR codes |
| **Testing** | `pytest`, `httpx` | Automated unit, integration & E2E smoke test suites |
| **Frontend (`frontend/package.json`)** | `next` (16.4), `react` (19), `tailwindcss` (v4), `lucide-react`, `recharts` | Role portals, offline-resilient workspace & analytics charts |

---

## 3. Quick Setup & Run Instructions

### Prerequisites
* **Python 3.10+**
* **Node.js 18+** & **npm**

### Step 1: Start the Backend (`http://localhost:8000`)
```bash
cd backend
python3 -m venv venv
source venv/bin/activate          # On Windows: venv\Scripts\activate
pip install -r ../requirements.txt

# Seed the database with demo accounts, 25 questions, and 3 exams
python seed.py

# Launch FastAPI server (auto-creates tables & seeds if empty)
ENVIRONMENT=development uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
* **Swagger API Documentation:** `http://localhost:8000/docs`
* **Health Check:** `http://localhost:8000/health`

### Step 2: Start the Frontend (`http://localhost:3000`)
Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open **`http://localhost:3000/login`** in your browser.

---

## 4. Pre-Seeded Test Credentials (Each Role)

All accounts are automatically seeded by `python backend/seed.py` and available via **One-Click Demo Login buttons** on `/login`:

| Role | Email | Password | Name & Pre-Seeded State |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@exam.edu` | `Admin123!` | **System Administrator** — Full user & role governance (`/admin`) |
| **Examiner 1** | `examiner@exam.edu` | `Examiner123!` | **Dr. Sarah Connor** — Owns Completed, Ongoing & Draft demo exams (`/examiner`) |
| **Examiner 2** | `examiner2@exam.edu` | `Examiner123!` | **Prof. Alan Turing** — Secondary examiner account |
| **Candidate (Primary)** | `candidate@exam.edu` | `Candidate123!` | **Alice Smith** — Enrolled in Ongoing Exam + Graded in Completed Exam (`/candidate`) |
| **Candidates 2–15** | `candidate2@exam.edu` .. `candidate15@exam.edu` | `Candidate123!` | **14 Cohort Candidates** — Populated with graded attempts & live progress |

---

## 5. Open Innovation Challenges Implemented (Section 05)

### 5.1 Challenge 5.2: Fairness of Randomized Examinations — *Stratified Difficulty Balancing*
* **Problem:** Purely random question selection from a bank often produces unfair examination papers where one candidate draws mostly hard questions while another draws mostly easy questions, or topics are skewed.
* **Our Implementation (`backend/services/exam_engine.py` & `frontend/src/components/examiner/ExamForm.tsx`):**
  1. When `balanced_difficulty=True` on an examination, questions are partitioned into strata by `(difficulty, topic)` across `easy`, `medium`, and `hard` tiers.
  2. When drawing questions (either via explicit `difficulty_distribution` quotas such as `{"easy": 3, "medium": 3, "hard": 2}` configured in the Exam Builder or across the assigned pool), the engine samples round-robin across topics within each difficulty tier.
  3. Question sequence within each stratum and option choices (`randomize_options=True`) are shuffled independently per candidate and frozen into `AttemptQuestionSnapshot`.
* **Design Decisions & Trade-offs:** We traded unconstrained random sampling for *stratified random sampling*. While this requires questions in the bank to carry difficulty and topic metadata, it mathematically guarantees that **every candidate faces an identical difficulty curve and total mark ceiling** while still receiving a unique paper.

### 5.2 Challenge 5.3: Failure-Resilient Examinations — *Offline Sync Queue & Server-Authoritative Clock*
* **Problem:** Internet outages, Wi-Fi drops, or browser refreshes during online examinations cause lost work, while pausing timers on disconnect or trusting client device clocks allows candidates to gain unfair extra time.
* **Our Implementation (`frontend/src/app/exam/[attemptId]/page.tsx` & `backend/routers/attempts.py`):**
  1. **Server-Authoritative Clock Offset:** Every `/start`, `GET /attempts/{id}`, and `/sync` response returns `server_now` and `expires_at = min(started_at + duration_minutes, exam.end_time)`. The client computes `serverOffset = server_now - Date.now()`, rendering local device clock tampering completely ineffective.
  2. **LocalStorage Offline Queue & Auto-Flush:** Every answer change is immediately persisted to `localStorage` (`examcore_offline_queue_{attemptId}`). If connectivity drops (or the candidate/judge toggles **"Sim Offline"** in the workspace header), the badge switches to `Offline — Queued (N)` and the candidate continues working uninterrupted.
  3. **Idempotent Batch Reconnection & Grace Window:** As soon as connectivity returns, the client flushes all queued answers to `POST /attempts/{id}/sync` along with a non-conclusive `offline_reconnect` audit indicator. The server accepts late-arriving packets within a strict `+10s` network grace buffer past `expires_at` and auto-finalizes expired attempts.
* **Design Decisions & Trade-offs:** Instead of pausing the countdown timer during a disconnect (which creates an obvious "pull-the-plug" exploit for extra thinking time), the server clock remains strict and authoritative while the examination workspace becomes 100% offline-functional, queuing answers locally and logging the network gap transparently for human review in the Examiner Monitor.

---

## 6. Core & Secondary Requirements Coverage Checklist

### Core Functional Requirements (Section 03)
- [x] **3.1 Authentication & Authorization:** JWT Bearer authentication + strict backend RBAC dependencies (`require_admin`, `require_examiner`, `require_candidate`) and exam ownership checks.
- [x] **3.2 Examination Management:** Full lifecycle (`draft` → `published` → `ongoing` → `completed`) with schedule validation and question assignment.
- [x] **3.3 Question Management:** Question bank with topics, difficulty tiers (`easy`, `medium`, `hard`), `single_mcq`, `multi_select` (`exact` & `partial` credit), and `written` questions, plus immutable `AttemptQuestionSnapshot` freezing at attempt start.
- [x] **3.4 Candidate Management:** Bulk/selective enrollment, availability window enforcement, and categorized Candidate Portal (`Available Now`, `Upcoming`, `Completed`).
- [x] **3.5 Examination Interface:** Server-synced countdown timer, color-coded question navigation palette (`Answered`, `Marked for Review`, `Answered & Marked`, `Unanswered`), auto-save, and full state recovery on browser refresh.
- [x] **3.6 Examination Monitoring:** Live 5-second polling monitor (`/examiner/exams/[id]/monitor`), connection health badges (`Online`, `Interrupted`, `Submitted`), live announcement broadcaster, and non-conclusive review indicators.
- [x] **3.7 Evaluation & Grading:** Instant objective auto-grading (including negative marks and partial/exact multi-select rules) + Manual Grading Studio (`/examiner/exams/[id]/grade`) with strict `0 <= awarded_marks <= max_marks` validation.
- [x] **3.8 Results & Analytics:** Controlled result publication (`POST /exams/{id}/publish-results`); candidates can only access their own scorecard after publication.

### All 8 Secondary Features (Section 04)
- [x] **4.1 Network-Aware Interface:** Real-time connectivity detection (`Synced`, `Saving...`, `Offline — Queued (N)`) plus an interactive **"Sim Offline"** demo toggle in the exam header.
- [x] **4.2 PDF Report Generation:** Institutional PDF scorecard (`GET /reports/{attempt_id}/pdf`) generated with `reportlab`.
- [x] **4.3 Examination Sandbox:** One-click **Sandbox Preview** (`POST /exams/{id}/start?sandbox=true`) allowing examiners to test exams as candidates while strictly excluding sandbox attempts from monitoring, submissions, and analytics.
- [x] **4.4 Bulk Data Import:** CSV/JSON/PDF import (`/examiner/import`) for both questions and users with downloadable sample CSV templates and row-level validation error tables.
- [x] **4.5 Question Analytics:** Score distribution histograms, topic accuracy charts, empirical vs. configured difficulty comparison, skip rates, and most common wrong option analysis (`/examiner/exams/[id]/analytics`).
- [x] **4.6 Verifiable Reports:** Unique SHA-256 verification code (`VRF-...`) and embedded QR code on every PDF report pointing to the public verification portal (`/verify/[code]`) with masked candidate PII (`A**** S****`).
- [x] **4.7 Customizable Examination Workspace:** Persistent candidate controls for font size (`A`, `A+`, `A++`), color theme (`Institutional Light`, `Warm Sepia`, `High-Contrast Dark`), and layout (`Split` vs. `Focused Single-Column`).
- [x] **4.8 Digital Scratchpad:** Slide-over drawer inside the exam workspace featuring both a freehand HTML5 Canvas drawing pad (pen colors, stroke width, eraser, clear) and rough text notes, auto-saved per attempt.

---

## 7. Running Automated Verification Suites

```bash
cd backend
source venv/bin/activate

# Run the 46-test comprehensive unit & integration suite
pytest -q

# Run the Phase 3 end-to-end lifecycle smoke test
python test_e2e.py
```
