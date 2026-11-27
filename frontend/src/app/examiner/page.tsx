"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { Exam, ExamStatus } from "@/lib/types";
import {
  Plus,
  BookOpen,
  FileUp,
  Play,
  Activity,
  CheckSquare,
  BarChart3,
  Edit3,
  Scale,
  Users,
  Clock,
  Rocket,
  Loader2,
  FlaskConical,
} from "lucide-react";

const STATUS_BADGES: Record<ExamStatus, string> = {
  draft: "bg-sky-50 text-sky-800 border-sky-200",
  published: "bg-indigo-50 text-[#1E3A8A] border-indigo-200",
  ongoing: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed: "bg-amber-50 text-amber-800 border-amber-200",
};

export default function ExaminerDashboardPage() {
  const router = useRouter();
  const [exams, setExams] = useState<Exam[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadExams = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getExams();
      setExams(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load exams");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadExams();
  }, []);

  const handlePublish = async (examId: string) => {
    setBusyId(examId);
    setError(null);
    try {
      await api.publishExam(examId);
      await loadExams();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish exam");
    } finally {
      setBusyId(null);
    }
  };

  const handleStatusChange = async (examId: string, status: ExamStatus) => {
    setBusyId(examId);
    setError(null);
    try {
      await api.updateExamStatus(examId, status);
      await loadExams();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status");
    } finally {
      setBusyId(null);
    }
  };

  const handleSandboxPreview = async (examId: string) => {
    setBusyId(examId);
    setError(null);
    try {
      const res = await api.startExam(examId, true);
      router.push(`/exam/${res.attempt_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start sandbox preview");
      setBusyId(null);
    }
  };

  const filtered =
    statusFilter === "all"
      ? exams
      : exams.filter((e) => e.status === statusFilter);

  return (
    <div className="min-h-screen bg-[#F0F6FF]">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Examiner Studio</h1>
            <p className="mt-1 text-sm text-slate-600">
              Author assessments, preview in sandbox, monitor live sessions, and grade responses.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/examiner/questions"
              className="inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50/80 px-3.5 py-2 text-sm font-medium text-[#1E3A8A] hover:bg-blue-100/70"
            >
              <BookOpen className="h-4 w-4 text-[#1E3A8A]" />
              Question Bank
            </Link>
            <Link
              href="/examiner/import"
              className="inline-flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50/80 px-3.5 py-2 text-sm font-medium text-emerald-800 hover:bg-emerald-100/70"
            >
              <FileUp className="h-4 w-4 text-emerald-700" />
              Bulk Import
            </Link>
            <Link
              href="/examiner/exams/new"
              className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white shadow-xs hover:bg-blue-800"
            >
              <Plus className="h-4 w-4" />
              Create Examination
            </Link>
          </div>
        </div>

        {/* Status Filter Tabs */}
        <div className="mt-6 flex flex-wrap gap-2 border-b border-blue-200 pb-3">
          {(["all", "ongoing", "published", "draft", "completed"] as const).map((tab) => {
            const count =
              tab === "all"
                ? exams.length
                : exams.filter((e) => e.status === tab).length;
            return (
              <button
                key={tab}
                onClick={() => setStatusFilter(tab)}
                className={`rounded-lg px-3.5 py-1.5 text-sm font-medium capitalize transition-colors ${
                  statusFilter === tab
                    ? "bg-[#1E3A8A] text-white shadow-xs"
                    : "bg-white/90 text-slate-700 border border-blue-200 hover:bg-blue-50"
                }`}
              >
                {tab} ({count})
              </button>
            );
          })}
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="py-20 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
            <p className="mt-2 text-sm text-slate-500">Loading examinations...</p>
          </div>
        ) : filtered.length === 0 ? (
          <div className="mt-8 rounded-2xl border border-dashed border-blue-300 bg-white/80 p-12 text-center">
            <p className="text-base font-semibold text-slate-800">
              No examinations in this category
            </p>
            <p className="mt-1 text-sm text-slate-500">
              Create a new examination or switch status filters.
            </p>
          </div>
        ) : (
          <div className="mt-6 grid gap-5">
            {filtered.map((exam) => (
              <div
                key={exam.id}
                className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/50 p-6 shadow-xs transition-shadow hover:shadow-sm"
              >
                <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ${
                          STATUS_BADGES[exam.status]
                        }`}
                      >
                        {exam.status}
                      </span>
                      {exam.balanced_difficulty && (
                        <span className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-[#1E3A8A]">
                          <Scale className="h-3 w-3" />
                          Stratified Balanced
                        </span>
                      )}
                      {exam.results_published && (
                        <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                          Results Published
                        </span>
                      )}
                    </div>

                    <h2 className="text-lg font-bold text-slate-900">{exam.title}</h2>
                    <p className="text-sm text-slate-600 line-clamp-2">{exam.instructions}</p>

                    <div className="flex flex-wrap items-center gap-5 pt-1 text-xs font-medium text-slate-500">
                      <span className="inline-flex items-center gap-1.5">
                        <BookOpen className="h-3.5 w-3.5 text-blue-500" />
                        {exam.question_count} Questions · {exam.total_marks} Marks
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <Clock className="h-3.5 w-3.5 text-blue-500" />
                        {exam.duration_minutes} mins
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <Users className="h-3.5 w-3.5 text-blue-500" />
                        {exam.enrolled_candidate_count} Enrolled
                      </span>
                    </div>
                  </div>

                  {/* Quick Actions */}
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => handleSandboxPreview(exam.id)}
                      disabled={busyId === exam.id || exam.question_count === 0}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                      title="Preview as Candidate without affecting analytics"
                    >
                      <FlaskConical className="h-3.5 w-3.5" />
                      Sandbox Preview
                    </button>

                    {exam.status === "draft" && (
                      <button
                        onClick={() => handlePublish(exam.id)}
                        disabled={busyId === exam.id}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#1E3A8A] px-3 py-2 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
                      >
                        <Rocket className="h-3.5 w-3.5" />
                        Publish
                      </button>
                    )}

                    {exam.status === "published" && (
                      <button
                        onClick={() => handleStatusChange(exam.id, "ongoing")}
                        disabled={busyId === exam.id}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <Play className="h-3.5 w-3.5" />
                        Start Live
                      </button>
                    )}

                    <Link
                      href={`/examiner/exams/${exam.id}/edit`}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-blue-50"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      Edit
                    </Link>

                    <Link
                      href={`/examiner/exams/${exam.id}/monitor`}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100/70"
                    >
                      <Activity className="h-3.5 w-3.5 text-emerald-600" />
                      Monitor
                    </Link>

                    <Link
                      href={`/examiner/exams/${exam.id}/grade`}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-2 text-xs font-semibold text-[#1E3A8A] hover:bg-blue-100/70"
                    >
                      <CheckSquare className="h-3.5 w-3.5 text-[#1E3A8A]" />
                      Grade
                    </Link>

                    <Link
                      href={`/examiner/exams/${exam.id}/analytics`}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50/70 px-3 py-2 text-xs font-semibold text-indigo-800 hover:bg-indigo-100/70"
                    >
                      <BarChart3 className="h-3.5 w-3.5 text-indigo-600" />
                      Analytics
                    </Link>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
