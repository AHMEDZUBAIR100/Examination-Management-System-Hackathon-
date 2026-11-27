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
    <div className="min-h-screen bg-[#F0F6FF]">
      <Navbar />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Candidate Portal</h1>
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
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as AvailabilityStatus)}
                className={`rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
                  tab === t.id
                    ? "bg-[#1E3A8A] text-white shadow-xs"
                    : "bg-white/90 text-slate-700 border border-blue-200 hover:bg-blue-50"
                }`}
              >
                {t.label} ({count})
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
          <div className="py-16 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="mt-8 rounded-2xl border border-dashed border-blue-300 bg-white/80 p-12 text-center">
            <BookOpen className="mx-auto h-8 w-8 text-blue-200" />
            <p className="mt-2 text-sm font-medium text-slate-600">
              No examinations in this category.
            </p>
          </div>
        ) : (
          <div className="mt-6 grid gap-4">
            {filtered.map((exam) => (
              <div
                key={exam.id}
                className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/50 p-6 shadow-xs"
              >
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1.5">
                    <h2 className="text-lg font-bold text-slate-900">{exam.title}</h2>
                    <p className="text-sm text-slate-600">{exam.instructions}</p>
                    <div className="flex flex-wrap items-center gap-4 pt-1 text-xs font-medium text-slate-500">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-blue-500" /> {exam.duration_minutes} mins
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Calendar className="h-3.5 w-3.5 text-blue-500" /> Ends{" "}
                        {new Date(exam.end_time).toLocaleString()}
                      </span>
                      <span>
                        {exam.question_count} Questions · {exam.total_marks} Marks
                      </span>
                    </div>
                  </div>

                  <div>
                    {tab === "available_now" && (
                      <button
                        onClick={() => handleStart(exam.id)}
                        disabled={startingId === exam.id}
                        className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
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
                      <span className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-xs font-semibold text-[#1E3A8A]">
                        <Clock className="h-4 w-4" /> Opens{" "}
                        {new Date(exam.start_time).toLocaleString()}
                      </span>
                    )}

                    {tab === "completed" && exam.my_attempt_id && (
                      <div className="flex items-center gap-3">
                        {exam.results_published ? (
                          <Link
                            href={`/candidate/results/${exam.my_attempt_id}`}
                            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
                          >
                            <Award className="h-4 w-4" />
                            View Scorecard
                          </Link>
                        ) : (
                          <span className="inline-flex items-center gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 border border-amber-200">
                            <CheckCircle2 className="h-4 w-4" /> Submitted · Awaiting Publication
                          </span>
                        )}
                      </div>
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
