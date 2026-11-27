"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import {
  Announcement,
  AttemptWorkspaceResponse,
  IncidentEventInput,
  SavedAnswer,
  SyncAnswerInput,
} from "@/lib/types";
import ScratchpadDrawer from "@/components/exam/ScratchpadDrawer";
import {
  Clock,
  Wifi,
  WifiOff,
  CheckCircle2,
  Bookmark,
  PenTool,
  Send,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
  Megaphone,
  Loader2,
  FlaskConical,
  Sun,
  Moon,
  BookOpen,
  Type,
  Columns,
  X,
} from "lucide-react";

type ThemeMode = "light" | "sepia" | "dark";
type FontSizeMode = "normal" | "large" | "xl";
type LayoutMode = "split" | "focused";

const THEME_CLASSES: Record<ThemeMode, string> = {
  light: "bg-[#F0F6FF] text-slate-900",
  sepia: "bg-[#FBF7EE] text-[#3B2F2F]",
  dark: "bg-slate-950 text-slate-100",
};

const HEADER_CLASSES: Record<ThemeMode, string> = {
  light: "bg-[#1E3A8A] border-blue-900 text-white",
  sepia: "bg-[#EFE6D2] border-[#DED0B6] text-[#3B2F2F]",
  dark: "bg-slate-900 border-slate-700 text-slate-100",
};

const CARD_CLASSES: Record<ThemeMode, string> = {
  light: "bg-gradient-to-br from-white to-blue-50/50 border-blue-200 text-slate-900",
  sepia: "bg-[#FFFDF7] border-[#E6DCC6] text-[#3B2F2F]",
  dark: "bg-slate-900 border-slate-700 text-slate-100",
};

const FONT_CLASSES: Record<FontSizeMode, string> = {
  normal: "text-base",
  large: "text-lg",
  xl: "text-xl",
};

export default function ExamWorkspacePage() {
  const params = useParams();
  const router = useRouter();
  const attemptId = params.attemptId as string;

  const [workspace, setWorkspace] = useState<AttemptWorkspaceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentIdx, setCurrentIdx] = useState(0);

  const [answers, setAnswers] = useState<Record<string, SavedAnswer>>({});
  const [pendingIds, setPendingIds] = useState<Set<string>>(new Set());
  const [incidentQueue, setIncidentQueue] = useState<IncidentEventInput[]>([]);

  const serverOffsetRef = useRef<number>(0);
  const [remainingSeconds, setRemainingSeconds] = useState<number>(0);
  const autoSubmittedRef = useRef(false);

  const queueStorageKey = `examcore_offline_queue_${attemptId}`;
  const prefsStorageKey = "examcore_workspace_prefs";

  const loadSavedPrefs = (): Partial<{
    theme: ThemeMode;
    fontSize: FontSizeMode;
    layout: LayoutMode;
  }> => {
    if (typeof window === "undefined") return {};
    try {
      const raw = localStorage.getItem(prefsStorageKey);
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  };

  const [isOnline, setIsOnline] = useState(() =>
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const [simulateOffline, setSimulateOffline] = useState(false);
  const [syncStatus, setSyncStatus] = useState<"synced" | "saving" | "offline">("synced");
  const effectiveOnline = isOnline && !simulateOffline;
  const displaySyncStatus = !effectiveOnline ? "offline" : syncStatus;

  const [theme, setTheme] = useState<ThemeMode>(() => loadSavedPrefs().theme || "light");
  const [fontSize, setFontSize] = useState<FontSizeMode>(
    () => loadSavedPrefs().fontSize || "normal"
  );
  const [layout, setLayout] = useState<LayoutMode>(() => loadSavedPrefs().layout || "split");

  const [scratchpadOpen, setScratchpadOpen] = useState(false);
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [dismissedAnnIds, setDismissedAnnIds] = useState<Set<string>>(new Set());
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const updatePrefs = (next: Partial<{ theme: ThemeMode; fontSize: FontSizeMode; layout: LayoutMode }>) => {
    const merged = { theme, fontSize, layout, ...next };
    if (next.theme) setTheme(next.theme);
    if (next.fontSize) setFontSize(next.fontSize);
    if (next.layout) setLayout(next.layout);
    localStorage.setItem(prefsStorageKey, JSON.stringify(merged));
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const data = await api.getAttempt(attemptId);
        if (data.status !== "in_progress") {
          router.replace(`/candidate/results/${attemptId}`);
          return;
        }
        setWorkspace(data);
        setAnnouncements(data.active_announcements || []);

        const serverNowMs = new Date(data.server_now).getTime();
        serverOffsetRef.current = serverNowMs - Date.now();
        const rem = Math.max(
          0,
          Math.floor((new Date(data.expires_at).getTime() - serverNowMs) / 1000)
        );
        setRemainingSeconds(rem);

        const map: Record<string, SavedAnswer> = {};
        for (const sa of data.saved_answers || []) {
          map[sa.question_id] = sa;
        }
        const pendingSet = new Set<string>();
        try {
          const rawQ = localStorage.getItem(queueStorageKey);
          if (rawQ) {
            const localQ: Record<string, SyncAnswerInput> = JSON.parse(rawQ);
            for (const qid of Object.keys(localQ)) {
              map[qid] = {
                question_id: qid,
                selected_option_ids: localQ[qid].selected_option_ids,
                written_text: localQ[qid].written_text,
                is_marked_for_review: localQ[qid].is_marked_for_review,
              };
              pendingSet.add(qid);
            }
          }
        } catch {
          // ignore
        }
        setAnswers(map);
        setPendingIds(pendingSet);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load exam workspace");
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [attemptId, queueStorageKey, router]);

  const persistOfflineQueue = useCallback(
    (ansMap: Record<string, SavedAnswer>, qIds: Set<string>) => {
      const payload: Record<string, SyncAnswerInput> = {};
      qIds.forEach((qid) => {
        const a = ansMap[qid];
        if (a) {
          payload[qid] = {
            question_id: qid,
            selected_option_ids: a.selected_option_ids,
            written_text: a.written_text,
            is_marked_for_review: a.is_marked_for_review,
            client_timestamp: new Date().toISOString(),
          };
        }
      });
      localStorage.setItem(queueStorageKey, JSON.stringify(payload));
    },
    [queueStorageKey]
  );

  const flushSync = useCallback(
    async (
      customAnswers?: Record<string, SavedAnswer>,
      customPending?: Set<string>,
      extraIncidents?: IncidentEventInput[]
    ) => {
      if (!effectiveOnline || !workspace) {
        setSyncStatus("offline");
        return;
      }

      const activeAns = customAnswers ?? answers;
      const activePend = customPending ?? pendingIds;
      const incidentsToSend = [...incidentQueue, ...(extraIncidents ?? [])];

      const answersPayload: SyncAnswerInput[] = [];
      activePend.forEach((qid) => {
        const a = activeAns[qid];
        if (a) {
          answersPayload.push({
            question_id: qid,
            selected_option_ids: a.selected_option_ids,
            written_text: a.written_text,
            is_marked_for_review: a.is_marked_for_review,
            client_timestamp: new Date().toISOString(),
          });
        }
      });

      setSyncStatus("saving");
      try {
        const res = await api.syncAttempt(attemptId, {
          client_timestamp: new Date().toISOString(),
          answers: answersPayload,
          incident_events: incidentsToSend,
        });

        const sNow = new Date(res.server_now).getTime();
        serverOffsetRef.current = sNow - Date.now();

        if (res.status !== "in_progress") {
          router.replace(`/candidate/results/${attemptId}`);
          return;
        }

        setAnnouncements(res.active_announcements || []);
        setPendingIds(new Set());
        setIncidentQueue([]);
        localStorage.removeItem(queueStorageKey);
        setSyncStatus("synced");
      } catch {
        setSyncStatus("offline");
      }
    },
    [
      effectiveOnline,
      workspace,
      answers,
      pendingIds,
      incidentQueue,
      attemptId,
      queueStorageKey,
      router,
    ]
  );

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      setIncidentQueue((prev) => [
        ...prev,
        {
          type: "offline_reconnect",
          event_type: "offline_reconnect",
          timestamp: new Date().toISOString(),
          details: "Network connectivity restored; flushing locally queued answers.",
        },
      ]);
    };
    const onOffline = () => {
      setIsOnline(false);
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  const prevOnlineRef = useRef(effectiveOnline);
  useEffect(() => {
    if (!prevOnlineRef.current && effectiveOnline) {
      const reconnectEvent: IncidentEventInput = {
        type: "offline_reconnect",
        event_type: "offline_reconnect",
        timestamp: new Date().toISOString(),
        details: `Connection restored. Flushing ${pendingIds.size} queued answer(s).`,
      };
      void flushSync(undefined, undefined, [reconnectEvent]);
    }
    prevOnlineRef.current = effectiveOnline;
  }, [effectiveOnline, flushSync, pendingIds.size]);

  useEffect(() => {
    if (!workspace) return;
    const timer = setInterval(() => {
      if (effectiveOnline) {
        flushSync();
      }
    }, 12000);
    return () => clearInterval(timer);
  }, [workspace, effectiveOnline, flushSync]);

  useEffect(() => {
    const onVisibility = () => {
      if (document.hidden) {
        setIncidentQueue((prev) => [
          ...prev,
          {
            type: "tab_hidden",
            event_type: "tab_hidden",
            timestamp: new Date().toISOString(),
            details: "Tab visibility hidden during active attempt.",
          },
        ]);
      }
    };
    const onBlur = () => {
      setIncidentQueue((prev) => [
        ...prev,
        {
          type: "window_blur",
          event_type: "window_blur",
          timestamp: new Date().toISOString(),
          details: "Browser window lost focus.",
        },
      ]);
    };
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onBlur);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("blur", onBlur);
    };
  }, []);

  const isSandbox = Boolean(workspace?.is_sandbox);

  const handleFinalSubmit = useCallback(async () => {
    if (submitting) return;
    setSubmitting(true);
    try {
      const allAnswers: SyncAnswerInput[] = Object.values(answers).map((a) => ({
        question_id: a.question_id,
        selected_option_ids: a.selected_option_ids,
        written_text: a.written_text,
        is_marked_for_review: a.is_marked_for_review,
        client_timestamp: new Date().toISOString(),
      }));
      await api.submitAttempt(attemptId, allAnswers);
      localStorage.removeItem(queueStorageKey);
      if (isSandbox) {
        router.push("/examiner");
      } else {
        router.push(`/candidate/results/${attemptId}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit attempt");
      setSubmitting(false);
    }
  }, [submitting, answers, attemptId, queueStorageKey, isSandbox, router]);

  useEffect(() => {
    if (!workspace) return;
    const interval = setInterval(() => {
      const adjustedNow = Date.now() + serverOffsetRef.current;
      const rem = Math.max(
        0,
        Math.floor((new Date(workspace.expires_at).getTime() - adjustedNow) / 1000)
      );
      setRemainingSeconds(rem);
      if (rem === 0 && !autoSubmittedRef.current) {
        autoSubmittedRef.current = true;
        handleFinalSubmit();
      }
    }, 1000);
    return () => clearInterval(interval);
  }, [workspace, handleFinalSubmit]);

  const updateAnswer = (
    questionId: string,
    patch: Partial<SavedAnswer>,
    immediateSync = true
  ) => {
    const existing = answers[questionId] || {
      question_id: questionId,
      selected_option_ids: [],
      written_text: null,
      is_marked_for_review: false,
    };
    const updated: SavedAnswer = { ...existing, ...patch };
    const nextMap = { ...answers, [questionId]: updated };
    const nextPending = new Set(pendingIds);
    nextPending.add(questionId);

    setAnswers(nextMap);
    setPendingIds(nextPending);
    persistOfflineQueue(nextMap, nextPending);

    if (effectiveOnline && immediateSync) {
      flushSync(nextMap, nextPending);
    } else if (!effectiveOnline) {
      setSyncStatus("offline");
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F0F6FF]">
        <div className="text-center">
          <Loader2 className="mx-auto h-9 w-9 animate-spin text-[#1E3A8A]" />
          <p className="mt-3 text-sm font-medium text-slate-600">
            Loading synchronized examination workspace...
          </p>
        </div>
      </div>
    );
  }

  if (error || !workspace) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F0F6FF] p-4">
        <div className="max-w-md rounded-xl border border-rose-200 bg-white p-6 text-center shadow-sm">
          <AlertTriangle className="mx-auto h-10 w-10 text-rose-600" />
          <h2 className="mt-3 text-lg font-bold text-slate-900">Unable to Open Attempt</h2>
          <p className="mt-1 text-sm text-slate-600">{error || "Attempt not found."}</p>
          <button
            onClick={() => router.push("/candidate")}
            className="mt-4 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white"
          >
            Return to Dashboard
          </button>
        </div>
      </div>
    );
  }

  const currentQ = workspace.questions[currentIdx];
  const currentAns = answers[currentQ?.question_id] || {
    question_id: currentQ?.question_id,
    selected_option_ids: [],
    written_text: null,
    is_marked_for_review: false,
  };

  const formatTime = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };

  const isAnswered = (qid: string) => {
    const a = answers[qid];
    if (!a) return false;
    return (
      a.selected_option_ids.length > 0 ||
      (a.written_text !== null && a.written_text.trim().length > 0)
    );
  };

  const answeredCount = workspace.questions.filter((q) => isAnswered(q.question_id)).length;
  const markedCount = workspace.questions.filter(
    (q) => answers[q.question_id]?.is_marked_for_review
  ).length;
  const unansweredCount = workspace.questions.length - answeredCount;

  const visibleAnnouncements = announcements.filter((a) => !dismissedAnnIds.has(a.id));
  const isBlueHeader = theme === "light";

  return (
    <div className={`min-h-screen flex flex-col transition-colors ${THEME_CLASSES[theme]}`}>
      {/* Sandbox Banner */}
      {workspace.is_sandbox && (
        <div className="flex items-center justify-between bg-amber-400 px-4 py-2 text-xs font-bold text-slate-950">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4" />
            SANDBOX PREVIEW MODE — Responses will not affect real examination statistics
          </div>
          <button
            onClick={() => router.push("/examiner")}
            className="rounded bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Exit Sandbox
          </button>
        </div>
      )}

      {/* Top Exam Header (Blue in Institutional Light mode) */}
      <header className={`sticky top-0 z-30 border-b px-4 py-3 shadow-sm ${HEADER_CLASSES[theme]}`}>
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-base font-bold leading-tight">{workspace.exam_title}</h1>
            <p className={`text-xs ${isBlueHeader ? "text-blue-200" : "opacity-70"}`}>
              Question {currentIdx + 1} of {workspace.questions.length} · Total{" "}
              {workspace.total_marks} Marks
            </p>
          </div>

          {/* Center Controls: Accessibility + Offline Demo Toggle */}
          <div className="flex flex-wrap items-center gap-2">
            <div
              className={`flex items-center rounded-lg border p-0.5 text-xs ${
                isBlueHeader ? "border-white/25 bg-white/10" : "border-slate-300/60"
              }`}
            >
              <Type className="mx-1.5 h-3.5 w-3.5 opacity-80" />
              {(["normal", "large", "xl"] as FontSizeMode[]).map((fs) => (
                <button
                  key={fs}
                  onClick={() => updatePrefs({ fontSize: fs })}
                  className={`rounded px-2 py-1 font-semibold uppercase ${
                    fontSize === fs
                      ? isBlueHeader
                        ? "bg-white text-[#1E3A8A]"
                        : "bg-[#1E3A8A] text-white"
                      : "opacity-80 hover:opacity-100"
                  }`}
                >
                  {fs === "normal" ? "A" : fs === "large" ? "A+" : "A++"}
                </button>
              ))}
            </div>

            <div
              className={`flex items-center rounded-lg border p-0.5 ${
                isBlueHeader ? "border-white/25 bg-white/10" : "border-slate-300/60"
              }`}
            >
              <button
                onClick={() => updatePrefs({ theme: "light" })}
                className={`rounded p-1.5 ${
                  theme === "light" ? "bg-white text-[#1E3A8A]" : "opacity-80"
                }`}
                title="Institutional Light"
              >
                <Sun className="h-3.5 w-3.5" />
              </button>
              <button
                onClick={() => updatePrefs({ theme: "sepia" })}
                className={`rounded p-1.5 ${
                  theme === "sepia" ? "bg-[#1E3A8A] text-white" : "opacity-80"
                }`}
                title="Warm Sepia"
              >
                <BookOpen className="h-3.5 w-3.5" />
              </button>
              <button
                onClick={() => updatePrefs({ theme: "dark" })}
                className={`rounded p-1.5 ${
                  theme === "dark" ? "bg-[#1E3A8A] text-white" : "opacity-80"
                }`}
                title="High-Contrast Dark"
              >
                <Moon className="h-3.5 w-3.5" />
              </button>
            </div>

            <button
              onClick={() =>
                updatePrefs({ layout: layout === "split" ? "focused" : "split" })
              }
              className={`hidden lg:inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                isBlueHeader
                  ? "border-white/25 bg-white/10 text-white hover:bg-white/20"
                  : "border-slate-300/60"
              }`}
              title="Toggle Split vs Focused Single-Column"
            >
              <Columns className="h-3.5 w-3.5" />
              {layout === "split" ? "Split" : "Focused"}
            </button>

            <button
              onClick={() => setScratchpadOpen(true)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold ${
                isBlueHeader
                  ? "border-white/30 bg-white text-[#1E3A8A] hover:bg-blue-50"
                  : "border-indigo-300 bg-indigo-50 text-[#1E3A8A] hover:bg-indigo-100"
              }`}
            >
              <PenTool className="h-3.5 w-3.5" />
              Scratchpad
            </button>

            <button
              onClick={() => setSimulateOffline((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                simulateOffline
                  ? "border-rose-300 bg-rose-500 text-white"
                  : isBlueHeader
                  ? "border-white/25 bg-white/10 text-white hover:bg-white/20"
                  : "border-slate-300/60 opacity-80 hover:opacity-100"
              }`}
              title="Simulate network drop for offline queue demonstration"
            >
              {simulateOffline ? <WifiOff className="h-3.5 w-3.5" /> : <Wifi className="h-3.5 w-3.5" />}
              {simulateOffline ? "Go Online" : "Sim Offline"}
            </button>
          </div>

          {/* Right: Sync Badge + Server Timer + Submit */}
          <div className="flex items-center gap-3">
            <div
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                displaySyncStatus === "synced"
                  ? "bg-emerald-100 text-emerald-800"
                  : displaySyncStatus === "saving"
                  ? "bg-blue-100 text-[#1E3A8A]"
                  : "bg-amber-100 text-amber-900"
              }`}
            >
              {displaySyncStatus === "synced" && (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5" /> Synced
                </>
              )}
              {displaySyncStatus === "saving" && (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Saving...
                </>
              )}
              {displaySyncStatus === "offline" && (
                <>
                  <WifiOff className="h-3.5 w-3.5" /> Offline — Queued ({pendingIds.size})
                </>
              )}
            </div>

            <div
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 font-mono text-sm font-bold ${
                remainingSeconds < 120
                  ? "border-rose-300 bg-rose-100 text-rose-800 animate-pulse"
                  : isBlueHeader
                  ? "border-white/25 bg-white/15 text-white"
                  : "border-slate-300 bg-slate-100 text-slate-900"
              }`}
            >
              <Clock className="h-4 w-4" />
              {formatTime(remainingSeconds)}
            </div>

            <button
              onClick={() => setReviewModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600 shadow-xs"
            >
              <Send className="h-3.5 w-3.5" />
              Finish &amp; Submit
            </button>
          </div>
        </div>
      </header>

      {/* Live Announcements Banner */}
      {visibleAnnouncements.length > 0 && (
        <div className="bg-blue-800 px-4 py-2.5 text-white border-b border-blue-700">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 text-xs sm:text-sm">
            <div className="flex items-center gap-2">
              <Megaphone className="h-4 w-4 shrink-0 text-amber-300" />
              <span className="font-semibold">Examiner Announcement:</span>
              <span>{visibleAnnouncements[0].message}</span>
            </div>
            <button
              onClick={() =>
                setDismissedAnnIds((prev) => new Set(prev).add(visibleAnnouncements[0].id))
              }
              className="rounded p-1 hover:bg-white/10"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main Content */}
      <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
        <div
          className={`grid gap-6 ${
            layout === "split" ? "lg:grid-cols-12" : "max-w-3xl mx-auto"
          }`}
        >
          {/* Question Card */}
          <div className={layout === "split" ? "lg:col-span-8" : ""}>
            {currentQ && (
              <div className={`rounded-2xl border p-6 shadow-xs ${CARD_CLASSES[theme]}`}>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-blue-100 pb-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-blue-100 px-2.5 py-0.5 text-xs font-bold text-[#1E3A8A]">
                      Q{currentIdx + 1}
                    </span>
                    <span className="rounded bg-sky-50 border border-sky-200 px-2.5 py-0.5 text-xs font-semibold text-sky-900">
                      {currentQ.topic}
                    </span>
                    <span className="text-xs font-medium capitalize opacity-75">
                      {currentQ.difficulty} · {currentQ.question_type.replace("_", " ")}
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-xs font-semibold">
                      +{currentQ.marks} Marks
                      {currentQ.negative_marks > 0 ? ` (-${currentQ.negative_marks})` : ""}
                    </span>
                    <button
                      onClick={() =>
                        updateAnswer(currentQ.question_id, {
                          is_marked_for_review: !currentAns.is_marked_for_review,
                        })
                      }
                      className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                        currentAns.is_marked_for_review
                          ? "border-amber-400 bg-amber-100 text-amber-900"
                          : "border-blue-200 bg-white/80 opacity-85 hover:opacity-100"
                      }`}
                    >
                      <Bookmark className="h-3.5 w-3.5" />
                      {currentAns.is_marked_for_review ? "Marked" : "Mark for Review"}
                    </button>
                  </div>
                </div>

                <div className={`mt-5 font-medium leading-relaxed ${FONT_CLASSES[fontSize]}`}>
                  {currentQ.prompt}
                </div>

                <div className="mt-6 space-y-3">
                  {currentQ.question_type === "single_mcq" &&
                    currentQ.options.map((opt) => {
                      const selected = currentAns.selected_option_ids.includes(opt.id);
                      return (
                        <label
                          key={opt.id}
                          className={`flex cursor-pointer items-center gap-3 rounded-xl border p-4 transition-all ${
                            selected
                              ? "border-[#1E3A8A] bg-blue-100/70 ring-1 ring-[#1E3A8A]"
                              : "border-blue-200/80 bg-white/80 hover:border-blue-400 hover:bg-blue-50/60"
                          }`}
                        >
                          <input
                            type="radio"
                            name={`q_${currentQ.question_id}`}
                            checked={selected}
                            onChange={() =>
                              updateAnswer(currentQ.question_id, {
                                selected_option_ids: [opt.id],
                              })
                            }
                            className="h-4 w-4 accent-[#1E3A8A]"
                          />
                          <span className={FONT_CLASSES[fontSize]}>{opt.text}</span>
                        </label>
                      );
                    })}

                  {currentQ.question_type === "multi_select" &&
                    currentQ.options.map((opt) => {
                      const selected = currentAns.selected_option_ids.includes(opt.id);
                      return (
                        <label
                          key={opt.id}
                          className={`flex cursor-pointer items-center gap-3 rounded-xl border p-4 transition-all ${
                            selected
                              ? "border-[#1E3A8A] bg-blue-100/70 ring-1 ring-[#1E3A8A]"
                              : "border-blue-200/80 bg-white/80 hover:border-blue-400 hover:bg-blue-50/60"
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={selected}
                            onChange={() => {
                              const prev = currentAns.selected_option_ids;
                              const next = prev.includes(opt.id)
                                ? prev.filter((id) => id !== opt.id)
                                : [...prev, opt.id];
                              updateAnswer(currentQ.question_id, {
                                selected_option_ids: next,
                              });
                            }}
                            className="h-4 w-4 accent-[#1E3A8A]"
                          />
                          <span className={FONT_CLASSES[fontSize]}>{opt.text}</span>
                        </label>
                      );
                    })}

                  {currentQ.question_type === "written" && (
                    <div>
                      <textarea
                        rows={8}
                        value={currentAns.written_text || ""}
                        onChange={(e) =>
                          updateAnswer(
                            currentQ.question_id,
                            { written_text: e.target.value },
                            false
                          )
                        }
                        onBlur={() => flushSync()}
                        placeholder="Type your detailed response here..."
                        className={`w-full rounded-xl border border-blue-200 bg-white/90 p-4 focus:border-[#1E3A8A] focus:outline-none ${FONT_CLASSES[fontSize]}`}
                      />
                      <div className="mt-2 flex items-center justify-between text-xs opacity-70">
                        <span>
                          Words:{" "}
                          {(currentAns.written_text || "")
                            .trim()
                            .split(/\s+/)
                            .filter(Boolean).length}{" "}
                          · Characters: {(currentAns.written_text || "").length}
                        </span>
                        <button
                          type="button"
                          onClick={() => flushSync()}
                          className="font-semibold text-[#1E3A8A] hover:underline"
                        >
                          Save Written Draft
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                <div className="mt-8 flex items-center justify-between border-t border-blue-100 pt-4">
                  <button
                    type="button"
                    disabled={currentIdx === 0}
                    onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-blue-50 disabled:opacity-40"
                  >
                    <ChevronLeft className="h-4 w-4" /> Previous
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      updateAnswer(currentQ.question_id, {
                        selected_option_ids: [],
                        written_text: null,
                      })
                    }
                    className="text-xs font-semibold opacity-70 hover:opacity-100"
                  >
                    Clear Response
                  </button>
                  <button
                    type="button"
                    disabled={currentIdx === workspace.questions.length - 1}
                    onClick={() =>
                      setCurrentIdx((i) =>
                        Math.min(workspace.questions.length - 1, i + 1)
                      )
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-40"
                  >
                    Next <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Question Palette */}
          <div className={layout === "split" ? "lg:col-span-4" : ""}>
            <div className={`rounded-2xl border p-5 shadow-xs ${CARD_CLASSES[theme]}`}>
              <h2 className="text-sm font-bold">Question Navigation Palette</h2>
              <div className="mt-3 grid grid-cols-5 gap-2">
                {workspace.questions.map((q, idx) => {
                  const ans = isAnswered(q.question_id);
                  const marked = answers[q.question_id]?.is_marked_for_review;
                  const active = idx === currentIdx;

                  let badgeStyle =
                    "bg-blue-50 text-slate-700 border-blue-200";
                  if (ans && marked) {
                    badgeStyle =
                      "bg-emerald-500 text-white border-emerald-600 ring-2 ring-indigo-500";
                  } else if (ans) {
                    badgeStyle =
                      "bg-emerald-500 text-white border-emerald-600";
                  } else if (marked) {
                    badgeStyle =
                      "bg-amber-400 text-slate-900 border-amber-500";
                  }

                  return (
                    <button
                      key={q.question_id}
                      onClick={() => setCurrentIdx(idx)}
                      className={`h-10 rounded-lg border text-sm font-bold transition-transform ${badgeStyle} ${
                        active ? "scale-105 outline-2 outline-[#1E3A8A]" : ""
                      }`}
                    >
                      {idx + 1}
                    </button>
                  );
                })}
              </div>

              <div className="mt-5 grid grid-cols-2 gap-2 border-t border-blue-100 pt-4 text-xs">
                <div className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded bg-emerald-500" />
                  Answered ({answeredCount})
                </div>
                <div className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded bg-amber-400" />
                  Marked ({markedCount})
                </div>
                <div className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded border border-blue-200 bg-blue-50" />
                  Unanswered ({unansweredCount})
                </div>
                <div className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded bg-emerald-500 ring-2 ring-indigo-500" />
                  Ans + Marked
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>

      <ScratchpadDrawer
        attemptId={attemptId}
        open={scratchpadOpen}
        onClose={() => setScratchpadOpen(false)}
      />

      {/* Review & Submit Modal */}
      {reviewModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-md rounded-2xl border border-blue-200 bg-white p-6 text-slate-900 shadow-2xl">
            <h2 className="text-lg font-bold">Review &amp; Submit Examination</h2>
            <p className="mt-1 text-sm text-slate-600">
              Once submitted, you cannot modify your responses.
            </p>

            <div className="mt-4 space-y-2 rounded-xl border border-blue-100 bg-blue-50/60 p-4 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-600">Total Questions</span>
                <span className="font-bold">{workspace.questions.length}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-emerald-700 font-medium">Answered</span>
                <span className="font-bold text-emerald-700">{answeredCount}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-amber-700 font-medium">Marked for Review</span>
                <span className="font-bold text-amber-700">{markedCount}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-600">Unanswered</span>
                <span className="font-bold text-slate-800">{unansweredCount}</span>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setReviewModalOpen(false)}
                className="rounded-lg border border-blue-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-blue-50"
              >
                Return to Exam
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleFinalSubmit}
                className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Confirm Submission
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
