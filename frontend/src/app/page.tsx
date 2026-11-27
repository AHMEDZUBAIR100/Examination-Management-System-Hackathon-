import Link from "next/link";
import {
  ShieldCheck,
  Clock,
  WifiOff,
  Scale,
  BadgeCheck,
  ArrowRight,
  Lock,
  Layers,
} from "lucide-react";
import Navbar from "@/components/Navbar";

export default function HomePage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F0F6FF]">
      <Navbar />

      <main className="flex-1">
        {/* Hero */}
        <section className="border-b border-blue-100 bg-gradient-to-b from-blue-50/90 to-white">
          <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
            <div className="max-w-3xl">
              <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-[#1E3A8A]">
                <ShieldCheck className="h-3.5 w-3.5" />
                Technoverse 5.0 · Secure Examination Platform
              </div>
              <h1 className="mt-5 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
                High-Integrity Online Examinations, Built for Real-World Networks.
              </h1>
              <p className="mt-4 text-lg text-slate-600 leading-relaxed">
                ExamCore enforces server-authoritative timing, immutable attempt snapshots,
                stratified difficulty balancing, and failure-resilient offline answer synchronization
                with cryptographically verifiable scorecards.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  href="/login"
                  className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-blue-800 transition-colors"
                >
                  Enter Examination Portal
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/verify"
                  className="inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50/70 px-5 py-3 text-sm font-semibold text-[#1E3A8A] hover:bg-blue-100/70 transition-colors"
                >
                  <BadgeCheck className="h-4 w-4 text-emerald-600" />
                  Verify Official Scorecard
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Architecture & Innovation Highlights */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-blue-200 bg-blue-50/70 p-6 shadow-xs">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-[#1E3A8A] ring-1 ring-blue-200">
                <Scale className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900">
                Stratified Difficulty Balancing
              </h3>
              <p className="mt-2 text-sm text-slate-600">
                Every candidate receives an identical distribution of Easy, Medium, and Hard
                questions across topics while randomizing question and option order.
              </p>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-6 shadow-xs">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-emerald-700 ring-1 ring-emerald-200">
                <WifiOff className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900">
                Offline-Resilient Sync Queue
              </h3>
              <p className="mt-2 text-sm text-slate-600">
                Network drops never lose candidate progress. Answers queue locally in storage and
                flush idempotently upon reconnection.
              </p>
            </div>

            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-6 shadow-xs">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-amber-700 ring-1 ring-amber-200">
                <Clock className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900">
                Server-Authoritative Clock
              </h3>
              <p className="mt-2 text-sm text-slate-600">
                Countdown timers synchronize against server UTC timestamps, making attempts immune
                to local device clock tampering.
              </p>
            </div>

            <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-6 shadow-xs">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-sky-700 ring-1 ring-sky-200">
                <Lock className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900">
                Verifiable PDF &amp; QR Reports
              </h3>
              <p className="mt-2 text-sm text-slate-600">
                Published scorecards include a SHA-256 verification code and QR seal verifiable
                publicly without exposing private PII.
              </p>
            </div>
          </div>

          {/* Role Portals Quick Reference */}
          <div className="mt-10 rounded-xl border border-blue-200 bg-white/95 p-6 shadow-xs">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Layers className="h-4 w-4 text-[#1E3A8A]" />
              Role-Based Portals
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-3">
              <Link
                href="/login"
                className="rounded-lg border border-sky-200 bg-sky-50/60 p-4 hover:border-[#1E3A8A] hover:bg-sky-50 transition-colors"
              >
                <p className="text-xs font-semibold uppercase tracking-wider text-sky-800">
                  Administrator
                </p>
                <p className="mt-1 font-semibold text-slate-900">User &amp; Role Governance</p>
                <p className="mt-1 text-xs text-slate-600">
                  Create accounts, assign RBAC roles, and toggle account access.
                </p>
              </Link>
              <Link
                href="/login"
                className="rounded-lg border border-blue-200 bg-blue-50/60 p-4 hover:border-[#1E3A8A] hover:bg-blue-50 transition-colors"
              >
                <p className="text-xs font-semibold uppercase tracking-wider text-[#1E3A8A]">
                  Examiner
                </p>
                <p className="mt-1 font-semibold text-slate-900">Authoring, Monitor &amp; Grading</p>
                <p className="mt-1 text-xs text-slate-600">
                  Question bank, sandbox previews, live proctoring, analytics, and manual grading.
                </p>
              </Link>
              <Link
                href="/login"
                className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-4 hover:border-emerald-600 hover:bg-emerald-50 transition-colors"
              >
                <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">
                  Candidate
                </p>
                <p className="mt-1 font-semibold text-slate-900">Examination Workspace</p>
                <p className="mt-1 text-xs text-slate-600">
                  Distraction-free exam room, digital scratchpad, accessibility themes, and PDF reports.
                </p>
              </Link>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
