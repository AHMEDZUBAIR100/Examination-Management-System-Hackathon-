"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { AnalyticsResponse } from "@/lib/types";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { ArrowLeft, Loader2, BarChart3 } from "lucide-react";

export default function ExamAnalyticsPage() {
  const params = useParams();
  const examId = params.id as string;

  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await api.getAnalytics(examId);
        setData(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load analytics");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [examId]);

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          href="/examiner"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Examiner Studio
        </Link>

        {loading ? (
          <div className="py-20 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : error || !data ? (
          <div className="mt-6 rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
            {error || "Analytics unavailable."}
          </div>
        ) : (
          <>
            <div className="mt-2">
              <h1 className="text-2xl font-bold text-slate-900">
                Question &amp; Examination Analytics
              </h1>
              <p className="text-sm text-slate-600">
                {data.exam_title} · Strictly excludes sandbox preview attempts
              </p>
            </div>

            {/* KPI Cards */}
            <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
              <div className="rounded-xl border border-blue-200 bg-blue-50/80 p-4">
                <p className="text-xs font-medium text-blue-800">Submissions</p>
                <p className="mt-1 text-2xl font-bold">{data.total_submissions}</p>
              </div>
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/80 p-4">
                <p className="text-xs font-medium text-[#1E3A8A]">Average Score</p>
                <p className="mt-1 text-2xl font-bold text-[#1E3A8A]">
                  {data.average_score} / {data.max_possible_score}
                </p>
              </div>
              <div className="rounded-xl border border-sky-200 bg-sky-50/80 p-4">
                <p className="text-xs font-medium text-sky-800">Median Score</p>
                <p className="mt-1 text-2xl font-bold text-sky-900">{data.median_score}</p>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/80 p-4">
                <p className="text-xs font-medium text-amber-800">Range (Min – Max)</p>
                <p className="mt-1 text-2xl font-bold text-amber-900">
                  {data.min_score} – {data.max_score}
                </p>
              </div>
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-4">
                <p className="text-xs font-medium text-emerald-700">Pass Rate</p>
                <p className="mt-1 text-2xl font-bold text-emerald-700">
                  {data.pass_rate_percentage}%
                </p>
              </div>
            </div>

            {/* Charts */}
            <div className="mt-6 grid gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-6">
                <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <BarChart3 className="h-4 w-4 text-[#1E3A8A]" />
                  Score Distribution Histogram
                </h2>
                <div className="mt-4 h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.score_distribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#DBEAFE" />
                      <XAxis dataKey="bin" tick={{ fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#1E3A8A" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-sky-50/40 p-6">
                <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <BarChart3 className="h-4 w-4 text-emerald-600" />
                  Topic Accuracy (%)
                </h2>
                <div className="mt-4 h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.topic_performance}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#DBEAFE" />
                      <XAxis dataKey="topic" tick={{ fontSize: 12 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar
                        dataKey="accuracy_rate_percentage"
                        fill="#059669"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Per-Question Analytics Table */}
            <div className="mt-6 overflow-hidden rounded-xl border border-blue-200 bg-white">
              <div className="border-b border-blue-100 bg-blue-50/70 px-6 py-4">
                <h2 className="text-sm font-bold text-slate-900">
                  Per-Question Difficulty &amp; Skip Analysis
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-blue-100 text-sm">
                  <thead className="bg-blue-50/40 text-xs uppercase text-blue-900">
                    <tr>
                      <th className="px-4 py-3 text-left">#</th>
                      <th className="px-4 py-3 text-left">Question &amp; Topic</th>
                      <th className="px-4 py-3 text-left">Configured → Observed</th>
                      <th className="px-4 py-3 text-right">Accuracy %</th>
                      <th className="px-4 py-3 text-right">Skip Rate %</th>
                      <th className="px-4 py-3 text-left">Most Common Wrong Option</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-blue-50">
                    {data.question_analytics.map((q) => (
                      <tr key={q.question_id} className="hover:bg-blue-50/40">
                        <td className="px-4 py-3 font-bold text-[#1E3A8A]">Q{q.order}</td>
                        <td className="px-4 py-3 max-w-md">
                          <p className="font-medium text-slate-900 line-clamp-1">
                            {q.prompt}
                          </p>
                          <p className="text-xs text-slate-500">{q.topic}</p>
                        </td>
                        <td className="px-4 py-3 text-xs capitalize">
                          <span className="font-medium">{q.configured_difficulty}</span> →{" "}
                          <span className="font-bold text-[#1E3A8A]">
                            {q.observed_difficulty}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-emerald-700">
                          {q.accuracy_rate_percentage}%
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-amber-700">
                          {q.skip_rate_percentage}%
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {q.most_common_wrong_option || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
