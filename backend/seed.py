import os
import sys
from datetime import datetime, timedelta, timezone

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy.orm import Session

from auth import get_password_hash
from database import Base, SessionLocal, engine
import models
import services.exam_engine as exam_engine


def _seed_users(db: Session) -> list[str]:
    demo_users = [
        {
            "id": "usr_admin_1",
            "email": "admin@exam.edu",
            "full_name": "System Administrator",
            "password": "Admin123!",
            "role": "admin",
            "is_active": True,
        },
        {
            "id": "usr_examiner_1",
            "email": "examiner@exam.edu",
            "full_name": "Dr. Sarah Connor",
            "password": "Examiner123!",
            "role": "examiner",
            "is_active": True,
        },
        {
            "id": "usr_examiner_2",
            "email": "examiner2@exam.edu",
            "full_name": "Prof. Alan Turing",
            "password": "Examiner123!",
            "role": "examiner",
            "is_active": True,
        },
        {
            "id": "usr_cand_1",
            "email": "candidate@exam.edu",
            "full_name": "Alice Smith",
            "password": "Candidate123!",
            "role": "candidate",
            "is_active": True,
        },
    ]

    for i in range(2, 16):
        demo_users.append(
            {
                "id": f"usr_cand_{i}",
                "email": f"candidate{i}@exam.edu",
                "full_name": f"Candidate {i}",
                "password": "Candidate123!",
                "role": "candidate",
                "is_active": True,
            }
        )

    cand_ids = []
    for user_data in demo_users:
        if user_data["role"] == "candidate":
            cand_ids.append(user_data["id"])
        existing = db.query(models.User).filter(models.User.email == user_data["email"]).first()
        if not existing:
            db.add(
                models.User(
                    id=user_data["id"],
                    email=user_data["email"],
                    full_name=user_data["full_name"],
                    hashed_password=get_password_hash(user_data["password"]),
                    role=user_data["role"],
                    is_active=user_data["is_active"],
                )
            )
    db.flush()
    return cand_ids


def _build_question_bank() -> list[dict]:
    return [
        # --- Databases (8 questions) ---
        {
            "id": "qst_seed_1",
            "topic": "Databases",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "Which SQL clause is used to filter aggregated groups?",
            "options": [
                {"id": "opt_1", "text": "HAVING"},
                {"id": "opt_2", "text": "WHERE"},
                {"id": "opt_3", "text": "ORDER BY"},
                {"id": "opt_4", "text": "DISTINCT"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "HAVING filters groups created by GROUP BY, whereas WHERE filters individual rows.",
        },
        {
            "id": "qst_seed_2",
            "topic": "Databases",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "Which tree structure is most commonly used for relational database disk indexes?",
            "options": [
                {"id": "opt_1", "text": "B+ Tree"},
                {"id": "opt_2", "text": "Binary Search Tree"},
                {"id": "opt_3", "text": "AVL Tree"},
                {"id": "opt_4", "text": "Trie"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "B+ Trees minimize disk I/O with high fanout and linked leaf nodes for range scans.",
        },
        {
            "id": "qst_seed_3",
            "topic": "Databases",
            "difficulty": "medium",
            "question_type": "multi_select",
            "prompt": "Which of the following are standard ACID transaction properties?",
            "options": [
                {"id": "opt_1", "text": "Atomicity"},
                {"id": "opt_2", "text": "Isolation"},
                {"id": "opt_3", "text": "Partition Tolerance"},
                {"id": "opt_4", "text": "Durability"},
            ],
            "correct_option_ids": ["opt_1", "opt_2", "opt_4"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "partial",
            "explanation": "ACID stands for Atomicity, Consistency, Isolation, Durability.",
        },
        {
            "id": "qst_seed_4",
            "topic": "Databases",
            "difficulty": "hard",
            "question_type": "single_mcq",
            "prompt": "Which transaction isolation level prevents phantom reads in standard SQL?",
            "options": [
                {"id": "opt_1", "text": "SERIALIZABLE"},
                {"id": "opt_2", "text": "READ COMMITTED"},
                {"id": "opt_3", "text": "READ UNCOMMITTED"},
                {"id": "opt_4", "text": "REPEATABLE READ (classic locking)"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "SERIALIZABLE ensures full serial execution equivalence and prevents phantom reads.",
        },
        {
            "id": "qst_seed_5",
            "topic": "Databases",
            "difficulty": "hard",
            "question_type": "written",
            "prompt": "Explain how Write-Ahead Logging (WAL) guarantees durability and atomicity during crash recovery.",
            "options": [],
            "correct_option_ids": [],
            "marks": 5.0,
            "negative_marks": 0.0,
            "marking_scheme": "exact",
            "explanation": "WAL forces log records to stable storage before dirty data pages are flushed.",
        },
        # --- Algorithms (5 questions) ---
        {
            "id": "qst_seed_6",
            "topic": "Algorithms",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "What is the worst-case time complexity of Binary Search on a sorted array of size n?",
            "options": [
                {"id": "opt_1", "text": "O(log n)"},
                {"id": "opt_2", "text": "O(n)"},
                {"id": "opt_3", "text": "O(n log n)"},
                {"id": "opt_4", "text": "O(1)"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Each comparison halves the search space.",
        },
        {
            "id": "qst_seed_7",
            "topic": "Algorithms",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "What is the amortized time complexity of appending to a dynamic array?",
            "options": [
                {"id": "opt_1", "text": "O(1)"},
                {"id": "opt_2", "text": "O(n)"},
                {"id": "opt_3", "text": "O(log n)"},
                {"id": "opt_4", "text": "O(n^2)"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Geometric resizing amortizes occasional O(n) copies across n insertions.",
        },
        {
            "id": "qst_seed_8",
            "topic": "Algorithms",
            "difficulty": "medium",
            "question_type": "multi_select",
            "prompt": "Select all sorting algorithms that are comparison-based and have O(n log n) average time complexity.",
            "options": [
                {"id": "opt_1", "text": "Merge Sort"},
                {"id": "opt_2", "text": "Quick Sort"},
                {"id": "opt_3", "text": "Counting Sort"},
                {"id": "opt_4", "text": "Heap Sort"},
            ],
            "correct_option_ids": ["opt_1", "opt_2", "opt_4"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "partial",
            "explanation": "Counting Sort is non-comparison-based; the others are O(n log n) average comparison sorts.",
        },
        {
            "id": "qst_seed_9",
            "topic": "Algorithms",
            "difficulty": "hard",
            "question_type": "single_mcq",
            "prompt": "Which graph algorithm finds shortest paths even when negative edge weights exist (without negative cycles)?",
            "options": [
                {"id": "opt_1", "text": "Bellman-Ford"},
                {"id": "opt_2", "text": "Dijkstra"},
                {"id": "opt_3", "text": "Kruskal"},
                {"id": "opt_4", "text": "Prim"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Bellman-Ford relaxes all edges V-1 times and handles negative edge weights.",
        },
        {
            "id": "qst_seed_10",
            "topic": "Algorithms",
            "difficulty": "hard",
            "question_type": "written",
            "prompt": "Compare dynamic programming and greedy algorithms, providing an example where greedy fails.",
            "options": [],
            "correct_option_ids": [],
            "marks": 5.0,
            "negative_marks": 0.0,
            "marking_scheme": "exact",
            "explanation": "0/1 Knapsack cannot be solved greedily by value/weight ratio whereas DP solves it optimally.",
        },
        # --- Operating Systems (4 questions) ---
        {
            "id": "qst_seed_11",
            "topic": "Operating Systems",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "Which data structure does a CPU scheduler typically use to track ready processes in Round-Robin?",
            "options": [
                {"id": "opt_1", "text": "FIFO Queue"},
                {"id": "opt_2", "text": "LIFO Stack"},
                {"id": "opt_3", "text": "Hash Table"},
                {"id": "opt_4", "text": "Adjacency Matrix"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Round-Robin dispatches processes from the front of a circular FIFO queue.",
        },
        {
            "id": "qst_seed_12",
            "topic": "Operating Systems",
            "difficulty": "medium",
            "question_type": "multi_select",
            "prompt": "Which of the following are Coffman conditions required for a deadlock to occur?",
            "options": [
                {"id": "opt_1", "text": "Mutual Exclusion"},
                {"id": "opt_2", "text": "Hold and Wait"},
                {"id": "opt_3", "text": "Preemption"},
                {"id": "opt_4", "text": "Circular Wait"},
            ],
            "correct_option_ids": ["opt_1", "opt_2", "opt_4"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "The fourth condition is No Preemption (not Preemption).",
        },
        {
            "id": "qst_seed_13",
            "topic": "Operating Systems",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "What hardware component caches recent virtual-to-physical page translations?",
            "options": [
                {"id": "opt_1", "text": "Translation Lookaside Buffer (TLB)"},
                {"id": "opt_2", "text": "Arithmetic Logic Unit (ALU)"},
                {"id": "opt_3", "text": "Interrupt Vector Table"},
                {"id": "opt_4", "text": "DMA Controller"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "The TLB is an associative cache inside the MMU.",
        },
        {
            "id": "qst_seed_14",
            "topic": "Operating Systems",
            "difficulty": "hard",
            "question_type": "single_mcq",
            "prompt": "Which condition directly causes thrashing in virtual memory systems?",
            "options": [
                {"id": "opt_1", "text": "Sum of active working sets exceeds available physical frames"},
                {"id": "opt_2", "text": "CPU clock frequency is lower than bus clock"},
                {"id": "opt_3", "text": "Page size is too small for kernel stack"},
                {"id": "opt_4", "text": "Too many hardware interrupts from keyboard"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "When working sets don't fit in RAM, continuous page faults degrade throughput.",
        },
        # --- Networks (4 questions) ---
        {
            "id": "qst_seed_15",
            "topic": "Networks",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "Which transport protocol provides connectionless, best-effort datagram delivery?",
            "options": [
                {"id": "opt_1", "text": "UDP"},
                {"id": "opt_2", "text": "TCP"},
                {"id": "opt_3", "text": "SCTP"},
                {"id": "opt_4", "text": "TLS"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "UDP sends datagrams without connection setup or retransmission.",
        },
        {
            "id": "qst_seed_16",
            "topic": "Networks",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "What is the correct sequence of flags in a standard TCP three-way handshake?",
            "options": [
                {"id": "opt_1", "text": "SYN -> SYN-ACK -> ACK"},
                {"id": "opt_2", "text": "ACK -> SYN -> FIN"},
                {"id": "opt_3", "text": "SYN -> ACK -> SYN-ACK"},
                {"id": "opt_4", "text": "RST -> SYN -> ACK"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Client sends SYN, server replies SYN-ACK, client confirms with ACK.",
        },
        {
            "id": "qst_seed_17",
            "topic": "Networks",
            "difficulty": "medium",
            "question_type": "multi_select",
            "prompt": "Which protocols operate primarily at the OSI Application Layer (Layer 7)?",
            "options": [
                {"id": "opt_1", "text": "HTTP"},
                {"id": "opt_2", "text": "DNS"},
                {"id": "opt_3", "text": "ARP"},
                {"id": "opt_4", "text": "SMTP"},
            ],
            "correct_option_ids": ["opt_1", "opt_2", "opt_4"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "partial",
            "explanation": "HTTP, DNS, and SMTP are application protocols; ARP maps IP to MAC at Layer 2/3.",
        },
        {
            "id": "qst_seed_18",
            "topic": "Networks",
            "difficulty": "hard",
            "question_type": "written",
            "prompt": "Explain how TCP congestion control (AIMD) reacts to packet loss detected via triple duplicate ACKs vs. RTO timeout.",
            "options": [],
            "correct_option_ids": [],
            "marks": 5.0,
            "negative_marks": 0.0,
            "marking_scheme": "exact",
            "explanation": "Triple dup ACKs trigger fast recovery (halving cwnd), while RTO resets cwnd to 1 MSS.",
        },
        # --- Security (3 questions) ---
        {
            "id": "qst_seed_19",
            "topic": "Security",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "Why should passwords be stored with salted adaptive hashes (like bcrypt) instead of plain SHA-256?",
            "options": [
                {"id": "opt_1", "text": "Salts defeat rainbow tables and work factors slow down brute-force attacks"},
                {"id": "opt_2", "text": "SHA-256 cannot hash strings longer than 16 bytes"},
                {"id": "opt_3", "text": "Bcrypt allows decrypting the original password for recovery"},
                {"id": "opt_4", "text": "SHA-256 produces identical hashes for every input"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Salting prevents precomputed rainbow table lookups and cost parameters slow GPU cracking.",
        },
        {
            "id": "qst_seed_20",
            "topic": "Security",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "Which vulnerability occurs when untrusted user input is concatenated directly into a SQL statement?",
            "options": [
                {"id": "opt_1", "text": "SQL Injection"},
                {"id": "opt_2", "text": "Cross-Site Request Forgery"},
                {"id": "opt_3", "text": "Clickjacking"},
                {"id": "opt_4", "text": "DNS Cache Poisoning"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Parameterized queries separate SQL syntax from user data.",
        },
        {
            "id": "qst_seed_21",
            "topic": "Security",
            "difficulty": "hard",
            "question_type": "multi_select",
            "prompt": "Which mechanisms help protect JWT authentication in web applications?",
            "options": [
                {"id": "opt_1", "text": "Using a strong 256-bit secret key"},
                {"id": "opt_2", "text": "Validating token expiration (exp) claims server-side"},
                {"id": "opt_3", "text": "Storing sensitive passwords inside the JWT payload"},
                {"id": "opt_4", "text": "Enforcing algorithm verification on decode"},
            ],
            "correct_option_ids": ["opt_1", "opt_2", "opt_4"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "partial",
            "explanation": "JWT payloads are base64url encoded (readable), so secrets/passwords must never go in payloads.",
        },
        # --- Distributed Systems (4 questions) ---
        {
            "id": "qst_seed_22",
            "topic": "Distributed Systems",
            "difficulty": "easy",
            "question_type": "single_mcq",
            "prompt": "According to the CAP theorem, during a network partition a distributed data store must choose between:",
            "options": [
                {"id": "opt_1", "text": "Consistency and Availability"},
                {"id": "opt_2", "text": "Durability and Atomicity"},
                {"id": "opt_3", "text": "Throughput and Bandwidth"},
                {"id": "opt_4", "text": "Encryption and Compression"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "CAP theorem states that under Partition (P), a system chooses Consistency (C) or Availability (A).",
        },
        {
            "id": "qst_seed_23",
            "topic": "Distributed Systems",
            "difficulty": "medium",
            "question_type": "single_mcq",
            "prompt": "In a Raft cluster of 5 nodes, what is the minimum quorum size required to elect a leader?",
            "options": [
                {"id": "opt_1", "text": "3 nodes"},
                {"id": "opt_2", "text": "2 nodes"},
                {"id": "opt_3", "text": "4 nodes"},
                {"id": "opt_4", "text": "5 nodes"},
            ],
            "correct_option_ids": ["opt_1"],
            "marks": 2.0,
            "negative_marks": 0.5,
            "marking_scheme": "exact",
            "explanation": "Strict majority quorum is floor(N/2) + 1 = 3 for 5 nodes.",
        },
        {
            "id": "qst_seed_24",
            "topic": "Distributed Systems",
            "difficulty": "hard",
            "question_type": "multi_select",
            "prompt": "Which guarantees are provided by Lamport logical clocks?",
            "options": [
                {"id": "opt_1", "text": "If event A happens-before B, then C(A) < C(B)"},
                {"id": "opt_2", "text": "Captures causal ordering across processes"},
                {"id": "opt_3", "text": "If C(A) < C(B), then A necessarily caused B"},
                {"id": "opt_4", "text": "Eliminates clock skew from physical wall clocks"},
            ],
            "correct_option_ids": ["opt_1", "opt_2"],
            "marks": 3.0,
            "negative_marks": 0.5,
            "marking_scheme": "partial",
            "explanation": "Lamport clocks satisfy the clock condition (A -> B => C(A) < C(B)), not the converse.",
        },
        {
            "id": "qst_seed_25",
            "topic": "Distributed Systems",
            "difficulty": "hard",
            "question_type": "written",
            "prompt": "Explain how Raft prevents split-brain during network partitions.",
            "options": [],
            "correct_option_ids": [],
            "marks": 5.0,
            "negative_marks": 0.0,
            "marking_scheme": "exact",
            "explanation": "Quorum intersection ensures at most one partition can hold a majority of votes in a given term.",
        },
    ]


def _seed_questions(db: Session) -> dict[str, models.Question]:
    q_map: dict[str, models.Question] = {}
    for qd in _build_question_bank():
        existing = db.query(models.Question).filter(models.Question.id == qd["id"]).first()
        if existing:
            q_map[existing.id] = existing
        else:
            q = models.Question(
                id=qd["id"],
                topic=qd["topic"],
                difficulty=qd["difficulty"],
                question_type=qd["question_type"],
                prompt=qd["prompt"],
                options=qd["options"],
                correct_option_ids=qd["correct_option_ids"],
                marks=qd["marks"],
                negative_marks=qd["negative_marks"],
                marking_scheme=qd["marking_scheme"],
                explanation=qd["explanation"],
                created_by="usr_examiner_1",
            )
            db.add(q)
            q_map[q.id] = q
    db.flush()
    return q_map


def _create_snapshots_for_attempt(db: Session, attempt_id: str, questions: list[models.Question]):
    for idx, q in enumerate(questions, start=1):
        db.add(
            models.AttemptQuestionSnapshot(
                id=f"snp_{attempt_id}_{idx}",
                attempt_id=attempt_id,
                question_id=q.id,
                display_order=idx,
                topic=q.topic,
                difficulty=q.difficulty,
                question_type=q.question_type,
                prompt=q.prompt,
                options=list(q.options or []),
                correct_option_ids=list(q.correct_option_ids or []),
                marks=float(q.marks),
                negative_marks=float(q.negative_marks),
                marking_scheme=q.marking_scheme,
            )
        )


def _seed_completed_exam(db: Session, q_map: dict[str, models.Question], cand_ids: list[str], now: datetime):
    exam_id = "exm_completed_1"
    if db.query(models.Exam).filter(models.Exam.id == exam_id).first():
        return

    q_ids = [
        "qst_seed_1", "qst_seed_2", "qst_seed_3", "qst_seed_4",
        "qst_seed_5", "qst_seed_6", "qst_seed_7", "qst_seed_19",
    ]
    questions = [q_map[qid] for qid in q_ids]
    total_marks = sum(q.marks for q in questions)  # 21.0

    exam = models.Exam(
        id=exam_id,
        title="Database Systems Midterm",
        instructions="Read every question carefully. Partial marking applies to multi-select items.",
        start_time=now - timedelta(days=2),
        end_time=now - timedelta(days=1),
        duration_minutes=45,
        total_marks=total_marks,
        status="completed",
        results_published=True,
        randomize_questions=True,
        randomize_options=True,
        balanced_difficulty=True,
        difficulty_distribution=None,
        created_by="usr_examiner_1",
    )
    db.add(exam)
    db.flush()

    for idx, q in enumerate(questions, start=1):
        db.add(models.ExamQuestion(exam_id=exam_id, question_id=q.id, display_order=idx))
    for cid in cand_ids:
        db.add(models.ExamEnrollment(exam_id=exam_id, candidate_id=cid))
    db.flush()

    # Seed 12 graded attempts with realistic variation for analytics, PDF, and QR verification
    for c_idx in range(1, 13):
        cid = f"usr_cand_{c_idx}"
        att_id = f"att_seed_comp_{c_idx}"
        started = now - timedelta(days=1, hours=5)
        submitted = started + timedelta(minutes=32 + c_idx)
        expires = started + timedelta(minutes=45)

        att = models.Attempt(
            id=att_id,
            exam_id=exam_id,
            candidate_id=cid,
            is_sandbox=False,
            status="graded",
            started_at=started,
            expires_at=expires,
            submitted_at=submitted,
            last_sync_at=submitted,
            max_score=total_marks,
            verification_code=exam_engine.generate_verification_code(att_id, cid, submitted.isoformat()),
        )
        db.add(att)
        db.flush()
        _create_snapshots_for_attempt(db, att_id, questions)

        # Deterministic varied response patterns across the 12 candidates
        for q_pos, q in enumerate(questions):
            if q.question_type == "written":
                written_score = [4.5, 4.0, 3.5, 5.0, 2.5, 4.0, 3.0, 4.5, 2.0, 3.5, 4.0, 5.0][c_idx - 1]
                db.add(
                    models.AttemptAnswer(
                        id=f"ans_{att_id}_{q.id}",
                        attempt_id=att_id,
                        question_id=q.id,
                        selected_option_ids=[],
                        written_text="WAL writes sequential log entries to stable disk before dirty pages are flushed.",
                        is_marked_for_review=False,
                        awarded_marks=written_score,
                        is_auto_graded=False,
                        is_manually_graded=True,
                        examiner_feedback="Clear explanation of redo/undo guarantees." if written_score >= 4.0 else "Mention checkpoints and undo phase.",
                        last_saved_at=submitted,
                    )
                )
            else:
                # Skip a few questions on specific candidates so skip_rate > 0
                if (c_idx in (5, 9) and q_pos == 3) or (c_idx == 11 and q_pos == 7):
                    selected = []
                elif q.question_type == "multi_select":
                    if c_idx % 3 == 0:
                        selected = [q.correct_option_ids[0]]  # partial credit
                    elif c_idx == 10:
                        selected = ["opt_3"]  # wrong option
                    else:
                        selected = list(q.correct_option_ids)
                else:
                    # Wrong answer on some items to populate most_common_wrong_option
                    if (c_idx % 4 == 0 and q_pos == 1) or (c_idx % 5 == 0 and q_pos == 3):
                        selected = ["opt_2"]
                    elif c_idx >= 11 and q_pos in (0, 5):
                        selected = ["opt_3"]
                    else:
                        selected = list(q.correct_option_ids)

                db.add(
                    models.AttemptAnswer(
                        id=f"ans_{att_id}_{q.id}",
                        attempt_id=att_id,
                        question_id=q.id,
                        selected_option_ids=selected,
                        written_text=None,
                        is_marked_for_review=False,
                        last_saved_at=submitted,
                    )
                )

        db.flush()
        db.refresh(att)
        exam_engine.grade_attempt(db, att, force_status="graded")


def _seed_ongoing_exam(db: Session, q_map: dict[str, models.Question], cand_ids: list[str], now: datetime):
    exam_id = "exm_ongoing_1"
    q_ids = [
        "qst_seed_6", "qst_seed_7", "qst_seed_8", "qst_seed_9",
        "qst_seed_11", "qst_seed_12", "qst_seed_15", "qst_seed_16",
        "qst_seed_20", "qst_seed_25",
    ]
    questions = [q_map[qid] for qid in q_ids]
    total_marks = sum(q.marks for q in questions)

    exam = db.query(models.Exam).filter(models.Exam.id == exam_id).first()
    if exam:
        exam.start_time = now - timedelta(hours=2)
        exam.end_time = now + timedelta(hours=24)
        exam.status = "ongoing"
        exam.results_published = False

        existing_seeded_attempts = (
            db.query(models.Attempt)
            .filter(models.Attempt.id.in_(["att_seed_ong_2", "att_seed_ong_3", "att_seed_ong_4"]))
            .all()
        )
        for old_att in existing_seeded_attempts:
            db.delete(old_att)
        db.flush()
    else:
        exam = models.Exam(
            id=exam_id,
            title="Computer Science Comprehensive Assessment",
            instructions="Answer all questions carefully. Offline answers queue locally and sync automatically.",
            start_time=now - timedelta(hours=2),
            end_time=now + timedelta(hours=24),
            duration_minutes=45,
            total_marks=total_marks,
            status="ongoing",
            results_published=False,
            randomize_questions=True,
            randomize_options=True,
            balanced_difficulty=True,
            difficulty_distribution={"easy": 3, "medium": 4, "hard": 3},
            created_by="usr_examiner_1",
        )
        db.add(exam)
        db.flush()

        for idx, q in enumerate(questions, start=1):
            db.add(models.ExamQuestion(exam_id=exam_id, question_id=q.id, display_order=idx))
        for cid in cand_ids:
            db.add(models.ExamEnrollment(exam_id=exam_id, candidate_id=cid))

        # Broadcast announcements for the live exam
        db.add(
            models.Announcement(
                id="anc_seed_1",
                exam_id=exam_id,
                message="Welcome to the examination. Use the Digital Scratchpad for rough work.",
                created_by="usr_examiner_1",
                created_at=now - timedelta(minutes=30),
            )
        )
        db.add(
            models.Announcement(
                id="anc_seed_2",
                exam_id=exam_id,
                message="Clarification: Question 2 assumes 0-indexed dynamic arrays.",
                created_by="usr_examiner_1",
                created_at=now - timedelta(minutes=10),
            )
        )
        db.flush()

    # Active Attempt 1 (usr_cand_2): Online (buffer ahead of now so it stays online throughout live demo)
    att_online_id = "att_seed_ong_2"
    att_online = models.Attempt(
        id=att_online_id,
        exam_id=exam_id,
        candidate_id="usr_cand_2",
        is_sandbox=False,
        status="in_progress",
        started_at=now - timedelta(minutes=15),
        expires_at=now + timedelta(minutes=30),
        last_sync_at=now + timedelta(hours=1),
        max_score=total_marks,
    )
    db.add(att_online)
    db.flush()
    _create_snapshots_for_attempt(db, att_online_id, questions)
    for q in questions[:5]:
        db.add(
            models.AttemptAnswer(
                id=f"ans_{att_online_id}_{q.id}",
                attempt_id=att_online_id,
                question_id=q.id,
                selected_option_ids=list(q.correct_option_ids or []),
                last_saved_at=now - timedelta(seconds=5),
            )
        )

    # Active Attempt 2 (usr_cand_3): Interrupted (last sync 120s ago + offline reconnect incident)
    att_inter_id = "att_seed_ong_3"
    att_inter = models.Attempt(
        id=att_inter_id,
        exam_id=exam_id,
        candidate_id="usr_cand_3",
        is_sandbox=False,
        status="in_progress",
        started_at=now - timedelta(minutes=20),
        expires_at=now + timedelta(minutes=25),
        last_sync_at=now - timedelta(seconds=120),
        max_score=total_marks,
    )
    db.add(att_inter)
    db.flush()
    _create_snapshots_for_attempt(db, att_inter_id, questions)
    for q in questions[:3]:
        db.add(
            models.AttemptAnswer(
                id=f"ans_{att_inter_id}_{q.id}",
                attempt_id=att_inter_id,
                question_id=q.id,
                selected_option_ids=list(q.correct_option_ids or []),
                last_saved_at=now - timedelta(seconds=120),
            )
        )
    db.add(
        models.IncidentEvent(
            id="inc_seed_1",
            attempt_id=att_inter_id,
            event_type="offline_reconnect",
            timestamp=(now - timedelta(minutes=3)).isoformat(),
            details="Review Indicator (Non-Conclusive): Network restored and 2 queued answers synced.",
            created_at=now - timedelta(minutes=3),
        )
    )

    # Submitted Attempt (usr_cand_4) awaiting manual review
    att_sub_id = "att_seed_ong_4"
    sub_time = now - timedelta(minutes=4)
    att_sub = models.Attempt(
        id=att_sub_id,
        exam_id=exam_id,
        candidate_id="usr_cand_4",
        is_sandbox=False,
        status="submitted",
        started_at=now - timedelta(minutes=40),
        expires_at=now + timedelta(minutes=5),
        submitted_at=sub_time,
        last_sync_at=sub_time,
        max_score=total_marks,
        verification_code=exam_engine.generate_verification_code(att_sub_id, "usr_cand_4", sub_time.isoformat()),
    )
    db.add(att_sub)
    db.flush()
    _create_snapshots_for_attempt(db, att_sub_id, questions)
    for q in questions:
        db.add(
            models.AttemptAnswer(
                id=f"ans_{att_sub_id}_{q.id}",
                attempt_id=att_sub_id,
                question_id=q.id,
                selected_option_ids=list(q.correct_option_ids or []) if q.question_type != "written" else [],
                written_text="Quorum majority ensures two leaders cannot be elected in the same term." if q.question_type == "written" else None,
                last_saved_at=sub_time,
            )
        )
    db.flush()
    db.refresh(att_sub)
    exam_engine.grade_attempt(db, att_sub)


def _seed_draft_exam(db: Session, q_map: dict[str, models.Question], cand_ids: list[str], now: datetime):
    exam_id = "exm_draft_1"
    if db.query(models.Exam).filter(models.Exam.id == exam_id).first():
        return

    q_ids = [
        "qst_seed_13", "qst_seed_14", "qst_seed_17", "qst_seed_18",
        "qst_seed_21", "qst_seed_22", "qst_seed_23", "qst_seed_24",
    ]
    questions = [q_map[qid] for qid in q_ids]
    total_marks = sum(q.marks for q in questions)

    exam = models.Exam(
        id=exam_id,
        title="Distributed Systems Final",
        instructions="Use the built-in digital scratchpad for state diagrams.",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=2),
        duration_minutes=60,
        total_marks=total_marks,
        status="draft",
        results_published=False,
        randomize_questions=True,
        randomize_options=True,
        balanced_difficulty=True,
        difficulty_distribution={"easy": 1, "medium": 4, "hard": 3},
        created_by="usr_examiner_1",
    )
    db.add(exam)
    db.flush()

    for idx, q in enumerate(questions, start=1):
        db.add(models.ExamQuestion(exam_id=exam_id, question_id=q.id, display_order=idx))
    for cid in cand_ids[:10]:
        db.add(models.ExamEnrollment(exam_id=exam_id, candidate_id=cid))


def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        cand_ids = _seed_users(db)
        q_map = _seed_questions(db)
        _seed_completed_exam(db, q_map, cand_ids, now)
        _seed_ongoing_exam(db, q_map, cand_ids, now)
        _seed_draft_exam(db, q_map, cand_ids, now)
        db.commit()
        print("Database successfully seeded with demo users, 25 questions, and 3 exams (completed, ongoing, draft).")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
