"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { GradeItemInput, SubmissionItem } from "@/lib/types";
import {
  ArrowLeft,
  CheckCircle2,
  Save,
  Rocket,
  Loader2,
} from "lucide-react";

export default function GradingStudioPage() {
  const params = useParams();
  const examId = params.id as string;

  const [submissions, setSubmissions] = useState<SubmissionItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [draftGrades, setDraftGrades] = useState<
    Record<string, { marks: number; feedback: string }>
  >({});

  const loadSubmissions = async () => {
    setLoading(true);
    try {
      const data = await api.getSubmissions(examId);
      setSubmissions(data);
      if (data.length > 0 && !selectedId) {
        selectSubmission(data[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load submissions");
    } finally {
      setLoading(false);
    }
  };

  const selectSubmission = (sub: SubmissionItem) => {
    setSelectedId(sub.attempt_id);
    const map: Record<string, { marks: number; feedback: string }> = {};
    sub.responses.forEach((r) => {
      if (r.question_type === "written") {
        map[r.question_id] = {
          marks: r.awarded_marks ?? 0,
          feedback: r.feedback ?? "",
        };
      }
    });
    setDraftGrades(map);
  };

  useEffect(() => {
    loadSubmissions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [examId]);

  const activeSub = submissions.find((s) => s.attempt_id === selectedId);

  const handleSaveGrades = async () => {
    if (!activeSub) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const grades: GradeItemInput[] = Object.entries(draftGrades).map(
        ([question_id, val]) => ({
          question_id,
          awarded_marks: Number(val.marks),
          feedback: val.feedback,
        })
      );
      const updated = await api.gradeAttempt(activeSub.attempt_id, grades);
      setSubmissions((prev) =>
        prev.map((s) => (s.attempt_id === updated.attempt_id ? updated : s))
      );
      setMessage("Manual grades saved and total score recalculated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save grades");
    } finally {
      setSaving(false);
    }
  };

  const handlePublishResults = async () => {
    setPublishing(true);
    setError(null);
    try {
      const res = await api.publishResults(examId);
      setMessage(res.message);
      await loadSubmissions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish results");
    } finally {
      setPublishing(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F0F6FF]">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Link
              href="/examiner"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Examiner Studio
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">
              Grading &amp; Results Studio
            </h1>
          </div>
          <button
            onClick={handlePublishResults}
            disabled={publishing}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
          >
            {publishing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Rocket className="h-4 w-4" />
            )}
            Publish Official Results
          </button>
        </div>

        {message && (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            <CheckCircle2 className="h-4 w-4" />
            {message}
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="py-20 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : submissions.length === 0 ? (
          <div className="mt-8 rounded-2xl border border-dashed border-blue-300 bg-white/80 p-12 text-center text-sm text-slate-500">
            No submitted attempts available for grading yet.
          </div>
        ) : (
          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            {/* Left: Submissions List */}
            <div className="lg:col-span-4 space-y-2">
              {submissions.map((sub) => (
                <button
                  key={sub.attempt_id}
                  onClick={() => selectSubmission(sub)}
                  className={`w-full rounded-xl border p-4 text-left transition-colors ${
                    sub.attempt_id === selectedId
                      ? "border-[#1E3A8A] bg-blue-50/90 shadow-xs"
                      : "border-blue-200 bg-white hover:bg-blue-50/40"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-bold text-slate-900">
                      {sub.candidate_name}
                    </p>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                        sub.status === "graded"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {sub.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500">{sub.candidate_email}</p>
                  <p className="mt-2 text-xs font-semibold text-[#1E3A8A]">
                    Score: {sub.total_score} / {sub.max_score}
                  </p>
                </button>
              ))}
            </div>

            {/* Right: Response Viewer */}
            <div className="lg:col-span-8 space-y-4">
              {activeSub && (
                <>
                  <div className="flex items-center justify-between rounded-xl border border-blue-200 bg-gradient-to-r from-white to-blue-50/60 p-5">
                    <div>
                      <h2 className="text-base font-bold text-slate-900">
                        {activeSub.candidate_name}
                      </h2>
                      <p className="text-xs text-slate-500">
                        Objective: {activeSub.objective_score} · Manual:{" "}
                        {activeSub.manual_score} · Total: {activeSub.total_score} /{" "}
                        {activeSub.max_score}
                      </p>
                    </div>
                    <button
                      onClick={handleSaveGrades}
                      disabled={saving}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                    >
                      {saving ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Save className="h-4 w-4" />
                      )}
                      Save Manual Grades
                    </button>
                  </div>

                  {activeSub.responses.map((r) => (
                    <div
                      key={r.question_id}
                      className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-5 space-y-3"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold text-[#1E3A8A]">
                          Q{r.order} · {r.topic} ({r.question_type.replace("_", " ")})
                        </span>
                        <span className="font-semibold text-slate-600">
                          Max: {r.marks} Marks
                        </span>
                      </div>
                      <p className="text-sm font-medium text-slate-900">{r.prompt}</p>

                      {r.question_type === "written" ? (
                        <div className="space-y-3">
                          <div className="rounded-lg border border-blue-100 bg-blue-50/50 p-3 text-sm text-slate-800">
                            {r.written_text || (
                              <span className="italic text-slate-400">
                                No written response provided.
                              </span>
                            )}
                          </div>
                          <div className="grid gap-3 sm:grid-cols-3">
                            <div>
                              <label className="block text-xs font-semibold text-slate-700">
                                Awarded Marks (0 – {r.marks})
                              </label>
                              <input
                                type="number"
                                step="0.5"
                                min={0}
                                max={r.marks}
                                value={draftGrades[r.question_id]?.marks ?? 0}
                                onChange={(e) =>
                                  setDraftGrades((prev) => ({
                                    ...prev,
                                    [r.question_id]: {
                                      ...prev[r.question_id],
                                      marks: Number(e.target.value),
                                      feedback: prev[r.question_id]?.feedback ?? "",
                                    },
                                  }))
                                }
                                className="mt-1 w-full rounded-lg border border-blue-200 bg-white px-3 py-1.5 text-sm"
                              />
                            </div>
                            <div className="sm:col-span-2">
                              <label className="block text-xs font-semibold text-slate-700">
                                Examiner Feedback
                              </label>
                              <input
                                type="text"
                                value={draftGrades[r.question_id]?.feedback ?? ""}
                                onChange={(e) =>
                                  setDraftGrades((prev) => ({
                                    ...prev,
                                    [r.question_id]: {
                                      ...prev[r.question_id],
                                      marks: prev[r.question_id]?.marks ?? 0,
                                      feedback: e.target.value,
                                    },
                                  }))
                                }
                                placeholder="Constructive feedback..."
                                className="mt-1 w-full rounded-lg border border-blue-200 bg-white px-3 py-1.5 text-sm"
                              />
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="text-xs text-slate-600">
                          Selected:{" "}
                          <span className="font-semibold">
                            {r.selected_option_ids.length > 0
                              ? r.selected_option_ids.join(", ")
                              : "Unanswered"}
                          </span>{" "}
                          · Correct:{" "}
                          <span className="font-semibold text-emerald-700">
                            {r.correct_option_ids.join(", ")}
                          </span>
                        </div>
                      )}
                    </div>
                  ))}
                </>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
