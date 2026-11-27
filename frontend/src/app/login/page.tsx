"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import {
  ShieldCheck,
  Mail,
  Lock,
  AlertCircle,
  Loader2,
  UserCog,
  GraduationCap,
  BookOpenCheck,
  BadgeCheck,
  LogIn,
} from "lucide-react";
import { api } from "@/lib/api";

const DEMO_ACCOUNTS = [
  {
    role: "Administrator",
    email: "admin@exam.edu",
    password: "Admin123!",
    name: "System Administrator",
    icon: UserCog,
    badge: "bg-sky-50 text-sky-900 border-sky-200 hover:bg-sky-100/70",
  },
  {
    role: "Examiner 1",
    email: "examiner@exam.edu",
    password: "Examiner123!",
    name: "Dr. Sarah Connor",
    icon: BookOpenCheck,
    badge: "bg-blue-50 text-[#1E3A8A] border-blue-200 hover:bg-blue-100/70",
  },
  {
    role: "Examiner 2",
    email: "examiner2@exam.edu",
    password: "Examiner123!",
    name: "Prof. Alan Turing",
    icon: BookOpenCheck,
    badge: "bg-indigo-50 text-indigo-900 border-indigo-200 hover:bg-indigo-100/70",
  },
  {
    role: "Candidate (Primary)",
    email: "candidate@exam.edu",
    password: "Candidate123!",
    name: "Alice Smith",
    icon: GraduationCap,
    badge: "bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-emerald-100/70",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const performLogin = async (loginEmail: string, loginPassword: string) => {
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(loginEmail, loginPassword);
      if (res.user.role === "admin") router.push("/admin");
      else if (res.user.role === "examiner") router.push("/examiner");
      else router.push("/candidate");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin(email, password);
  };

  return (
    <div className="min-h-screen flex flex-col bg-transparent">
      <Navbar />

      <div className="flex-1 flex flex-col justify-center px-4 py-12 sm:px-6 lg:px-8">
        <div className="mx-auto w-full max-w-md">
          <div className="card-3d overflow-hidden border-blue-200 bg-white shadow-lg">
            <div className="bg-gradient-to-r from-blue-50 via-white to-blue-50/70 border-b border-blue-100 px-8 py-5 flex items-center gap-3">
              <div className="badge-3d flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-b from-[#2563eb] to-[#1E3A8A] text-white shadow-xs">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-900">Sign in to ExamCore</h2>
                <p className="text-xs text-slate-600">
                  Administrators, Examiners &amp; Candidates
                </p>
              </div>
            </div>

            <div className="p-8">
              {error && (
                <div className="card-3d mb-4 flex items-start gap-2 border-rose-300 bg-rose-50 p-3 text-sm text-rose-700">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                  <span>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700">
                    Institutional Email
                  </label>
                  <div className="relative mt-1.5">
                    <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-blue-500" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="examiner@exam.edu"
                      className="input-3d w-full py-2.5 pl-10 pr-3 text-sm text-slate-900 placeholder:text-slate-400"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-slate-700">Password</label>
                  <div className="relative mt-1.5">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-blue-500" />
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="input-3d w-full py-2.5 pl-10 pr-3 text-sm text-slate-900 placeholder:text-slate-400"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="btn-3d-primary flex h-11 w-full items-center justify-center gap-2 rounded-lg text-sm font-semibold shadow-sm disabled:opacity-60"
                >
                  {loading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <LogIn className="h-4 w-4" />
                  )}
                  Sign In
                </button>
              </form>

              {/* One-Click Demo Credentials */}
              <div className="card-3d mt-7 border-blue-200 bg-blue-50/40 p-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#1E3A8A]">
                  One-Click Demo Credentials (SPEC.md §1.1)
                </p>
                <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {DEMO_ACCOUNTS.map((acc) => {
                    const Icon = acc.icon;
                    return (
                      <button
                        key={acc.email}
                        type="button"
                        disabled={loading}
                        onClick={() => {
                          setEmail(acc.email);
                          setPassword(acc.password);
                          performLogin(acc.email, acc.password);
                        }}
                        className={`card-3d card-3d-interactive flex items-center gap-2.5 p-2.5 text-left ${acc.badge}`}
                      >
                        <Icon className="h-4 w-4 shrink-0" />
                        <div className="min-w-0">
                          <p className="truncate text-xs font-bold">{acc.role}</p>
                          <p className="truncate text-[11px] opacity-80">{acc.email}</p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>

          <div className="mt-6 text-center">
            <Link
              href="/verify"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-[#1E3A8A]"
            >
              <BadgeCheck className="h-4 w-4 text-emerald-600" />
              Verify a Certificate or Scorecard QR Code
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
