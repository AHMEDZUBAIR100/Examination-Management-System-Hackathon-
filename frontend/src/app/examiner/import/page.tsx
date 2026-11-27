"use client";

import React, { useState } from "react";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { ImportResponse } from "@/lib/types";
import {
  ArrowLeft,
  Upload,
  Download,
  CheckCircle2,
  AlertTriangle,
  Loader2,
  FileCheck2,
} from "lucide-react";

const SAMPLE_QUESTIONS_CSV = `topic,difficulty,question_type,prompt,marks,negative_marks,option_1,option_2,option_3,option_4,correct_options,marking_scheme
Algorithms,easy,single_mcq,What is the worst-case time complexity of binary search?,2,0.5,O(log n),O(n),O(n log n),O(1),1,exact
Databases,extreme,single_mcq,Invalid difficulty test row for validation demo,2,0,Yes,No,,,1,exact`;

const SAMPLE_USERS_CSV = `email,full_name,role,password
candidate16@exam.edu,Grace Hopper,candidate,Candidate123!
examiner3@exam.edu,Edsger Dijkstra,examiner,Examiner123!`;

export default function BulkImportPage() {
  const [importType, setImportType] = useState<"questions" | "users">("questions");
  const [file, setFile] = useState<File | null>(null);
  const [pdfVerified, setPdfVerified] = useState<boolean | null>(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<ImportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const downloadTemplate = (type: "questions" | "users") => {
    const content = type === "questions" ? SAMPLE_QUESTIONS_CSV : SAMPLE_USERS_CSV;
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `sample_${type}_template.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleFileSelect = async (selected: File | null) => {
    setFile(selected);
    setError(null);
    setResult(null);
    setPdfVerified(null);

    if (selected && selected.name.toLowerCase().endsWith(".pdf")) {
      const header = await selected.slice(0, 8).text();
      const valid = header.startsWith("%PDF-");
      setPdfVerified(valid);
      if (!valid) {
        setError("PDF verification failed: missing valid %PDF- file signature.");
      }
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    if (file.name.toLowerCase().endsWith(".pdf") && pdfVerified === false) {
      setError("Cannot import: uploaded PDF failed integrity signature verification.");
      return;
    }
    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.importFile(importType, file);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bulk import failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        <Link
          href="/examiner"
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Examiner Studio
        </Link>

        <h1 className="mt-2 text-2xl font-bold text-slate-900">
          Bulk CSV / JSON / PDF Data Import
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Import questions or user accounts from CSV, JSON, or verified PDF files with
          row-by-row validation.
        </p>

        <div className="mt-6 rounded-2xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setImportType("questions");
                  setResult(null);
                }}
                className={`rounded-lg px-4 py-2 text-sm font-semibold ${
                  importType === "questions"
                    ? "bg-[#1E3A8A] text-white"
                    : "bg-blue-50 text-slate-700 border border-blue-200"
                }`}
              >
                Import Questions
              </button>
              <button
                type="button"
                onClick={() => {
                  setImportType("users");
                  setResult(null);
                }}
                className={`rounded-lg px-4 py-2 text-sm font-semibold ${
                  importType === "users"
                    ? "bg-[#1E3A8A] text-white"
                    : "bg-blue-50 text-slate-700 border border-blue-200"
                }`}
              >
                Import Users
              </button>
            </div>

            <button
              type="button"
              onClick={() => downloadTemplate(importType)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-2 text-xs font-semibold text-[#1E3A8A] hover:bg-blue-100/70"
            >
              <Download className="h-3.5 w-3.5 text-[#1E3A8A]" />
              Download Sample {importType === "questions" ? "Questions" : "Users"} CSV
            </button>
          </div>

          <form onSubmit={handleUpload} className="space-y-4">
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-blue-300 bg-blue-50/50 p-10 text-center hover:border-[#1E3A8A] hover:bg-blue-100/40 transition-colors">
              <Upload className="h-8 w-8 text-[#1E3A8A]" />
              <p className="mt-2 text-sm font-semibold text-slate-900">
                {file ? file.name : "Click to select a .csv, .json, or .pdf file"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Supports CSV/JSON (SPEC.md §9.1) and signature-verified PDF documents
              </p>
              {pdfVerified === true && (
                <span className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                  <FileCheck2 className="h-3.5 w-3.5" />
                  Valid PDF Signature Verified (%PDF-)
                </span>
              )}
              <input
                type="file"
                accept=".csv,.json,.pdf,application/pdf,text/csv,application/json"
                onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            <button
              type="submit"
              disabled={!file || uploading || pdfVerified === false}
              className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
            >
              {uploading && <Loader2 className="h-4 w-4 animate-spin" />}
              Run Validated Import
            </button>
          </form>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}

          {result && (
            <div className="space-y-4 border-t border-blue-100 pt-5">
              <div className="flex flex-wrap gap-4">
                <div className="inline-flex items-center gap-2 rounded-lg bg-emerald-50 px-4 py-2 text-sm font-semibold text-emerald-800 border border-emerald-200">
                  <CheckCircle2 className="h-4 w-4" />
                  Imported: {result.imported_count}
                </div>
                <div className="inline-flex items-center gap-2 rounded-lg bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-800 border border-amber-200">
                  <AlertTriangle className="h-4 w-4" />
                  Failed Rows: {result.failed_count}
                </div>
              </div>

              {result.errors.length > 0 && (
                <div className="overflow-hidden rounded-xl border border-rose-200">
                  <table className="min-w-full divide-y divide-rose-200 text-xs">
                    <thead className="bg-rose-50 text-rose-900">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Row</th>
                        <th className="px-4 py-2.5 text-left">Field</th>
                        <th className="px-4 py-2.5 text-left">Validation Error</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-rose-100 bg-white">
                      {result.errors.map((err, i) => (
                        <tr key={i}>
                          <td className="px-4 py-2.5 font-mono font-bold">#{err.row}</td>
                          <td className="px-4 py-2.5 font-semibold">{err.field}</td>
                          <td className="px-4 py-2.5 text-rose-700">{err.message}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
