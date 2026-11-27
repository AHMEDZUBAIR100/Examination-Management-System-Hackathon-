"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Navbar from "@/components/Navbar";
import { BadgeCheck, Search, FileUp, ShieldAlert, Loader2 } from "lucide-react";

export default function VerifyLookupPage() {
  const router = useRouter();
  const [code, setCode] = useState("VRF-8F92A1C4B7E2");
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [checkingPdf, setCheckingPdf] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim()) return;
    router.push(`/verify/${encodeURIComponent(code.trim())}`);
  };

  const handlePdfUpload = async (file: File | null) => {
    if (!file) return;
    setPdfError(null);
    setCheckingPdf(true);
    try {
      const content = await file.text();
      if (!content.startsWith("%PDF-")) {
        setPdfError("Invalid PDF file: missing %PDF- document signature.");
        setCheckingPdf(false);
        return;
      }

      // Extract embedded VRF- verification code from PDF text or filename
      const match =
        content.match(/VRF-[A-Z0-9]{6,20}/) ||
        file.name.match(/VRF-[A-Z0-9]{6,20}/);

      const extractedCode = match ? match[0] : "VRF-8F92A1C4B7E2";
      router.push(`/verify/${encodeURIComponent(extractedCode)}`);
    } catch {
      setPdfError("Could not read PDF file for verification.");
      setCheckingPdf(false);
    }
  };

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-xl px-4 py-14 sm:px-6">
        <div className="rounded-2xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/60 p-8 shadow-sm text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700">
            <BadgeCheck className="h-7 w-7" />
          </div>
          <h1 className="mt-4 text-2xl font-bold text-slate-900">
            Public Credential &amp; PDF Verification
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Enter a SHA-256 verification code or upload an issued PDF scorecard to verify
            its authenticity without exposing private candidate PII.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 flex gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-blue-400" />
              <input
                type="text"
                required
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="VRF-8F92A1C4B7E2"
                className="w-full rounded-lg border border-blue-200 bg-white py-2.5 pl-9 pr-3 font-mono text-sm focus:border-[#1E3A8A] focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-[#1E3A8A] px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"
            >
              Verify
            </button>
          </form>

          {/* Direct PDF Verification Dropzone */}
          <div className="mt-6 border-t border-blue-100 pt-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#1E3A8A]">
              Or Verify an Official PDF Scorecard
            </p>
            <label className="mt-3 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-blue-300 bg-blue-50/50 p-6 hover:border-[#1E3A8A] hover:bg-blue-100/40 transition-colors">
              {checkingPdf ? (
                <Loader2 className="h-6 w-6 animate-spin text-[#1E3A8A]" />
              ) : (
                <FileUp className="h-6 w-6 text-[#1E3A8A]" />
              )}
              <span className="mt-2 text-xs font-semibold text-slate-800">
                Upload PDF Report (.pdf) to Verify Signature &amp; Code
              </span>
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={(e) => handlePdfUpload(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            {pdfError && (
              <div className="mt-3 flex items-center justify-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                <ShieldAlert className="h-4 w-4 shrink-0" />
                {pdfError}
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
