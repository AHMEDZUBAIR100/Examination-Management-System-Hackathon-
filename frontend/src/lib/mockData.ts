import {
  AnalyticsResponse,
  Announcement,
  AttemptQuestion,
  AttemptWorkspaceResponse,
  Exam,
  GradeItemInput,
  ImportResponse,
  MonitorResponse,
  Question,
  ResultResponse,
  SavedAnswer,
  SubmissionItem,
  SubmitResponse,
  SyncRequest,
  SyncResponse,
  User,
  VerifyResponse,
} from "./types";

const STORAGE_KEY = "examcore_mock_db_v2";

interface MockAttemptRecord {
  attempt_id: string;
  exam_id: string;
  candidate_id: string;
  is_sandbox: boolean;
  status: "in_progress" | "submitted" | "graded";
  started_at: string;
  expires_at: string;
  submitted_at: string | null;
  last_sync_at: string;
  objective_score: number;
  manual_score: number;
  total_score: number;
  max_score: number;
  verification_code: string | null;
  questions: AttemptQuestion[];
  saved_answers: SavedAnswer[];
  grades: Record<string, { awarded_marks: number; feedback: string | null }>;
  incidents: Array<{ id: string; event_type: string; timestamp: string; details: string }>;
}

interface MockDB {
  users: User[];
  questions: Question[];
  exams: Exam[];
  attempts: MockAttemptRecord[];
  announcements: Announcement[];
}

const nowIso = () => new Date().toISOString();
const offsetIso = (minutes: number) =>
  new Date(Date.now() + minutes * 60_000).toISOString();

function createInitialDB(): MockDB {
  const users: User[] = [
    {
      id: "usr_admin_1",
      email: "admin@exam.edu",
      full_name: "System Administrator",
      role: "admin",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_examiner_1",
      email: "examiner@exam.edu",
      full_name: "Dr. Sarah Connor",
      role: "examiner",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_examiner_2",
      email: "examiner2@exam.edu",
      full_name: "Prof. Alan Turing",
      role: "examiner",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_cand_1",
      email: "candidate@exam.edu",
      full_name: "Alice Smith",
      role: "candidate",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_cand_2",
      email: "candidate2@exam.edu",
      full_name: "Bob Johnson",
      role: "candidate",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_cand_3",
      email: "candidate3@exam.edu",
      full_name: "Clara Chen",
      role: "candidate",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_cand_4",
      email: "candidate4@exam.edu",
      full_name: "David Patel",
      role: "candidate",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "usr_cand_5",
      email: "candidate5@exam.edu",
      full_name: "Elena Rostova",
      role: "candidate",
      is_active: true,
      created_at: "2026-11-27T08:00:00Z",
    },
  ];

  const questions: Question[] = [
    {
      id: "qst_1",
      topic: "Algorithms",
      difficulty: "medium",
      question_type: "single_mcq",
      prompt: "What is the amortized time complexity of appending an element to a dynamic array?",
      options: [
        { id: "opt_1", text: "O(1)" },
        { id: "opt_2", text: "O(n)" },
        { id: "opt_3", text: "O(log n)" },
        { id: "opt_4", text: "O(n log n)" },
      ],
      correct_option_ids: ["opt_1"],
      marks: 2.0,
      negative_marks: 0.5,
      marking_scheme: "exact",
      explanation: "Doubling capacity causes O(n) copy only every n steps, amortizing to O(1).",
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "qst_2",
      topic: "Databases",
      difficulty: "easy",
      question_type: "single_mcq",
      prompt: "Which tree structure is most commonly used for relational database disk indexes?",
      options: [
        { id: "opt_1", text: "B+ Tree" },
        { id: "opt_2", text: "Binary Search Tree" },
        { id: "opt_3", text: "Trie" },
        { id: "opt_4", text: "Red-Black Tree" },
      ],
      correct_option_ids: ["opt_1"],
      marks: 2.0,
      negative_marks: 0.0,
      marking_scheme: "exact",
      explanation: "B+ Trees minimize disk I/O with high fan-out and linked leaf nodes for range scans.",
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "qst_3",
      topic: "Networks",
      difficulty: "medium",
      question_type: "multi_select",
      prompt: "Which of the following are properties of the TCP transport protocol? (Select all that apply)",
      options: [
        { id: "opt_1", text: "Connection-oriented handshake" },
        { id: "opt_2", text: "Guaranteed in-order byte delivery" },
        { id: "opt_3", text: "Stateless datagram forwarding" },
        { id: "opt_4", text: "Congestion control & flow control" },
      ],
      correct_option_ids: ["opt_1", "opt_2", "opt_4"],
      marks: 3.0,
      negative_marks: 0.5,
      marking_scheme: "partial",
      explanation: "TCP provides connection-oriented, ordered, congestion-controlled delivery; UDP is stateless.",
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "qst_4",
      topic: "Operating Systems",
      difficulty: "easy",
      question_type: "single_mcq",
      prompt: "Which scheduling algorithm can cause starvation of long CPU-bound processes?",
      options: [
        { id: "opt_1", text: "Shortest Job First (SJF)" },
        { id: "opt_2", text: "Round Robin (RR)" },
        { id: "opt_3", text: "First-Come, First-Served (FCFS)" },
        { id: "opt_4", text: "Fair Share Scheduling" },
      ],
      correct_option_ids: ["opt_1"],
      marks: 2.0,
      negative_marks: 0.5,
      marking_scheme: "exact",
      explanation: "In SJF, continuous arrival of short jobs starves long processes.",
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "qst_5",
      topic: "Databases",
      difficulty: "hard",
      question_type: "multi_select",
      prompt: "Which isolation anomalies are prevented by the Repeatable Read level in standard SQL / MVCC?",
      options: [
        { id: "opt_1", text: "Dirty Reads" },
        { id: "opt_2", text: "Non-Repeatable Reads" },
        { id: "opt_3", text: "Lost Updates (in snapshot MVCC)" },
        { id: "opt_4", text: "Write Skew (in all implementations)" },
      ],
      correct_option_ids: ["opt_1", "opt_2"],
      marks: 4.0,
      negative_marks: 1.0,
      marking_scheme: "exact",
      explanation: "Standard Repeatable Read prevents dirty and non-repeatable reads; write skew requires Serializable.",
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "qst_6",
      topic: "Distributed Systems",
      difficulty: "hard",
      question_type: "written",
      prompt:
        "Explain how the Raft consensus algorithm prevents split-brain during a network partition and guarantees log safety.",
      options: [],
      correct_option_ids: [],
      marks: 5.0,
      negative_marks: 0.0,
      marking_scheme: "exact",
      explanation: "Raft enforces strict majority quorums ((N/2)+1) and term monotonicity.",
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
  ];

  const exams: Exam[] = [
    {
      id: "exm_ongoing_1",
      title: "Computer Science Comprehensive Assessment",
      instructions:
        "Answer all questions carefully. Use the Digital Scratchpad for rough diagrams. Offline answers queue automatically and sync on reconnect.",
      start_time: offsetIso(-30),
      end_time: offsetIso(240),
      duration_minutes: 45,
      total_marks: 18.0,
      status: "ongoing",
      results_published: false,
      randomize_questions: true,
      randomize_options: true,
      balanced_difficulty: true,
      difficulty_distribution: { easy: 2, medium: 2, hard: 2 },
      question_count: 6,
      question_ids: ["qst_1", "qst_2", "qst_3", "qst_4", "qst_5", "qst_6"],
      enrolled_candidate_count: 5,
      enrolled_candidate_ids: [
        "usr_cand_1",
        "usr_cand_2",
        "usr_cand_3",
        "usr_cand_4",
        "usr_cand_5",
      ],
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T08:00:00Z",
    },
    {
      id: "exm_completed_1",
      title: "Database Systems Midterm",
      instructions: "Closed-book assessment covering Indexing, ACID transactions, and SQL optimization.",
      start_time: offsetIso(-1440),
      end_time: offsetIso(-1200),
      duration_minutes: 60,
      total_marks: 11.0,
      status: "completed",
      results_published: true,
      randomize_questions: true,
      randomize_options: true,
      balanced_difficulty: true,
      difficulty_distribution: null,
      question_count: 3,
      question_ids: ["qst_2", "qst_5", "qst_6"],
      enrolled_candidate_count: 5,
      enrolled_candidate_ids: [
        "usr_cand_1",
        "usr_cand_2",
        "usr_cand_3",
        "usr_cand_4",
        "usr_cand_5",
      ],
      created_by: "usr_examiner_1",
      created_at: "2026-11-26T08:00:00Z",
    },
    {
      id: "exm_draft_1",
      title: "Operating Systems & Concurrency Final",
      instructions: "Draft exam awaiting final question review before publication.",
      start_time: offsetIso(120),
      end_time: offsetIso(360),
      duration_minutes: 60,
      total_marks: 6.0,
      status: "draft",
      results_published: false,
      randomize_questions: true,
      randomize_options: true,
      balanced_difficulty: true,
      difficulty_distribution: null,
      question_count: 2,
      question_ids: ["qst_1", "qst_4"],
      enrolled_candidate_count: 3,
      enrolled_candidate_ids: ["usr_cand_1", "usr_cand_2", "usr_cand_3"],
      created_by: "usr_examiner_1",
      created_at: "2026-11-27T09:00:00Z",
    },
  ];

  const completedQuestions: AttemptQuestion[] = ["qst_2", "qst_5", "qst_6"].map(
    (qid, idx) => {
      const q = questions.find((item) => item.id === qid)!;
      return {
        snapshot_id: `snp_comp_${idx + 1}`,
        question_id: q.id,
        order: idx + 1,
        topic: q.topic,
        difficulty: q.difficulty,
        question_type: q.question_type,
        prompt: q.prompt,
        options: q.options,
        marks: q.marks,
        negative_marks: q.negative_marks,
        marking_scheme: q.marking_scheme,
      };
    }
  );

  const attempts: MockAttemptRecord[] = [
    {
      attempt_id: "att_completed_1",
      exam_id: "exm_completed_1",
      candidate_id: "usr_cand_1",
      is_sandbox: false,
      status: "graded",
      started_at: "2026-11-26T10:00:00Z",
      expires_at: "2026-11-26T11:00:00Z",
      submitted_at: "2026-11-26T10:42:00Z",
      last_sync_at: "2026-11-26T10:42:00Z",
      objective_score: 6.0,
      manual_score: 4.5,
      total_score: 10.5,
      max_score: 11.0,
      verification_code: "VRF-8F92A1C4B7E2",
      questions: completedQuestions,
      saved_answers: [
        {
          question_id: "qst_2",
          selected_option_ids: ["opt_1"],
          written_text: null,
          is_marked_for_review: false,
          last_saved_at: "2026-11-26T10:15:00Z",
        },
        {
          question_id: "qst_5",
          selected_option_ids: ["opt_1", "opt_2"],
          written_text: null,
          is_marked_for_review: false,
          last_saved_at: "2026-11-26T10:25:00Z",
        },
        {
          question_id: "qst_6",
          selected_option_ids: [],
          written_text:
            "Raft requires a strict quorum majority ((N/2)+1) for leader election and log commitment. A minority partition cannot elect a leader or commit entries, preventing split-brain.",
          is_marked_for_review: false,
          last_saved_at: "2026-11-26T10:40:00Z",
        },
      ],
      grades: {
        qst_6: {
          awarded_marks: 4.5,
          feedback: "Strong explanation of quorum intersection and term monotonicity.",
        },
      },
      incidents: [],
    },
    {
      attempt_id: "att_live_cand2",
      exam_id: "exm_ongoing_1",
      candidate_id: "usr_cand_2",
      is_sandbox: false,
      status: "in_progress",
      started_at: offsetIso(-15),
      expires_at: offsetIso(30),
      submitted_at: null,
      last_sync_at: nowIso(),
      objective_score: 0,
      manual_score: 0,
      total_score: 0,
      max_score: 18.0,
      verification_code: null,
      questions: questions.map((q, idx) => ({
        snapshot_id: `snp_c2_${idx + 1}`,
        question_id: q.id,
        order: idx + 1,
        topic: q.topic,
        difficulty: q.difficulty,
        question_type: q.question_type,
        prompt: q.prompt,
        options: q.options,
        marks: q.marks,
        negative_marks: q.negative_marks,
        marking_scheme: q.marking_scheme,
      })),
      saved_answers: [
        {
          question_id: "qst_1",
          selected_option_ids: ["opt_1"],
          written_text: null,
          is_marked_for_review: false,
          last_saved_at: nowIso(),
        },
        {
          question_id: "qst_2",
          selected_option_ids: ["opt_1"],
          written_text: null,
          is_marked_for_review: false,
          last_saved_at: nowIso(),
        },
      ],
      grades: {},
      incidents: [
        {
          id: "inc_demo_1",
          event_type: "offline_reconnect",
          timestamp: offsetIso(-4),
          details: "Review Indicator (Non-Conclusive): Network restored and 1 queued answer synced.",
        },
      ],
    },
  ];

  const announcements: Announcement[] = [
    {
      id: "anc_1",
      exam_id: "exm_ongoing_1",
      message: "Welcome to the Computer Science Comprehensive Assessment. Question 6 expects a concise quorum explanation.",
      created_at: offsetIso(-10),
    },
  ];

  return { users, questions, exams, attempts, announcements };
}

function loadDB(): MockDB {
  if (typeof window === "undefined") return createInitialDB();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      const init = createInitialDB();
      localStorage.setItem(STORAGE_KEY, JSON.stringify(init));
      return init;
    }
    return JSON.parse(raw) as MockDB;
  } catch {
    return createInitialDB();
  }
}

function saveDB(db: MockDB) {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(db));
  } catch {
    // ignore storage quota errors
  }
}

function getCurrentMockUser(): User {
  if (typeof window !== "undefined") {
    const raw = localStorage.getItem("examcore_user");
    if (raw) {
      try {
        return JSON.parse(raw) as User;
      } catch {
        // fallback
      }
    }
  }
  return loadDB().users[3];
}

function calcGrade(pct: number): string {
  if (pct >= 90) return "A+";
  if (pct >= 80) return "A";
  if (pct >= 70) return "B";
  if (pct >= 60) return "C";
  if (pct >= 50) return "D";
  return "F";
}

function maskName(name: string): string {
  return name
    .split(" ")
    .map((part) => (part.length <= 1 ? part : part[0] + "*".repeat(Math.min(4, part.length - 1))))
    .join(" ");
}

function shuffle<T>(arr: T[]): T[] {
  const copy = [...arr];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function calcObjectiveMarks(
  q: Pick<AttemptQuestion, "question_type" | "marks" | "negative_marks" | "marking_scheme">,
  fullQ?: Question,
  ans?: SavedAnswer
): number {
  if (q.question_type === "written" || !fullQ || !ans || ans.selected_option_ids.length === 0) {
    return 0;
  }
  const selected = ans.selected_option_ids;
  const correct = fullQ.correct_option_ids;
  if (q.question_type === "single_mcq") {
    return selected[0] === correct[0] ? q.marks : -q.negative_marks;
  }
  const hasWrong = selected.some((s) => !correct.includes(s));
  if (hasWrong) {
    return -q.negative_marks;
  }
  if (q.marking_scheme === "exact") {
    return selected.length === correct.length ? q.marks : 0;
  }
  return Math.round(q.marks * (selected.length / correct.length) * 100) / 100;
}

function buildMinimalPdf(lines: string[]): string {
  const escaped = lines.map((l) =>
    l.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)")
  );
  const streamBody = [
    "BT",
    "/F1 12 Tf",
    "50 750 Td",
    "18 TL",
    ...escaped.map((text, idx) => (idx === 0 ? `(${text}) Tj` : `T* (${text}) Tj`)),
    "ET",
  ].join("\n");

  const objs = [
    "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
    "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
    "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
    `4 0 obj\n<< /Length ${streamBody.length} >>\nstream\n${streamBody}\nendstream\nendobj\n`,
    "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
  ];

  let doc = "%PDF-1.4\n";
  const offsets: number[] = [];
  for (const obj of objs) {
    offsets.push(doc.length);
    doc += obj;
  }
  const xrefPos = doc.length;
  doc += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
  for (const off of offsets) {
    doc += `${String(off).padStart(10, "0")} 00000 n \n`;
  }
  doc += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF\n`;
  return doc;
}

export const mockApi = {
  login(email: string): { access_token: string; token_type: string; user: User } {
    const db = loadDB();
    const user = db.users.find((u) => u.email.toLowerCase() === email.toLowerCase());
    if (!user) {
      throw new Error("Invalid email or password");
    }
    if (!user.is_active) {
      throw new Error("User account is deactivated");
    }
    return {
      access_token: `mock_jwt_${user.id}_${Date.now()}`,
      token_type: "bearer",
      user,
    };
  },

  getMe(): User {
    return getCurrentMockUser();
  },

  getUsers(role?: string, search?: string): User[] {
    const db = loadDB();
    return db.users.filter((u) => {
      if (role && u.role !== role) return false;
      if (search) {
        const s = search.toLowerCase();
        return u.full_name.toLowerCase().includes(s) || u.email.toLowerCase().includes(s);
      }
      return true;
    });
  },

  createUser(payload: {
    email: string;
    full_name: string;
    role: User["role"];
    password?: string;
    is_active?: boolean;
  }): User {
    const db = loadDB();
    if (db.users.some((u) => u.email.toLowerCase() === payload.email.toLowerCase())) {
      throw new Error("Email already exists");
    }
    const user: User = {
      id: `usr_${Date.now()}`,
      email: payload.email,
      full_name: payload.full_name,
      role: payload.role,
      is_active: payload.is_active ?? true,
      created_at: nowIso(),
    };
    db.users.push(user);
    saveDB(db);
    return user;
  },

  updateUser(id: string, payload: Partial<User>): User {
    const db = loadDB();
    const idx = db.users.findIndex((u) => u.id === id);
    if (idx === -1) throw new Error("User not found");
    db.users[idx] = { ...db.users[idx], ...payload };
    saveDB(db);
    return db.users[idx];
  },

  deleteUser(id: string): { deleted: boolean; id: string } {
    const db = loadDB();
    db.users = db.users.filter((u) => u.id !== id);
    saveDB(db);
    return { deleted: true, id };
  },

  getQuestions(filters?: {
    topic?: string;
    difficulty?: string;
    question_type?: string;
    search?: string;
  }): Question[] {
    const db = loadDB();
    return db.questions.filter((q) => {
      if (filters?.topic && q.topic !== filters.topic) return false;
      if (filters?.difficulty && q.difficulty !== filters.difficulty) return false;
      if (filters?.question_type && q.question_type !== filters.question_type) return false;
      if (filters?.search) {
        const s = filters.search.toLowerCase();
        if (!q.prompt.toLowerCase().includes(s) && !q.topic.toLowerCase().includes(s)) {
          return false;
        }
      }
      return true;
    });
  },

  createQuestion(payload: Omit<Question, "id" | "created_at">): Question {
    const db = loadDB();
    const q: Question = {
      ...payload,
      id: `qst_${Date.now()}`,
      created_at: nowIso(),
    };
    db.questions.unshift(q);
    saveDB(db);
    return q;
  },

  updateQuestion(id: string, payload: Partial<Question>): Question {
    const db = loadDB();
    const idx = db.questions.findIndex((q) => q.id === id);
    if (idx === -1) throw new Error("Question not found");
    db.questions[idx] = { ...db.questions[idx], ...payload };
    saveDB(db);
    return db.questions[idx];
  },

  deleteQuestion(id: string): { deleted: boolean; id: string } {
    const db = loadDB();
    db.questions = db.questions.filter((q) => q.id !== id);
    saveDB(db);
    return { deleted: true, id };
  },

  getExams(): Exam[] {
    const db = loadDB();
    const me = getCurrentMockUser();
    if (me.role === "candidate") {
      return db.exams
        .filter((e) => e.status !== "draft" && e.enrolled_candidate_ids.includes(me.id))
        .map((e) => {
          const att = db.attempts.find(
            (a) => a.exam_id === e.id && a.candidate_id === me.id && !a.is_sandbox
          );
          let availability_status: Exam["availability_status"] = "available_now";
          if (e.status === "completed" || att?.status === "submitted" || att?.status === "graded") {
            availability_status = "completed";
          } else if (new Date(e.start_time).getTime() > Date.now()) {
            availability_status = "upcoming";
          }
          return {
            ...e,
            availability_status,
            my_attempt_id: att?.attempt_id ?? null,
            my_attempt_status: att?.status ?? null,
            my_score: e.results_published && att ? att.total_score : null,
          };
        });
    }
    return db.exams;
  },

  getExam(id: string): Exam {
    const db = loadDB();
    const exam = db.exams.find((e) => e.id === id);
    if (!exam) throw new Error("Exam not found");
    return {
      ...exam,
      questions: db.questions.filter((q) => exam.question_ids.includes(q.id)),
      enrolled_candidates: db.users
        .filter((u) => exam.enrolled_candidate_ids.includes(u.id))
        .map((u) => ({ id: u.id, full_name: u.full_name, email: u.email })),
    };
  },

  createExam(payload: Partial<Exam>): Exam {
    const db = loadDB();
    const qIds = payload.question_ids ?? [];
    const totalMarks = qIds.reduce((sum, id) => {
      const q = db.questions.find((item) => item.id === id);
      return sum + (q?.marks ?? 0);
    }, 0);
    const exam: Exam = {
      id: `exm_${Date.now()}`,
      title: payload.title ?? "Untitled Exam",
      instructions: payload.instructions ?? "",
      start_time: payload.start_time ?? nowIso(),
      end_time: payload.end_time ?? offsetIso(180),
      duration_minutes: payload.duration_minutes ?? 60,
      total_marks: totalMarks,
      status: "draft",
      results_published: false,
      randomize_questions: payload.randomize_questions ?? true,
      randomize_options: payload.randomize_options ?? true,
      balanced_difficulty: payload.balanced_difficulty ?? true,
      difficulty_distribution: payload.difficulty_distribution ?? null,
      question_count: qIds.length,
      question_ids: qIds,
      enrolled_candidate_count: payload.enrolled_candidate_ids?.length ?? 0,
      enrolled_candidate_ids: payload.enrolled_candidate_ids ?? [],
      created_by: getCurrentMockUser().id,
      created_at: nowIso(),
    };
    db.exams.unshift(exam);
    saveDB(db);
    return exam;
  },

  updateExam(id: string, payload: Partial<Exam>): Exam {
    const db = loadDB();
    const idx = db.exams.findIndex((e) => e.id === id);
    if (idx === -1) throw new Error("Exam not found");
    const qIds = payload.question_ids ?? db.exams[idx].question_ids;
    const totalMarks = qIds.reduce((sum, qid) => {
      const q = db.questions.find((item) => item.id === qid);
      return sum + (q?.marks ?? 0);
    }, 0);
    db.exams[idx] = {
      ...db.exams[idx],
      ...payload,
      question_ids: qIds,
      question_count: qIds.length,
      total_marks: totalMarks,
      enrolled_candidate_count:
        payload.enrolled_candidate_ids?.length ?? db.exams[idx].enrolled_candidate_count,
    };
    saveDB(db);
    return db.exams[idx];
  },

  publishExam(id: string): Exam {
    const db = loadDB();
    const idx = db.exams.findIndex((e) => e.id === id);
    if (idx === -1) throw new Error("Exam not found");
    if (db.exams[idx].question_count === 0) {
      throw new Error("Cannot publish an exam with 0 questions.");
    }
    const now = Date.now();
    const start = new Date(db.exams[idx].start_time).getTime();
    const end = new Date(db.exams[idx].end_time).getTime();
    db.exams[idx].status = now >= start && now <= end ? "ongoing" : "published";
    saveDB(db);
    return db.exams[idx];
  },

  updateExamStatus(id: string, status: Exam["status"]): Exam {
    const db = loadDB();
    const idx = db.exams.findIndex((e) => e.id === id);
    if (idx === -1) throw new Error("Exam not found");
    db.exams[idx].status = status;
    saveDB(db);
    return db.exams[idx];
  },

  startExam(examId: string, sandbox = false): AttemptWorkspaceResponse {
    const db = loadDB();
    const exam = db.exams.find((e) => e.id === examId);
    if (!exam) throw new Error("Exam not found");
    const me = getCurrentMockUser();

    if (!sandbox) {
      const existing = db.attempts.find(
        (a) => a.exam_id === examId && a.candidate_id === me.id && !a.is_sandbox
      );
      if (existing) {
        return this.getAttempt(existing.attempt_id);
      }
    }

    let pool = db.questions.filter((q) => exam.question_ids.includes(q.id));
    if (exam.balanced_difficulty) {
      const dist = exam.difficulty_distribution;
      const easy = shuffle(pool.filter((q) => q.difficulty === "easy")).slice(
        0,
        dist ? dist.easy : undefined
      );
      const med = shuffle(pool.filter((q) => q.difficulty === "medium")).slice(
        0,
        dist ? dist.medium : undefined
      );
      const hard = shuffle(pool.filter((q) => q.difficulty === "hard")).slice(
        0,
        dist ? dist.hard : undefined
      );
      pool = [...easy, ...med, ...hard];
    } else if (exam.randomize_questions) {
      pool = shuffle(pool);
    }

    const snapshots: AttemptQuestion[] = pool.map((q, idx) => ({
      snapshot_id: `snp_${Date.now()}_${idx}`,
      question_id: q.id,
      order: idx + 1,
      topic: q.topic,
      difficulty: q.difficulty,
      question_type: q.question_type,
      prompt: q.prompt,
      options: exam.randomize_options && q.options.length > 0 ? shuffle(q.options) : q.options,
      marks: q.marks,
      negative_marks: q.negative_marks,
      marking_scheme: q.marking_scheme,
    }));

    const startedAt = nowIso();
    const durEnd = Date.now() + exam.duration_minutes * 60_000;
    const examEnd = new Date(exam.end_time).getTime();
    const expiresAt = sandbox
      ? new Date(durEnd).toISOString()
      : new Date(Math.min(durEnd, examEnd)).toISOString();

    const record: MockAttemptRecord = {
      attempt_id: `att_${sandbox ? "sbx_" : ""}${Date.now()}`,
      exam_id: examId,
      candidate_id: me.id,
      is_sandbox: sandbox,
      status: "in_progress",
      started_at: startedAt,
      expires_at: expiresAt,
      submitted_at: null,
      last_sync_at: startedAt,
      objective_score: 0,
      manual_score: 0,
      total_score: 0,
      max_score: snapshots.reduce((s, q) => s + q.marks, 0),
      verification_code: null,
      questions: snapshots,
      saved_answers: [],
      grades: {},
      incidents: [],
    };
    db.attempts.push(record);
    saveDB(db);
    return this.getAttempt(record.attempt_id);
  },

  getAttempt(attemptId: string): AttemptWorkspaceResponse {
    const db = loadDB();
    const att = db.attempts.find((a) => a.attempt_id === attemptId);
    if (!att) throw new Error("Attempt not found");
    const exam = db.exams.find((e) => e.id === att.exam_id)!;
    const remainingSeconds = Math.max(
      0,
      Math.floor((new Date(att.expires_at).getTime() - Date.now()) / 1000)
    );
    return {
      attempt_id: att.attempt_id,
      exam_id: att.exam_id,
      exam_title: exam.title,
      exam_instructions: exam.instructions,
      is_sandbox: att.is_sandbox,
      status: att.status,
      server_now: nowIso(),
      started_at: att.started_at,
      expires_at: att.expires_at,
      remaining_seconds: remainingSeconds,
      duration_minutes: exam.duration_minutes,
      total_marks: att.max_score,
      questions: att.questions,
      saved_answers: att.saved_answers,
      active_announcements: db.announcements.filter((a) => a.exam_id === att.exam_id),
    };
  },

  syncAttempt(attemptId: string, payload: SyncRequest): SyncResponse {
    const db = loadDB();
    const att = db.attempts.find((a) => a.attempt_id === attemptId);
    if (!att) throw new Error("Attempt not found");

    for (const ans of payload.answers) {
      const idx = att.saved_answers.findIndex((s) => s.question_id === ans.question_id);
      const saved: SavedAnswer = {
        question_id: ans.question_id,
        selected_option_ids: ans.selected_option_ids,
        written_text: ans.written_text,
        is_marked_for_review: ans.is_marked_for_review,
        last_saved_at: nowIso(),
      };
      if (idx >= 0) att.saved_answers[idx] = saved;
      else att.saved_answers.push(saved);
    }

    for (const inc of payload.incident_events) {
      att.incidents.push({
        id: `inc_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        event_type: inc.event_type || inc.type || "unknown",
        timestamp: inc.timestamp,
        details: inc.details,
      });
    }

    att.last_sync_at = nowIso();
    saveDB(db);

    const remainingSeconds = Math.max(
      0,
      Math.floor((new Date(att.expires_at).getTime() - Date.now()) / 1000)
    );

    return {
      attempt_id: att.attempt_id,
      status: att.status,
      server_now: nowIso(),
      expires_at: att.expires_at,
      remaining_seconds: remainingSeconds,
      synced_count: payload.answers.length,
      saved_answers: att.saved_answers,
      active_announcements: db.announcements.filter((a) => a.exam_id === att.exam_id),
    };
  },

  submitAttempt(attemptId: string, answers?: SyncRequest["answers"]): SubmitResponse {
    if (answers && answers.length > 0) {
      this.syncAttempt(attemptId, {
        client_timestamp: nowIso(),
        answers,
        incident_events: [],
      });
    }

    const db = loadDB();
    const att = db.attempts.find((a) => a.attempt_id === attemptId);
    if (!att) throw new Error("Attempt not found");

    let objScore = 0;
    let hasWritten = false;

    for (const snap of att.questions) {
      const fullQ = db.questions.find((q) => q.id === snap.question_id);
      const ans = att.saved_answers.find((a) => a.question_id === snap.question_id);
      if (snap.question_type === "written") {
        hasWritten = true;
        continue;
      }
      objScore += calcObjectiveMarks(snap, fullQ, ans);
    }

    att.objective_score = Math.max(0, Math.round(objScore * 100) / 100);
    att.total_score = Math.max(0, Math.round((att.objective_score + att.manual_score) * 100) / 100);
    att.submitted_at = nowIso();
    att.status = hasWritten ? "submitted" : "graded";
    att.verification_code =
      att.verification_code ||
      `VRF-${Math.random().toString(16).slice(2, 14).toUpperCase()}`;

    saveDB(db);
    return {
      attempt_id: att.attempt_id,
      status: att.status,
      submitted_at: att.submitted_at,
      objective_score: att.objective_score,
      manual_score: att.manual_score,
      total_score: att.total_score,
      max_score: att.max_score,
      verification_code: att.verification_code,
      message: "Examination attempt submitted and objective responses graded.",
    };
  },

  getMonitor(examId: string): MonitorResponse {
    const db = loadDB();
    const exam = db.exams.find((e) => e.id === examId);
    if (!exam) throw new Error("Exam not found");

    const candidates = exam.enrolled_candidate_ids.map((cid) => {
      const user = db.users.find((u) => u.id === cid);
      const att = db.attempts.find(
        (a) => a.exam_id === examId && a.candidate_id === cid && !a.is_sandbox
      );
      if (!att) {
        return {
          candidate_id: cid,
          candidate_name: user?.full_name ?? "Candidate",
          candidate_email: user?.email ?? "",
          attempt_id: null,
          status: "not_started",
          answered_count: 0,
          total_questions: exam.question_count,
          started_at: null,
          expires_at: null,
          last_sync_at: null,
          connection_status: "not_started" as const,
          incident_flags_count: 0,
          recent_incidents: [],
        };
      }
      const diffSec = (Date.now() - new Date(att.last_sync_at).getTime()) / 1000;
      const connStatus: "online" | "interrupted" | "submitted" =
        att.status !== "in_progress"
          ? "submitted"
          : diffSec <= 25
          ? "online"
          : "interrupted";

      return {
        candidate_id: cid,
        candidate_name: user?.full_name ?? "Candidate",
        candidate_email: user?.email ?? "",
        attempt_id: att.attempt_id,
        status: att.status,
        answered_count: att.saved_answers.filter(
          (a) => a.selected_option_ids.length > 0 || (a.written_text && a.written_text.trim().length > 0)
        ).length,
        total_questions: att.questions.length,
        started_at: att.started_at,
        expires_at: att.expires_at,
        last_sync_at: att.last_sync_at,
        connection_status: connStatus,
        incident_flags_count: att.incidents.length,
        recent_incidents: att.incidents.slice(-5).reverse(),
      };
    });

    return {
      exam_id: exam.id,
      exam_title: exam.title,
      exam_status: exam.status,
      server_now: nowIso(),
      summary: {
        total_enrolled: candidates.length,
        active_count: candidates.filter((c) => c.connection_status === "online").length,
        submitted_count: candidates.filter((c) => c.connection_status === "submitted").length,
        interrupted_count: candidates.filter((c) => c.connection_status === "interrupted").length,
        not_started_count: candidates.filter((c) => c.connection_status === "not_started").length,
      },
      candidates,
      announcements: db.announcements.filter((a) => a.exam_id === examId).reverse(),
    };
  },

  postAnnouncement(examId: string, message: string): Announcement {
    const db = loadDB();
    const ann: Announcement = {
      id: `anc_${Date.now()}`,
      exam_id: examId,
      message,
      created_at: nowIso(),
    };
    db.announcements.push(ann);
    saveDB(db);
    return ann;
  },

  getSubmissions(examId: string): SubmissionItem[] {
    const db = loadDB();
    return db.attempts
      .filter((a) => a.exam_id === examId && !a.is_sandbox && a.status !== "in_progress")
      .map((att) => {
        const user = db.users.find((u) => u.id === att.candidate_id);
        return {
          attempt_id: att.attempt_id,
          exam_id: att.exam_id,
          candidate_id: att.candidate_id,
          candidate_name: user?.full_name ?? "Candidate",
          candidate_email: user?.email ?? "",
          status: att.status,
          started_at: att.started_at,
          submitted_at: att.submitted_at,
          objective_score: att.objective_score,
          manual_score: att.manual_score,
          total_score: att.total_score,
          max_score: att.max_score,
          verification_code: att.verification_code,
          responses: att.questions.map((q) => {
            const fullQ = db.questions.find((fq) => fq.id === q.question_id);
            const ans = att.saved_answers.find((sa) => sa.question_id === q.question_id);
            const g = att.grades[q.question_id];
            const awarded = g
              ? g.awarded_marks
              : q.question_type === "written"
              ? null
              : calcObjectiveMarks(q, fullQ, ans);
            return {
              question_id: q.question_id,
              order: q.order,
              topic: q.topic,
              difficulty: q.difficulty,
              question_type: q.question_type,
              prompt: q.prompt,
              options: q.options,
              correct_option_ids: fullQ?.correct_option_ids ?? [],
              selected_option_ids: ans?.selected_option_ids ?? [],
              written_text: ans?.written_text ?? null,
              marks: q.marks,
              negative_marks: q.negative_marks,
              awarded_marks: awarded,
              is_manually_graded: Boolean(g),
              feedback: g?.feedback ?? null,
            };
          }),
        };
      });
  },

  gradeAttempt(attemptId: string, grades: GradeItemInput[]): SubmissionItem {
    const db = loadDB();
    const att = db.attempts.find((a) => a.attempt_id === attemptId);
    if (!att) throw new Error("Attempt not found");

    let manualTotal = 0;
    for (const g of grades) {
      const snap = att.questions.find((q) => q.question_id === g.question_id);
      if (snap && (g.awarded_marks < 0 || g.awarded_marks > snap.marks)) {
        throw new Error(`Awarded marks must be between 0 and ${snap.marks}`);
      }
      att.grades[g.question_id] = {
        awarded_marks: g.awarded_marks,
        feedback: g.feedback ?? null,
      };
    }
    for (const key of Object.keys(att.grades)) {
      manualTotal += att.grades[key].awarded_marks;
    }
    att.manual_score = Math.round(manualTotal * 100) / 100;
    att.total_score = Math.max(0, Math.round((att.objective_score + att.manual_score) * 100) / 100);
    att.status = "graded";
    saveDB(db);

    return this.getSubmissions(att.exam_id).find((s) => s.attempt_id === attemptId)!;
  },

  publishResults(examId: string) {
    const db = loadDB();
    const exam = db.exams.find((e) => e.id === examId);
    if (!exam) throw new Error("Exam not found");
    exam.results_published = true;
    exam.status = "completed";
    let count = 0;
    for (const att of db.attempts) {
      if (att.exam_id === examId && !att.is_sandbox) {
        if (att.status === "submitted") att.status = "graded";
        count++;
      }
    }
    saveDB(db);
    return {
      exam_id: examId,
      status: "completed",
      results_published: true,
      published_attempts_count: count,
      message: "Results published successfully.",
    };
  },

  getResult(attemptId: string): ResultResponse {
    const db = loadDB();
    const att = db.attempts.find((a) => a.attempt_id === attemptId);
    if (!att) throw new Error("Attempt not found");
    const exam = db.exams.find((e) => e.id === att.exam_id)!;
    const user = db.users.find((u) => u.id === att.candidate_id)!;
    const pct = att.max_score > 0 ? Math.round((att.total_score / att.max_score) * 1000) / 10 : 0;

    return {
      attempt_id: att.attempt_id,
      exam_id: exam.id,
      exam_title: exam.title,
      candidate_name: user.full_name,
      candidate_email: user.email,
      status: att.status === "in_progress" ? "submitted" : att.status,
      results_published: exam.results_published,
      started_at: att.started_at,
      submitted_at: att.submitted_at || nowIso(),
      objective_score: att.objective_score,
      manual_score: att.manual_score,
      total_score: att.total_score,
      max_score: att.max_score,
      percentage: pct,
      grade: calcGrade(pct),
      verification_code: att.verification_code || "VRF-8F92A1C4B7E2",
      verify_url: `/verify/${att.verification_code || "VRF-8F92A1C4B7E2"}`,
      pdf_download_url: `/reports/${att.attempt_id}/pdf`,
      breakdown: att.questions.map((q) => {
        const fullQ = db.questions.find((fq) => fq.id === q.question_id);
        const ans = att.saved_answers.find((sa) => sa.question_id === q.question_id);
        const g = att.grades[q.question_id];
        const awarded = g
          ? g.awarded_marks
          : q.question_type === "written"
          ? 0
          : calcObjectiveMarks(q, fullQ, ans);
        return {
          question_id: q.question_id,
          order: q.order,
          topic: q.topic,
          difficulty: q.difficulty,
          question_type: q.question_type,
          prompt: q.prompt,
          options: q.options,
          correct_option_ids: fullQ?.correct_option_ids ?? [],
          selected_option_ids: ans?.selected_option_ids ?? [],
          written_text: ans?.written_text ?? null,
          marks: q.marks,
          awarded_marks: awarded,
          feedback: g?.feedback ?? null,
        };
      }),
    };
  },

  getMockPdfText(attemptId: string): string {
    const res = this.getResult(attemptId);
    return buildMinimalPdf([
      "ExamCore - OFFICIAL EXAMINATION PERFORMANCE REPORT",
      `Examination: ${res.exam_title}`,
      `Candidate: ${res.candidate_name} (${res.candidate_email})`,
      `Attempt ID: ${res.attempt_id}`,
      `Submitted (UTC): ${res.submitted_at}`,
      `Score: ${res.total_score} / ${res.max_score} (${res.percentage}%)  Grade: ${res.grade}`,
      `Objective Marks: ${res.objective_score}  Manual Marks: ${res.manual_score}`,
      `Verification Code: ${res.verification_code}`,
      "Verify Online: /verify/" + res.verification_code,
    ]);
  },

  getAnalytics(examId: string): AnalyticsResponse {
    const db = loadDB();
    const exam = db.exams.find((e) => e.id === examId);
    if (!exam) throw new Error("Exam not found");

    return {
      exam_id: exam.id,
      exam_title: exam.title,
      total_submissions: 14,
      average_score: 19.4,
      median_score: 20.0,
      min_score: 11.5,
      max_score: 24.5,
      max_possible_score: exam.total_marks || 25.0,
      pass_rate_percentage: 85.7,
      score_distribution: [
        { bin: "0-20%", range: "0-5", count: 0 },
        { bin: "21-40%", range: "6-10", count: 0 },
        { bin: "41-60%", range: "11-15", count: 2 },
        { bin: "61-80%", range: "16-20", count: 7 },
        { bin: "81-100%", range: "21-25", count: 5 },
      ],
      topic_performance: [
        { topic: "Algorithms", accuracy_rate_percentage: 82.5, average_marks: 1.65 },
        { topic: "Databases", accuracy_rate_percentage: 74.0, average_marks: 2.22 },
        { topic: "Networks", accuracy_rate_percentage: 68.5, average_marks: 2.05 },
        { topic: "Distributed Systems", accuracy_rate_percentage: 78.0, average_marks: 3.9 },
      ],
      question_analytics: exam.question_ids.map((qid, idx) => {
        const q = db.questions.find((item) => item.id === qid) ?? db.questions[0];
        const acc = Math.max(35, 88 - idx * 9);
        const skip = Math.min(28, 4 + idx * 4);
        return {
          question_id: q.id,
          order: idx + 1,
          prompt: q.prompt,
          topic: q.topic,
          question_type: q.question_type,
          configured_difficulty: q.difficulty,
          observed_difficulty: acc > 75 ? "easy" : acc > 50 ? "medium" : "hard",
          empirical_difficulty_index: Math.round((acc / 100) * 100) / 100,
          total_appearances: 14,
          skip_count: Math.round((skip / 100) * 14),
          skip_rate_percentage: skip,
          correct_count: Math.round((acc / 100) * 14),
          accuracy_rate_percentage: acc,
          average_awarded_marks: Math.round(q.marks * (acc / 100) * 100) / 100,
          max_marks: q.marks,
          most_common_wrong_option: q.options[1]?.text ?? null,
        };
      }),
    };
  },

  importMock(type: "users" | "questions", text: string, fileName = ""): ImportResponse {
    const isPdf =
      fileName.toLowerCase().endsWith(".pdf") || text.trimStart().startsWith("%PDF");
    const isJson =
      fileName.toLowerCase().endsWith(".json") || text.trimStart().startsWith("[");
    const db = loadDB();

    // PDF Verification & Import
    if (isPdf) {
      if (!text.trimStart().startsWith("%PDF-")) {
        return {
          imported_count: 0,
          failed_count: 1,
          errors: [
            {
              row: 1,
              field: "pdf_signature",
              reason: "Invalid or corrupted PDF file signature (missing %PDF- header).",
              message: "Invalid or corrupted PDF file signature (missing %PDF- header).",
            },
          ],
        };
      }

      // Extract plain-text CSV-like lines or PDF text literals if present
      const rawLines = text
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter((l) => l.includes(",") && !l.startsWith("%") && !l.includes("obj"));

      if (rawLines.length > 1) {
        return this.importMock(type, rawLines.join("\n"), "extracted.csv");
      }

      // Valid binary/compressed PDF: register verified extracted record
      if (type === "questions") {
        db.questions.unshift({
          id: `qst_pdf_${Date.now()}`,
          topic: "Algorithms",
          difficulty: "medium",
          question_type: "written",
          prompt: `Imported & Verified from PDF (${fileName || "document.pdf"}): Analyze the time and space trade-offs described in the uploaded assessment.`,
          options: [],
          correct_option_ids: [],
          marks: 5,
          negative_marks: 0,
          marking_scheme: "exact",
          created_at: nowIso(),
        });
      } else {
        db.users.push({
          id: `usr_pdf_${Date.now()}`,
          email: `pdf_candidate_${Date.now().toString().slice(-4)}@exam.edu`,
          full_name: `Verified PDF Candidate`,
          role: "candidate",
          is_active: true,
          created_at: nowIso(),
        });
      }
      saveDB(db);
      return { imported_count: 1, failed_count: 0, errors: [] };
    }

    // JSON Array Import
    if (isJson) {
      try {
        const items = JSON.parse(text);
        if (!Array.isArray(items) || items.length === 0) {
          throw new Error("JSON must be a non-empty array.");
        }
        let imported = 0;
        const errors: ImportResponse["errors"] = [];
        items.forEach((item, idx) => {
          const rowNum = idx + 1;
          if (type === "questions") {
            if (!["easy", "medium", "hard"].includes(item.difficulty)) {
              const msg = `Invalid difficulty '${item.difficulty}'. Allowed values: easy, medium, hard.`;
              errors.push({ row: rowNum, field: "difficulty", reason: msg, message: msg });
              return;
            }
            if (!item.prompt) {
              const msg = "Prompt cannot be empty.";
              errors.push({ row: rowNum, field: "prompt", reason: msg, message: msg });
              return;
            }
            db.questions.unshift({
              id: `qst_json_${Date.now()}_${idx}`,
              topic: item.topic || "Algorithms",
              difficulty: item.difficulty,
              question_type: item.question_type || "single_mcq",
              prompt: item.prompt,
              options: item.options || [],
              correct_option_ids: item.correct_option_ids || [],
              marks: Number(item.marks) || 2,
              negative_marks: Number(item.negative_marks) || 0,
              marking_scheme: item.marking_scheme || "exact",
              created_at: nowIso(),
            });
            imported++;
          } else {
            if (!item.email || !String(item.email).includes("@")) {
              const msg = `Invalid email '${item.email}'.`;
              errors.push({ row: rowNum, field: "email", reason: msg, message: msg });
              return;
            }
            if (db.users.some((u) => u.email.toLowerCase() === String(item.email).toLowerCase())) {
              const msg = `Duplicate email '${item.email}'.`;
              errors.push({ row: rowNum, field: "email", reason: msg, message: msg });
              return;
            }
            db.users.push({
              id: `usr_json_${Date.now()}_${idx}`,
              email: item.email,
              full_name: item.full_name || "Imported User",
              role: ["admin", "examiner", "candidate"].includes(item.role)
                ? item.role
                : "candidate",
              is_active: true,
              created_at: nowIso(),
            });
            imported++;
          }
        });
        saveDB(db);
        return { imported_count: imported, failed_count: errors.length, errors };
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Invalid JSON file.";
        return {
          imported_count: 0,
          failed_count: 1,
          errors: [{ row: 1, field: "json", reason: msg, message: msg }],
        };
      }
    }

    const lines = text.trim().split(/\r?\n/);
    if (lines.length <= 1) {
      return {
        imported_count: 0,
        failed_count: 1,
        errors: [
          {
            row: 1,
            field: "file",
            reason: "File has no data rows.",
            message: "File has no data rows.",
          },
        ],
      };
    }
    let imported = 0;
    const errors: ImportResponse["errors"] = [];

    for (let i = 1; i < lines.length; i++) {
      const cols = lines[i].split(",").map((c) => c.trim());
      if (type === "questions") {
        const [topic, diff, qtype, prompt, marksStr, negStr, opt1, opt2, opt3, opt4, corr] = cols;
        if (!["easy", "medium", "hard"].includes(diff)) {
          const msg = `Invalid difficulty '${diff}'. Allowed values: easy, medium, hard.`;
          errors.push({ row: i + 1, field: "difficulty", reason: msg, message: msg });
          continue;
        }
        if (!prompt) {
          const msg = "Prompt cannot be empty.";
          errors.push({ row: i + 1, field: "prompt", reason: msg, message: msg });
          continue;
        }
        const opts = [opt1, opt2, opt3, opt4]
          .filter(Boolean)
          .map((t, idx) => ({ id: `opt_${idx + 1}`, text: t }));
        db.questions.unshift({
          id: `qst_imp_${Date.now()}_${i}`,
          topic: topic || "General",
          difficulty: diff as Question["difficulty"],
          question_type: (qtype as Question["question_type"]) || "single_mcq",
          prompt,
          options: opts,
          correct_option_ids: corr ? corr.split("|").map((c) => (c.startsWith("opt_") ? c : `opt_${c}`)) : ["opt_1"],
          marks: Number(marksStr) || 2,
          negative_marks: Number(negStr) || 0,
          marking_scheme: "exact",
          created_at: nowIso(),
        });
        imported++;
      } else {
        const [email, fullName, role] = cols;
        if (!email || !email.includes("@")) {
          const msg = `Invalid email '${email}'.`;
          errors.push({ row: i + 1, field: "email", reason: msg, message: msg });
          continue;
        }
        if (db.users.some((u) => u.email.toLowerCase() === email.toLowerCase())) {
          const msg = `Duplicate email '${email}'.`;
          errors.push({ row: i + 1, field: "email", reason: msg, message: msg });
          continue;
        }
        db.users.push({
          id: `usr_imp_${Date.now()}_${i}`,
          email,
          full_name: fullName || "Imported User",
          role: (["admin", "examiner", "candidate"].includes(role) ? role : "candidate") as User["role"],
          is_active: true,
          created_at: nowIso(),
        });
        imported++;
      }
    }
    saveDB(db);
    return { imported_count: imported, failed_count: errors.length, errors };
  },

  verifyCode(code: string): VerifyResponse {
    const db = loadDB();
    const att = db.attempts.find(
      (a) => a.verification_code?.toUpperCase() === code.trim().toUpperCase()
    );
    if (!att) {
      return {
        valid: false,
        verification_code: code,
        message: "Verification code not found or record does not exist.",
      };
    }
    const user = db.users.find((u) => u.id === att.candidate_id);
    const exam = db.exams.find((e) => e.id === att.exam_id);
    const pct = att.max_score > 0 ? Math.round((att.total_score / att.max_score) * 1000) / 10 : 0;
    const masked = maskName(user?.full_name || "Alice Smith");
    return {
      valid: true,
      verification_code: att.verification_code!,
      candidate_masked_name: masked,
      masked_candidate_name: masked,
      exam_title: exam?.title ?? "Examination",
      total_score: att.total_score,
      max_score: att.max_score,
      percentage: pct,
      grade: calcGrade(pct),
      issued_at: att.submitted_at || nowIso(),
      status: "Verified Authentic Record",
    };
  },
};
