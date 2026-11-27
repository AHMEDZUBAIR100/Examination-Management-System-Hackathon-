"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { ResultResponse } from "@/lib/types";
import {
  Award,
  Download,
  BadgeCheck,
  Copy,
  Check,
  ArrowLeft,
  Loader2,
  AlertCircle,
} from "lucide-react";

export default function CandidateResultPage() {
  const params = useParams();
  const attemptId = params.attemptId as string;

  const [result, setResult] = useState<ResultResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const data = await api.getResult(attemptId);
        setResult(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Results not yet published");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [attemptId]);

  const copyCode = () => {
    if (!result) return;
    navigator.clipboard.writeText(result.verification_code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          href="/candidate"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to My Examinations
        </Link>

        {loading ? (
          <div className="py-20 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : error || !result ? (
          <div className="mt-6 rounded-2xl border border-amber-200 bg-amber-50/90 p-8 text-center">
            <AlertCircle className="mx-auto h-10 w-10 text-amber-600" />
            <h2 className="mt-3 text-lg font-bold text-slate-900">
              Scorecard Unavailable
            </h2>
            <p className="mt-1 text-sm text-slate-700">
              {error || "Results have not been published by the examiner yet."}
            </p>
          </div>
        ) : (
          <div className="mt-4 space-y-6">
            {/* Summary Banner */}
            <div className="rounded-2xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/60 p-6 shadow-xs">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                    <Award className="h-3.5 w-3.5" /> Official Scorecard
                  </span>
                  <h1 className="mt-2 text-2xl font-bold text-slate-900">
                    {result.exam_title}
                  </h1>
                  <p className="text-sm text-slate-600">
                    {result.candidate_name} ({result.candidate_email})
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href={api.getPdfDownloadUrl(result.attempt_id)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"
                  >
                    <Download className="h-4 w-4" />
                    Download PDF Report
                  </a>
                </div>
              </div>

              <div className="mt-6 grid grid-cols-2 gap-4 border-t border-blue-100 pt-6 sm:grid-cols-4">
                <div className="rounded-lg bg-blue-50/70 border border-blue-100 p-3">
                  <p className="text-xs font-medium text-blue-800">Total Score</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900">
                    {result.total_score}{" "}
                    <span className="text-sm font-normal text-slate-500">
                      / {result.max_score}
                    </span>
                  </p>
                </div>
                <div className="rounded-lg bg-sky-50/70 border border-sky-100 p-3">
                  <p className="text-xs font-medium text-sky-800">Percentage</p>
                  <p className="mt-1 text-2xl font-bold text-[#1E3A8A]">
                    {result.percentage}%
                  </p>
                </div>
                <div className="rounded-lg bg-emerald-50/70 border border-emerald-100 p-3">
                  <p className="text-xs font-medium text-emerald-800">Grade</p>
                  <p className="mt-1 text-2xl font-bold text-emerald-700">
                    {result.grade}
                  </p>
                </div>
                <div className="rounded-lg bg-indigo-50/70 border border-indigo-100 p-3">
                  <p className="text-xs font-medium text-indigo-800">
                    Verification Code
                  </p>
                  <div className="mt-1 flex items-center gap-1.5">
                    <Link
                      href={`/verify/${result.verification_code}`}
                      className="inline-flex items-center gap-1 font-mono text-xs font-bold text-emerald-700 hover:underline"
                    >
                      <BadgeCheck className="h-4 w-4" />
                      {result.verification_code}
                    </Link>
                    <button
                      onClick={copyCode}
                      className="rounded p-1 text-slate-400 hover:bg-white"
                      title="Copy Verification Code"
                    >
                      {copied ? (
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Breakdown */}
            <div className="space-y-3">
              <h2 className="text-base font-bold text-slate-900">
                Question-by-Question Breakdown
              </h2>
              {result.breakdown.map((item) => (
                <div
                  key={item.question_id}
                  className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#1E3A8A]">
                      Question {item.order} · {item.topic}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                        item.awarded_marks > 0
                          ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                          : "bg-blue-50 text-slate-700 border border-blue-200"
                      }`}
                    >
                      {item.awarded_marks} / {item.marks} Marks
                    </span>
                  </div>
                  <p className="mt-2 text-sm font-medium text-slate-900">{item.prompt}</p>
                  {item.written_text && (
                    <div className="mt-3 rounded-lg border border-blue-100 bg-blue-50/50 p-3 text-xs text-slate-700">
                      <span className="font-semibold">Your Response:</span>{" "}
                      {item.written_text}
                    </div>
                  )}
                  {item.feedback && (
                    <div className="mt-2 rounded-lg border border-indigo-200 bg-indigo-50/70 p-2.5 text-xs text-[#1E3A8A]">
                      <span className="font-semibold">Examiner Feedback:</span>{" "}
                      {item.feedback}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
