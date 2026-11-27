import { mockApi } from "./mockData";
import {
  AnalyticsResponse,
  Announcement,
  AttemptWorkspaceResponse,
  Exam,
  GradeItemInput,
  ImportResponse,
  LoginResponse,
  MonitorResponse,
  Question,
  ResultResponse,
  SubmissionItem,
  SubmitResponse,
  SyncRequest,
  SyncResponse,
  User,
  VerifyResponse,
} from "./types";

export function isLocalHostname(): boolean {
  if (typeof window === "undefined") return true;
  const h = window.location.hostname;
  return (
    h === "localhost" ||
    h === "127.0.0.1" ||
    h.startsWith("192.168.") ||
    h.startsWith("10.") ||
    h.endsWith(".local")
  );
}

export function getApiBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL;
  if (typeof window !== "undefined" && isLocalHostname()) {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }
  return "http://localhost:8000";
}

const TOKEN_KEY = "examcore_token";
const USER_KEY = "examcore_user";
const MOCK_MODE_KEY = "examcore_use_mock";

export function getUseMockData(): boolean {
  if (typeof window === "undefined") return false;
  const saved = localStorage.getItem(MOCK_MODE_KEY);
  if (saved !== null) return saved === "true";
  // On cloud deployments (e.g. *.vercel.app) without a separate NEXT_PUBLIC_API_URL,
  // use the stateful in-browser persistence engine immediately so requests never hang on port :8000
  if (!process.env.NEXT_PUBLIC_API_URL && !isLocalHostname()) {
    return true;
  }
  return false;
}

export function setUseMockData(val: boolean) {
  if (typeof window === "undefined") return;
  localStorage.setItem(MOCK_MODE_KEY, String(val));
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): User | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function saveAuth(token: string, user: User) {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  mockFallback: () => T | Promise<T>,
  requireAuth = true
): Promise<T> {
  if (getUseMockData()) {
    return await mockFallback();
  }

  const token = getToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (requireAuth && token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  try {
    const res = await fetch(`${getApiBaseUrl()}${path}`, {
      ...options,
      headers,
    });

    if (res.status === 401 && requireAuth) {
      // If using a mock token against a live backend, or expired token
      if (token?.startsWith("mock_jwt_")) {
        return await mockFallback();
      }
      clearAuth();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.href = "/login";
      }
      throw new Error("Session expired. Please sign in again.");
    }

    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (Array.isArray(errBody.detail)) {
          detail = errBody.detail
            .map((e: { loc?: (string | number)[]; msg?: string }) =>
              e?.msg
                ? `${e.loc?.length ? `${e.loc[e.loc.length - 1]}: ` : ""}${e.msg}`
                : JSON.stringify(e)
            )
            .join("; ");
        } else {
          detail = errBody.detail || errBody.message || detail;
        }
      } catch {
        // ignore json parse error
      }
      throw new Error(detail);
    }

    return (await res.json()) as T;
  } catch (err) {
    // Auto-fallback to mock data only on network/connection errors (backend offline)
    if (
      err instanceof TypeError ||
      (err instanceof Error && err.message.includes("Failed to fetch"))
    ) {
      return await mockFallback();
    }
    throw err;
  }
}

export const api = {
  // Auth
  async login(email: string, password: string): Promise<LoginResponse> {
    const res = await request<LoginResponse>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      },
      () => mockApi.login(email),
      false
    );
    saveAuth(res.access_token, res.user);
    return res;
  },

  async getMe(): Promise<User> {
    return request<User>("/auth/me", {}, () => mockApi.getMe());
  },

  // Admin & Users
  async getUsers(role?: string, search?: string): Promise<User[]> {
    const params = new URLSearchParams();
    if (role) params.set("role", role);
    if (search) params.set("search", search);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<User[]>(`/admin/users${qs}`, {}, () => mockApi.getUsers(role, search));
  },

  async getCandidates(): Promise<User[]> {
    return request<User[]>("/candidates", {}, () => mockApi.getUsers("candidate"));
  },

  async createUser(payload: {
    email: string;
    full_name: string;
    role: User["role"];
    password: string;
    is_active: boolean;
  }): Promise<User> {
    return request<User>(
      "/admin/users",
      { method: "POST", body: JSON.stringify(payload) },
      () => mockApi.createUser(payload)
    );
  },

  async updateUser(id: string, payload: Partial<User> & { password?: string }): Promise<User> {
    return request<User>(
      `/admin/users/${id}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      () => mockApi.updateUser(id, payload)
    );
  },

  async deleteUser(id: string): Promise<{ deleted: boolean; id: string }> {
    return request<{ deleted: boolean; id: string }>(
      `/admin/users/${id}`,
      { method: "DELETE" },
      () => mockApi.deleteUser(id)
    );
  },

  // Questions
  async getQuestions(filters?: {
    topic?: string;
    difficulty?: string;
    question_type?: string;
    search?: string;
  }): Promise<Question[]> {
    const params = new URLSearchParams();
    if (filters?.topic) params.set("topic", filters.topic);
    if (filters?.difficulty) params.set("difficulty", filters.difficulty);
    if (filters?.question_type) params.set("question_type", filters.question_type);
    if (filters?.search) params.set("search", filters.search);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<Question[]>(`/questions${qs}`, {}, () => mockApi.getQuestions(filters));
  },

  async createQuestion(payload: Omit<Question, "id" | "created_at">): Promise<Question> {
    return request<Question>(
      "/questions",
      { method: "POST", body: JSON.stringify(payload) },
      () => mockApi.createQuestion(payload)
    );
  },

  async updateQuestion(id: string, payload: Partial<Question>): Promise<Question> {
    return request<Question>(
      `/questions/${id}`,
      { method: "PUT", body: JSON.stringify(payload) },
      () => mockApi.updateQuestion(id, payload)
    );
  },

  async deleteQuestion(id: string): Promise<{ deleted: boolean; id: string }> {
    return request<{ deleted: boolean; id: string }>(
      `/questions/${id}`,
      { method: "DELETE" },
      () => mockApi.deleteQuestion(id)
    );
  },

  // Exams
  async getExams(): Promise<Exam[]> {
    return request<Exam[]>("/exams", {}, () => mockApi.getExams());
  },

  async getExam(id: string): Promise<Exam> {
    return request<Exam>(`/exams/${id}`, {}, () => mockApi.getExam(id));
  },

  async createExam(payload: Partial<Exam>): Promise<Exam> {
    return request<Exam>(
      "/exams",
      { method: "POST", body: JSON.stringify(payload) },
      () => mockApi.createExam(payload)
    );
  },

  async updateExam(id: string, payload: Partial<Exam>): Promise<Exam> {
    return request<Exam>(
      `/exams/${id}`,
      { method: "PUT", body: JSON.stringify(payload) },
      () => mockApi.updateExam(id, payload)
    );
  },

  async publishExam(id: string): Promise<Exam> {
    return request<Exam>(
      `/exams/${id}/publish`,
      { method: "POST" },
      () => mockApi.publishExam(id)
    );
  },

  async updateExamStatus(id: string, status: Exam["status"]): Promise<Exam> {
    return request<Exam>(
      `/exams/${id}/status`,
      { method: "POST", body: JSON.stringify({ status }) },
      () => mockApi.updateExamStatus(id, status)
    );
  },

  // Attempts & Workspace
  async startExam(examId: string, sandbox = false): Promise<AttemptWorkspaceResponse> {
    return request<AttemptWorkspaceResponse>(
      `/exams/${examId}/start?sandbox=${sandbox}`,
      { method: "POST" },
      () => mockApi.startExam(examId, sandbox)
    );
  },

  async getAttempt(attemptId: string): Promise<AttemptWorkspaceResponse> {
    return request<AttemptWorkspaceResponse>(
      `/attempts/${attemptId}`,
      {},
      () => mockApi.getAttempt(attemptId)
    );
  },

  async syncAttempt(attemptId: string, payload: SyncRequest): Promise<SyncResponse> {
    return request<SyncResponse>(
      `/attempts/${attemptId}/sync`,
      { method: "POST", body: JSON.stringify(payload) },
      () => mockApi.syncAttempt(attemptId, payload)
    );
  },

  async submitAttempt(
    attemptId: string,
    answers?: SyncRequest["answers"]
  ): Promise<SubmitResponse> {
    return request<SubmitResponse>(
      `/attempts/${attemptId}/submit`,
      { method: "POST", body: JSON.stringify(answers ? { answers } : {}) },
      () => mockApi.submitAttempt(attemptId, answers)
    );
  },

  // Monitoring & Announcements
  async getMonitor(examId: string): Promise<MonitorResponse> {
    return request<MonitorResponse>(
      `/exams/${examId}/monitor`,
      {},
      () => mockApi.getMonitor(examId)
    );
  },

  async postAnnouncement(examId: string, message: string): Promise<Announcement> {
    return request<Announcement>(
      `/exams/${examId}/announcements`,
      { method: "POST", body: JSON.stringify({ message }) },
      () => mockApi.postAnnouncement(examId, message)
    );
  },

  // Grading, Results & Analytics
  async getSubmissions(examId: string): Promise<SubmissionItem[]> {
    return request<SubmissionItem[]>(
      `/exams/${examId}/submissions`,
      {},
      () => mockApi.getSubmissions(examId)
    );
  },

  async gradeAttempt(attemptId: string, grades: GradeItemInput[]): Promise<SubmissionItem> {
    return request<SubmissionItem>(
      `/attempts/${attemptId}/grade`,
      { method: "POST", body: JSON.stringify({ grades }) },
      () => mockApi.gradeAttempt(attemptId, grades)
    );
  },

  async publishResults(examId: string) {
    return request<{
      exam_id: string;
      status: string;
      results_published: boolean;
      published_attempts_count: number;
      message: string;
    }>(
      `/exams/${examId}/publish-results`,
      { method: "POST" },
      () => mockApi.publishResults(examId)
    );
  },

  async getResult(attemptId: string): Promise<ResultResponse> {
    return request<ResultResponse>(
      `/attempts/${attemptId}/result`,
      {},
      () => mockApi.getResult(attemptId)
    );
  },

  async getAnalytics(examId: string): Promise<AnalyticsResponse> {
    return request<AnalyticsResponse>(
      `/exams/${examId}/analytics`,
      {},
      () => mockApi.getAnalytics(examId)
    );
  },

  // Bulk Import
  async importFile(type: "users" | "questions", file: File): Promise<ImportResponse> {
    const formData = new FormData();
    formData.append("file", file);
    const text = await file.text();
    return request<ImportResponse>(
      `/import/${type}`,
      { method: "POST", body: formData },
      () => mockApi.importMock(type, text, file.name)
    );
  },

  // Public Verification
  async verifyCode(code: string): Promise<VerifyResponse> {
    return request<VerifyResponse>(
      `/verify/${encodeURIComponent(code)}`,
      {},
      () => mockApi.verifyCode(code),
      false
    );
  },

  getPdfDownloadUrl(attemptId: string): string {
    const token = getToken();
    return `${getApiBaseUrl()}/reports/${attemptId}/pdf${token ? `?token=${encodeURIComponent(token)}` : ""}`;
  },

  async downloadPdfReport(attemptId: string): Promise<void> {
    if (typeof window === "undefined") return;
    let blob: Blob | null = null;

    if (!getUseMockData()) {
      const token = getToken();
      try {
        const res = await fetch(this.getPdfDownloadUrl(attemptId), {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (res.ok) {
          blob = await res.blob();
        }
      } catch (err) {
        if (
          !(err instanceof TypeError) &&
          !(err instanceof Error && err.message.includes("Failed to fetch"))
        ) {
          throw err;
        }
      }
    }

    if (!blob) {
      blob = new Blob([mockApi.getMockPdfText(attemptId)], {
        type: "application/pdf",
      });
    }

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Scorecard_${attemptId}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};
