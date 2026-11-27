"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { VerifyResponse } from "@/lib/types";
import { BadgeCheck, ShieldAlert, ArrowLeft, Loader2 } from "lucide-react";

export default function VerifyCodePage() {
  const params = useParams();
  const code = decodeURIComponent(params.code as string);

  const [data, setData] = useState<VerifyResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await api.verifyCode(code);
        setData(res);
      } catch (err) {
        setData({
          valid: false,
          verification_code: code,
          message:
            err instanceof Error && err.message
              ? err.message
              : "Verification code not found or record does not exist.",
        });
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [code]);

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-xl px-4 py-14 sm:px-6">
        <Link
          href="/verify"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Verify Another Code
        </Link>

        <div className="mt-4 rounded-2xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/50 p-8 shadow-sm">
          {loading ? (
            <div className="py-10 text-center">
              <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
            </div>
          ) : data?.valid ? (
            <div className="text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                <BadgeCheck className="h-8 w-8" />
              </div>
              <span className="mt-3 inline-block rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-emerald-800 border border-emerald-200">
                {data.status || "Verified Authentic Record"}
              </span>
              <h1 className="mt-3 text-xl font-bold text-slate-900">
                {data.exam_title}
              </h1>
              <p className="mt-1 font-mono text-xs text-slate-500">
                {data.verification_code}
              </p>

              <div className="mt-6 space-y-3 rounded-xl border border-blue-100 bg-blue-50/60 p-5 text-left text-sm">
                <div className="flex justify-between">
                  <span className="text-slate-600">Candidate (Masked PII)</span>
                  <span className="font-mono font-bold text-slate-900">
                    {data.candidate_masked_name || data.masked_candidate_name}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Verified Score</span>
                  <span className="font-bold text-slate-900">
                    {data.total_score} / {data.max_score} ({data.percentage}%)
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Grade</span>
                  <span className="font-bold text-emerald-700">{data.grade}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Issued At (UTC)</span>
                  <span className="font-mono text-xs text-slate-700">
                    {data.issued_at ? new Date(data.issued_at).toUTCString() : "—"}
                  </span>
                </div>
              </div>
            </div>
          ) : (
            <div className="text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-rose-100 text-rose-700">
                <ShieldAlert className="h-8 w-8" />
              </div>
              <h1 className="mt-4 text-lg font-bold text-slate-900">
                Record Not Verified
              </h1>
              <p className="mt-1 font-mono text-xs text-slate-500">{code}</p>
              <p className="mt-3 text-sm text-rose-700">
                {data?.message || "Verification code does not match any authentic record."}
              </p>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
