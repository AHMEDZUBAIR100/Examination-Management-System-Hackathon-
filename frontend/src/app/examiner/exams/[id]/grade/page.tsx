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
  PieChart as PieIcon,
  BarChart2,
  ChevronDown,
  ChevronUp,
  Award,
  Sparkles,
} from "lucide-react";
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from "recharts";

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
  const [showDiagrams, setShowDiagrams] = useState(true);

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
    let active = true;
    const init = async () => {
      try {
        const data = await api.getSubmissions(examId);
        if (!active) return;
        setSubmissions(data);
        if (data.length > 0) {
          selectSubmission(data[0]);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load submissions");
      } finally {
        if (active) setLoading(false);
      }
    };
    void init();
    return () => {
      active = false;
    };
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

  // Diagram Calculations
  const gradedCount = submissions.filter((s) => s.status === "graded").length;
  const pendingCount = submissions.filter((s) => s.status !== "graded").length;
  const totalCount = submissions.length;
  const percentGraded =
    totalCount > 0 ? Math.round((gradedCount / totalCount) * 100) : 0;

  const statusPieData = [
    { name: "Graded", value: gradedCount, color: "#10b981" },
    { name: "Pending Review", value: pendingCount, color: "#f59e0b" },
  ];

  const scoreComparisonData = submissions.map((s, idx) => ({
    name: s.candidate_name ? s.candidate_name.split(" ")[0] : `Cand ${idx + 1}`,
    fullName: s.candidate_name,
    Objective: s.objective_score,
    Manual: s.manual_score,
    Total: s.total_score,
    Max: s.max_score,
  }));

  const questionAttainmentData = (() => {
    if (submissions.length === 0) return [];
    const firstSub = submissions[0];
    return firstSub.responses.map((q) => {
      let sumAwarded = 0;
      let count = 0;
      submissions.forEach((sub) => {
        const resp = sub.responses.find((r) => r.question_id === q.question_id);
        if (resp && typeof resp.awarded_marks === "number") {
          sumAwarded += resp.awarded_marks;
          count++;
        }
      });
      const avg = count > 0 ? Number((sumAwarded / count).toFixed(1)) : 0;
      return {
        order: `Q${q.order}`,
        type: q.question_type === "written" ? "Written" : "Objective",
        Average: avg,
        Max: q.marks,
        attainmentPct: q.marks > 0 ? Math.round((avg / q.marks) * 100) : 0,
        topic: q.topic,
      };
    });
  })();

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {/* Top Header */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Link
              href="/examiner"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Examiner Studio
            </Link>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
              Grading &amp; Results Studio
            </h1>
            <p className="text-xs text-slate-500">
              Review written submissions, adjust rubrics, and publish authoritative results.
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setShowDiagrams(!showDiagrams)}
              className="btn-3d-secondary inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold"
            >
              <BarChart2 className="h-4 w-4 text-[#1E3A8A]" />
              {showDiagrams ? "Hide Diagrams" : "Show Visual Diagrams"}
              {showDiagrams ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
            <button
              onClick={handlePublishResults}
              disabled={publishing || submissions.length === 0}
              className="btn-3d-emerald inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-60"
            >
              {publishing ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Rocket className="h-4 w-4" />
              )}
              Publish Official Results
            </button>
          </div>
        </div>

        {message && (
          <div className="card-3d mt-4 flex items-center gap-2 border-emerald-300 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            {message}
          </div>
        )}

        {error && (
          <div className="card-3d mt-4 rounded-lg border-rose-300 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
            {error}
          </div>
        )}

        {/* Visual Diagrams Section */}
        {showDiagrams && submissions.length > 0 && (
          <section className="mt-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-[#1E3A8A]">
                <Sparkles className="h-4 w-4 text-amber-500" /> Cohort Performance &amp; Grading Progression Diagrams
              </h2>
              <span className="badge-3d rounded-full bg-blue-100/80 px-2.5 py-0.5 text-[11px] font-semibold text-[#1E3A8A]">
                {percentGraded}% Completed
              </span>
            </div>

            <div className="grid gap-4 md:grid-cols-12">
              {/* Diagram 1: Donut Completion Chart */}
              <div className="card-3d p-4 md:col-span-4 flex flex-col justify-between">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-xs font-bold text-slate-900">Grading Status</h3>
                    <p className="text-[11px] text-slate-500">Graded vs Pending Cohort</p>
                  </div>
                  <PieIcon className="h-4 w-4 text-slate-400" />
                </div>

                <div className="relative my-2 h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={statusPieData}
                        cx="50%"
                        cy="50%"
                        innerRadius={45}
                        outerRadius={65}
                        paddingAngle={4}
                        dataKey="value"
                      >
                        {statusPieData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                  {/* Center Stat */}
                  <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
                    <span className="text-xl font-extrabold text-slate-900">{percentGraded}%</span>
                    <span className="text-[10px] uppercase font-semibold text-slate-500">Evaluated</span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 text-center">
                  <div className="stat-card-3d p-2">
                    <p className="text-[10px] font-medium text-slate-500">Graded</p>
                    <p className="text-sm font-bold text-emerald-600">{gradedCount} / {totalCount}</p>
                  </div>
                  <div className="stat-card-3d p-2">
                    <p className="text-[10px] font-medium text-slate-500">Pending Review</p>
                    <p className="text-sm font-bold text-amber-600">{pendingCount}</p>
                  </div>
                </div>
              </div>

              {/* Diagram 2: Score Composition (Objective vs Manual) */}
              <div className="card-3d p-4 md:col-span-4 flex flex-col justify-between">
                <div>
                  <h3 className="text-xs font-bold text-slate-900">Score Composition</h3>
                  <p className="text-[11px] text-slate-500">Auto-MCQ vs Manual Written Marks</p>
                </div>

                <div className="my-2 h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={scoreComparisonData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "10px" }} />
                      <Bar dataKey="Objective" fill="#2563eb" stackId="a" radius={[0, 0, 0, 0]} />
                      <Bar dataKey="Manual" fill="#10b981" stackId="a" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-600">
                  <span className="flex items-center gap-1 font-medium">
                    <Award className="h-3 w-3 text-blue-600" /> Blue: Auto-graded
                  </span>
                  <span className="flex items-center gap-1 font-medium">
                    <Award className="h-3 w-3 text-emerald-600" /> Green: Manual Rubric
                  </span>
                </div>
              </div>

              {/* Diagram 3: Question Attainment Diagram */}
              <div className="card-3d p-4 md:col-span-4 flex flex-col justify-between">
                <div>
                  <h3 className="text-xs font-bold text-slate-900">Question Attainment Curve</h3>
                  <p className="text-[11px] text-slate-500">Average Awarded vs Max Marks per Item</p>
                </div>

                <div className="my-2 h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={questionAttainmentData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                      <XAxis dataKey="order" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "10px" }} />
                      <Bar dataKey="Average" fill="#6366f1" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="Max" fill="#cbd5e1" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-600">
                  <span>Indigo: Class Average</span>
                  <span>Slate: Max Mark Ceiling</span>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* Submissions & Grading Workbench */}
        {loading ? (
          <div className="py-20 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : submissions.length === 0 ? (
          <div className="card-3d mt-8 border-dashed border-blue-300 p-12 text-center text-sm text-slate-500">
            No submitted attempts available for grading yet.
          </div>
        ) : (
          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            {/* Left: Submissions List */}
            <div className="space-y-3 lg:col-span-4">
              <div className="flex items-center justify-between px-1">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Candidate Attempts ({submissions.length})
                </span>
                <span className="text-[11px] text-slate-400">Select to grade</span>
              </div>

              {submissions.map((sub) => {
                const isSelected = sub.attempt_id === selectedId;
                return (
                  <button
                    key={sub.attempt_id}
                    onClick={() => selectSubmission(sub)}
                    className={`card-3d card-3d-interactive w-full p-4 text-left transition-all ${
                      isSelected
                        ? "border-[#1E3A8A] border-b-4 border-b-[#1E3A8A] bg-blue-50/90 shadow-md ring-1 ring-[#1E3A8A]/30"
                        : "hover:border-blue-300"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-bold text-slate-900">
                        {sub.candidate_name}
                      </p>
                      <span
                        className={`badge-3d rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                          sub.status === "graded"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {sub.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500">{sub.candidate_email}</p>
                    <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2 text-xs">
                      <span className="font-bold text-[#1E3A8A]">
                        Score: {sub.total_score} / {sub.max_score}
                      </span>
                      <span className="text-[11px] text-slate-400">
                        Obj: {sub.objective_score} · Man: {sub.manual_score}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Right: Response Viewer & Rubric Panel */}
            <div className="space-y-4 lg:col-span-8">
              {activeSub && (
                <>
                  <div className="card-3d flex items-center justify-between bg-gradient-to-r from-white via-blue-50/50 to-white p-5">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-base font-bold text-slate-900">
                          {activeSub.candidate_name}
                        </h2>
                        <span className="badge-3d rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#1E3A8A]">
                          {activeSub.status}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        Objective Auto-Score: <span className="font-semibold text-slate-700">{activeSub.objective_score}</span> · Manual Score: <span className="font-semibold text-slate-700">{activeSub.manual_score}</span> · Cumulative Total: <span className="font-bold text-[#1E3A8A]">{activeSub.total_score} / {activeSub.max_score}</span>
                      </p>
                    </div>
                    <button
                      onClick={handleSaveGrades}
                      disabled={saving}
                      className="btn-3d-primary inline-flex items-center gap-1.5 rounded-lg px-4 py-2.5 text-sm font-semibold disabled:opacity-60"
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
                      className="card-3d card-3d-interactive p-5 space-y-3"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="badge-3d rounded-md bg-blue-50 px-2 py-0.5 font-bold text-[#1E3A8A]">
                          Q{r.order} · {r.topic} ({r.question_type.replace("_", " ")})
                        </span>
                        <span className="font-bold text-slate-700">
                          Max: {r.marks} Marks
                        </span>
                      </div>
                      <p className="text-sm font-medium text-slate-900 leading-relaxed">{r.prompt}</p>

                      {r.question_type === "written" ? (
                        <div className="space-y-3 pt-1">
                          <div className="input-3d p-3.5 text-sm text-slate-800 bg-slate-50/70">
                            <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">Candidate Written Response:</p>
                            {r.written_text || (
                              <span className="italic text-slate-400">
                                No written response provided by candidate.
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
                                className="input-3d mt-1 w-full px-3 py-1.5 text-sm"
                              />
                            </div>
                            <div className="sm:col-span-2">
                              <label className="block text-xs font-semibold text-slate-700">
                                Examiner Feedback &amp; Rubric Remarks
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
                                placeholder="E.g., Well argued, clear algorithmic steps outlined..."
                                className="input-3d mt-1 w-full px-3 py-1.5 text-sm"
                              />
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-center gap-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-600 border border-slate-200/80">
                          <span>Selected Answer:{" "}
                            <span className="font-semibold text-slate-900">
                              {r.selected_option_ids.length > 0
                                ? r.selected_option_ids.join(", ")
                                : "Unanswered"}
                            </span>
                          </span>
                          <span>·</span>
                          <span>Correct Answer:{" "}
                            <span className="font-semibold text-emerald-700">
                              {r.correct_option_ids.join(", ")}
                            </span>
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
