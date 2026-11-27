"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { MonitorResponse } from "@/lib/types";
import {
  ArrowLeft,
  Megaphone,
  Send,
  Wifi,
  WifiOff,
  CheckCircle2,
  Clock,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Loader2,
} from "lucide-react";

export default function LiveMonitorPage() {
  const params = useParams();
  const examId = params.id as string;

  const [data, setData] = useState<MonitorResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [announcementText, setAnnouncementText] = useState("");
  const [sending, setSending] = useState(false);
  const [expandedCandidate, setExpandedCandidate] = useState<string | null>(null);

  const loadMonitor = async () => {
    try {
      const res = await api.getMonitor(examId);
      setData(res);
    } catch {
      // ignore transient poll errors
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const res = await api.getMonitor(examId);
        if (active) setData(res);
      } catch {
        // ignore transient poll errors
      } finally {
        if (active) setLoading(false);
      }
    };
    void poll();
    const interval = setInterval(() => {
      void poll();
    }, 5000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [examId]);

  const handleBroadcast = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!announcementText.trim()) return;
    setSending(true);
    try {
      await api.postAnnouncement(examId, announcementText.trim());
      setAnnouncementText("");
      await loadMonitor();
    } finally {
      setSending(false);
    }
  };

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

        {loading || !data ? (
          <div className="py-20 text-center">
            <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
          </div>
        ) : (
          <>
            <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h1 className="text-2xl font-bold text-slate-900">
                  Live Examination Monitor
                </h1>
                <p className="text-sm text-slate-600">
                  {data.exam_title} · Polling every 5s (Sandbox attempts excluded)
                </p>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 border border-emerald-200">
                <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                Live Feed Active
              </span>
            </div>

            {/* Summary Cards */}
            <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-5">
              <div className="rounded-xl border border-blue-200 bg-blue-50/80 p-4">
                <p className="text-xs font-medium text-blue-800">Enrolled</p>
                <p className="mt-1 text-2xl font-bold">{data.summary.total_enrolled}</p>
              </div>
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-4">
                <p className="text-xs font-medium text-emerald-700">Online</p>
                <p className="mt-1 text-2xl font-bold text-emerald-700">
                  {data.summary.active_count}
                </p>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/80 p-4">
                <p className="text-xs font-medium text-amber-800">Interrupted</p>
                <p className="mt-1 text-2xl font-bold text-amber-800">
                  {data.summary.interrupted_count}
                </p>
              </div>
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/80 p-4">
                <p className="text-xs font-medium text-[#1E3A8A]">Submitted</p>
                <p className="mt-1 text-2xl font-bold text-[#1E3A8A]">
                  {data.summary.submitted_count}
                </p>
              </div>
              <div className="rounded-xl border border-sky-200 bg-sky-50/80 p-4">
                <p className="text-xs font-medium text-sky-800">Not Started</p>
                <p className="mt-1 text-2xl font-bold text-sky-900">
                  {data.summary.not_started_count}
                </p>
              </div>
            </div>

            <div className="mt-6 grid gap-6 lg:grid-cols-12">
              {/* Candidate Progress Table */}
              <div className="lg:col-span-8 overflow-hidden rounded-xl border border-blue-200 bg-white">
                <div className="border-b border-blue-100 bg-blue-50/70 px-5 py-3.5 flex items-center justify-between">
                  <h2 className="text-sm font-bold text-slate-900">
                    Candidate Progress &amp; Review Indicators
                  </h2>
                  <span className="text-[11px] font-medium text-amber-700">
                    Indicators are non-conclusive and require human review
                  </span>
                </div>
                <div className="divide-y divide-blue-100">
                  {data.candidates.map((c) => {
                    const pct =
                      c.total_questions > 0
                        ? Math.round((c.answered_count / c.total_questions) * 100)
                        : 0;
                    const isExpanded = expandedCandidate === c.candidate_id;

                    return (
                      <div key={c.candidate_id} className="p-4 hover:bg-blue-50/30">
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <div>
                            <p className="text-sm font-semibold text-slate-900">
                              {c.candidate_name}
                            </p>
                            <p className="text-xs text-slate-500">{c.candidate_email}</p>
                          </div>

                          <div className="flex items-center gap-4">
                            <div className="w-32">
                              <div className="flex justify-between text-[11px] font-medium text-slate-600">
                                <span>
                                  {c.answered_count}/{c.total_questions}
                                </span>
                                <span>{pct}%</span>
                              </div>
                              <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-blue-100">
                                <div
                                  className="h-full bg-[#1E3A8A] transition-all"
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                            </div>

                            <span
                              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                c.connection_status === "online"
                                  ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                  : c.connection_status === "interrupted"
                                  ? "bg-amber-50 text-amber-800 border border-amber-200"
                                  : c.connection_status === "submitted"
                                  ? "bg-blue-50 text-[#1E3A8A] border border-blue-200"
                                  : "bg-slate-100 text-slate-600"
                              }`}
                            >
                              {c.connection_status === "online" && <Wifi className="h-3 w-3" />}
                              {c.connection_status === "interrupted" && (
                                <WifiOff className="h-3 w-3" />
                              )}
                              {c.connection_status === "submitted" && (
                                <CheckCircle2 className="h-3 w-3" />
                              )}
                              {c.connection_status === "not_started" && (
                                <Clock className="h-3 w-3" />
                              )}
                              {c.connection_status.replace("_", " ")}
                            </span>

                            <button
                              onClick={() =>
                                setExpandedCandidate(isExpanded ? null : c.candidate_id)
                              }
                              className="inline-flex items-center gap-1 rounded-md border border-blue-200 bg-blue-50/40 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-blue-100/50"
                            >
                              <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                              {c.incident_flags_count}
                              {isExpanded ? (
                                <ChevronUp className="h-3.5 w-3.5" />
                              ) : (
                                <ChevronDown className="h-3.5 w-3.5" />
                              )}
                            </button>
                          </div>
                        </div>

                        {isExpanded && (
                          <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/60 p-3">
                            <p className="text-[11px] font-bold uppercase tracking-wider text-amber-900">
                              Review Indicators Only — Not Conclusive Evidence of Misconduct
                            </p>
                            {c.recent_incidents.length === 0 ? (
                              <p className="mt-1 text-xs text-slate-600">
                                No events recorded.
                              </p>
                            ) : (
                              <ul className="mt-2 space-y-1 text-xs text-slate-700">
                                {c.recent_incidents.map((inc) => (
                                  <li key={inc.id}>
                                    <span className="font-mono text-[11px] text-slate-500">
                                      {new Date(inc.timestamp).toLocaleTimeString()}
                                    </span>{" "}
                                    · <span className="font-semibold">{inc.event_type}</span>:{" "}
                                    {inc.details}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Broadcast Announcements */}
              <div className="lg:col-span-4 rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/50 p-5 h-fit">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Megaphone className="h-4 w-4 text-[#1E3A8A]" />
                  Live Announcements
                </div>
                <form onSubmit={handleBroadcast} className="mt-3 space-y-2.5">
                  <textarea
                    rows={3}
                    value={announcementText}
                    onChange={(e) => setAnnouncementText(e.target.value)}
                    placeholder="Broadcast a live clarification or time warning to all candidates..."
                    className="w-full rounded-lg border border-blue-200 bg-white p-2.5 text-sm focus:border-[#1E3A8A] focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={sending}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                  >
                    <Send className="h-4 w-4" />
                    Broadcast to Active Candidates
                  </button>
                </form>

                <div className="mt-5 space-y-2 border-t border-blue-100 pt-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Sent Announcements
                  </p>
                  {data.announcements.length === 0 ? (
                    <p className="text-xs text-slate-500">No announcements sent yet.</p>
                  ) : (
                    data.announcements.map((a) => (
                      <div
                        key={a.id}
                        className="rounded-lg border border-blue-100 bg-blue-50/60 p-3 text-xs"
                      >
                        <p className="text-slate-800">{a.message}</p>
                        <p className="mt-1 text-[10px] text-slate-400">
                          {new Date(a.created_at).toLocaleTimeString()}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
