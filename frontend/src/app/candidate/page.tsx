"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { AvailabilityStatus, Exam } from "@/lib/types";
import {
  Play,
  Clock,
  CheckCircle2,
  Calendar,
  Award,
  Loader2,
  BookOpen,
} from "lucide-react";

export default function CandidateDashboardPage() {
  const router = useRouter();
  const [exams, setExams] = useState<Exam[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<AvailabilityStatus>("available_now");
  const [startingId, setStartingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const data = await api.getExams();
        setExams(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load examinations");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const handleStart = async (examId: string) => {
    setStartingId(examId);
    setError(null);
    try {
      const attempt = await api.startExam(examId, false);
      router.push(`/exam/${attempt.attempt_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start examination");
      setStartingId(null);
    }
  };

  const filtered = exams.filter((e) => (e.availability_status || "available_now") === tab);

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Candidate Assessment Portal
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Access assigned examinations, resume active sessions, and view published scorecards.
          </p>
        </div>

        <div className="mt-6 flex flex-wrap gap-2 border-b border-blue-200 pb-3">
          {[
            { id: "available_now", label: "Available Now" },
            { id: "upcoming", label: "Upcoming" },
            { id: "completed", label: "Completed" },
          ].map((t) => {
            const count = exams.filter(
              (e) => (e.availability_status || "available_now") === t.id
            ).length;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as AvailabilityStatus)}
                className={`rounded-lg px-4 py-2 text-sm font-semibold transition-all ${
                  active
                    ? "btn-3d-primary"
                    : "btn-3d-secondary !font-medium"
                }`}
              >
                {t.label} ({count})
              </button>
            );
          })}
        </div>

        {error && (
          <div className="card-3d mt-4 border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="py-16 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="card-3d mt-8 border-dashed border-blue-300 p-12 text-center">
            <BookOpen className="mx-auto h-8 w-8 text-blue-300" />
            <p className="mt-2 text-sm font-semibold text-slate-700">
              No examinations in this category.
            </p>
          </div>
        ) : (
          <div className="mt-6 grid gap-4">
            {filtered.map((exam) => (
              <div
                key={exam.id}
                className="card-3d card-3d-interactive p-6 transition-all"
              >
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  {/* Left: Exam Information (Fluid, wraps cleanly) */}
                  <div className="flex-1 min-w-0 sm:pr-6 space-y-1.5">
                    <h2 className="text-lg font-bold text-slate-900 truncate sm:whitespace-normal">
                      {exam.title}
                    </h2>
                    <p className="text-sm text-slate-600 line-clamp-2">
                      {exam.instructions}
                    </p>
                    <div className="flex flex-wrap items-center gap-4 pt-1 text-xs font-medium text-slate-500">
                      <span className="inline-flex items-center gap-1 shrink-0">
                        <Clock className="h-3.5 w-3.5 text-blue-500" /> {exam.duration_minutes} mins
                      </span>
                      <span className="inline-flex items-center gap-1 shrink-0">
                        <Calendar className="h-3.5 w-3.5 text-blue-500" /> Ends{" "}
                        {new Date(exam.end_time).toLocaleString()}
                      </span>
                      <span className="shrink-0">
                        {exam.question_count} Questions · {exam.total_marks} Marks
                      </span>
                    </div>
                  </div>

                  {/* Right: Uniform Action Container (Fixed width & alignment irrelevant of info size) */}
                  <div className="w-full sm:w-48 shrink-0 flex items-center justify-start sm:justify-end self-center">
                    {tab === "available_now" && (
                      <button
                        onClick={() => handleStart(exam.id)}
                        disabled={startingId === exam.id}
                        className="btn-3d-primary flex h-11 w-full sm:w-44 items-center justify-center gap-2 rounded-lg text-sm font-semibold whitespace-nowrap disabled:opacity-60"
                      >
                        {startingId === exam.id ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Play className="h-4 w-4" />
                        )}
                        {exam.my_attempt_id ? "Resume Exam" : "Start Examination"}
                      </button>
                    )}

                    {tab === "upcoming" && (
                      <div className="badge-3d flex h-11 w-full sm:w-44 flex-col items-center justify-center rounded-lg bg-blue-50/80 px-2 text-center text-xs font-semibold text-[#1E3A8A]">
                        <span className="flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5" /> Upcoming
                        </span>
                        <span className="text-[10px] opacity-80 truncate max-w-[150px]">
                          {new Date(exam.start_time).toLocaleDateString()}
                        </span>
                      </div>
                    )}

                    {tab === "completed" && exam.my_attempt_id && (
                      <>
                        {exam.results_published ? (
                          <Link
                            href={`/candidate/results/${exam.my_attempt_id}`}
                            className="btn-3d-emerald flex h-11 w-full sm:w-44 items-center justify-center gap-2 rounded-lg text-sm font-semibold whitespace-nowrap shadow-sm"
                          >
                            <Award className="h-4 w-4" />
                            View Scorecard
                          </Link>
                        ) : (
                          <div className="badge-3d flex h-11 w-full sm:w-44 flex-col items-center justify-center rounded-lg bg-amber-50 px-2 text-center text-xs font-semibold text-amber-800 border-amber-200">
                            <span className="flex items-center gap-1 text-[11px]">
                              <CheckCircle2 className="h-3.5 w-3.5 text-amber-600" /> Submitted
                            </span>
                            <span className="text-[10px] text-amber-600/90">Awaiting Release</span>
                          </div>
                        )}
                      </>
                    )}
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
