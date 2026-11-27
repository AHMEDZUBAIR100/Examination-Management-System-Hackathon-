"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import { DifficultyDistribution, Exam, Question, User } from "@/lib/types";
import { ArrowLeft, Loader2, Scale, Save, Check } from "lucide-react";

interface ExamFormProps {
  examId?: string;
}

function toLocalInputValue(iso?: string) {
  const d = iso ? new Date(iso) : new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
}

export default function ExamForm({ examId }: ExamFormProps) {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [questions, setQuestions] = useState<Question[]>([]);
  const [candidates, setCandidates] = useState<User[]>([]);

  // Form state
  const [title, setTitle] = useState("");
  const [instructions, setInstructions] = useState("");
  const [startTime, setStartTime] = useState(() => toLocalInputValue());
  const [endTime, setEndTime] = useState(() =>
    toLocalInputValue(new Date(Date.now() + 3600_000 * 4).toISOString())
  );
  const [durationMinutes, setDurationMinutes] = useState(45);
  const [randomizeQuestions, setRandomizeQuestions] = useState(true);
  const [randomizeOptions, setRandomizeOptions] = useState(true);
  const [balancedDifficulty, setBalancedDifficulty] = useState(true);
  const [useQuota, setUseQuota] = useState(false);
  const [quota, setQuota] = useState<DifficultyDistribution>({
    easy: 2,
    medium: 2,
    hard: 1,
  });
  const [selectedQuestionIds, setSelectedQuestionIds] = useState<string[]>([]);
  const [selectedCandidateIds, setSelectedCandidateIds] = useState<string[]>([]);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [qData, cData] = await Promise.all([
          api.getQuestions(),
          api.getCandidates(),
        ]);
        setQuestions(qData);
        setCandidates(cData);

        if (examId) {
          const exam: Exam = await api.getExam(examId);
          setTitle(exam.title);
          setInstructions(exam.instructions);
          setStartTime(toLocalInputValue(exam.start_time));
          setEndTime(toLocalInputValue(exam.end_time));
          setDurationMinutes(exam.duration_minutes);
          setRandomizeQuestions(exam.randomize_questions);
          setRandomizeOptions(exam.randomize_options);
          setBalancedDifficulty(exam.balanced_difficulty);
          if (exam.difficulty_distribution) {
            setUseQuota(true);
            setQuota(exam.difficulty_distribution);
          }
          setSelectedQuestionIds(exam.question_ids || []);
          setSelectedCandidateIds(exam.enrolled_candidate_ids || []);
        } else {
          setSelectedCandidateIds(cData.map((c) => c.id));
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load exam builder data");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [examId]);

  const toggleQuestion = (id: string) => {
    setSelectedQuestionIds((prev) =>
      prev.includes(id) ? prev.filter((q) => q !== id) : [...prev, id]
    );
  };

  const toggleCandidate = (id: string) => {
    setSelectedCandidateIds((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload = {
        title: title.trim(),
        instructions: instructions.trim(),
        start_time: new Date(startTime).toISOString(),
        end_time: new Date(endTime).toISOString(),
        duration_minutes: Number(durationMinutes),
        randomize_questions: randomizeQuestions,
        randomize_options: randomizeOptions,
        balanced_difficulty: balancedDifficulty,
        difficulty_distribution: balancedDifficulty && useQuota ? quota : null,
        question_ids: selectedQuestionIds,
        enrolled_candidate_ids: selectedCandidateIds,
      };
      if (examId) {
        await api.updateExam(examId, payload);
      } else {
        await api.createExam(payload);
      }
      router.push("/examiner");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save examination");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 text-center">
        <Loader2 className="mx-auto h-8 w-8 animate-spin text-[#1E3A8A]" />
      </div>
    );
  }

  const totalSelectedMarks = questions
    .filter((q) => selectedQuestionIds.includes(q.id))
    .reduce((sum, q) => sum + q.marks, 0);

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link
            href="/examiner"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Examiner Studio
          </Link>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            {examId ? "Edit Examination" : "Create New Examination"}
          </h1>
        </div>
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
        >
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          {examId ? "Save Changes" : "Save Draft Examination"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* General Details */}
      <div className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-6 space-y-4">
        <h2 className="text-base font-bold text-slate-900">1. Schedule &amp; Configuration</h2>
        <div>
          <label className="block text-sm font-medium text-slate-700">Examination Title</label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Distributed Systems Final Examination"
            className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/20 px-3 py-2 text-sm focus:bg-white"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700">
            Candidate Instructions
          </label>
          <textarea
            rows={3}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder="Read all questions carefully. Offline answers queue locally."
            className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/20 px-3 py-2 text-sm focus:bg-white"
          />
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-sm font-medium text-slate-700">Start Window</label>
            <input
              type="datetime-local"
              required
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/20 px-3 py-2 text-sm focus:bg-white"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">End Window</label>
            <input
              type="datetime-local"
              required
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
              className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/20 px-3 py-2 text-sm focus:bg-white"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Duration (Minutes)
            </label>
            <input
              type="number"
              min={1}
              required
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/20 px-3 py-2 text-sm focus:bg-white"
            />
          </div>
        </div>

        {/* Randomization & Open Innovation 5.2 */}
        <div className="mt-4 rounded-xl border border-blue-200 bg-blue-50/70 p-4 space-y-3">
          <div className="flex flex-wrap items-center gap-6">
            <label className="flex items-center gap-2 text-sm font-semibold text-[#1E3A8A]">
              <input
                type="checkbox"
                checked={balancedDifficulty}
                onChange={(e) => setBalancedDifficulty(e.target.checked)}
                className="h-4 w-4 accent-[#1E3A8A]"
              />
              <Scale className="h-4 w-4" />
              Stratified Difficulty Balancing (Innovation 5.2)
            </label>
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <input
                type="checkbox"
                checked={randomizeQuestions}
                onChange={(e) => setRandomizeQuestions(e.target.checked)}
                className="h-4 w-4 accent-[#1E3A8A]"
              />
              Randomize Question Order
            </label>
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <input
                type="checkbox"
                checked={randomizeOptions}
                onChange={(e) => setRandomizeOptions(e.target.checked)}
                className="h-4 w-4 accent-[#1E3A8A]"
              />
              Shuffle MCQ Options
            </label>
          </div>
          {balancedDifficulty && (
            <div className="pt-1">
              <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
                <input
                  type="checkbox"
                  checked={useQuota}
                  onChange={(e) => setUseQuota(e.target.checked)}
                  className="h-3.5 w-3.5 accent-[#1E3A8A]"
                />
                Specify exact per-candidate difficulty quota (leave unchecked to stratify all assigned questions)
              </label>
              {useQuota && (
                <div className="mt-2 grid max-w-md grid-cols-3 gap-3">
                  {(["easy", "medium", "hard"] as const).map((d) => (
                    <div key={d}>
                      <label className="block text-xs font-semibold capitalize text-slate-600">
                        {d}
                      </label>
                      <input
                        type="number"
                        min={0}
                        value={quota[d]}
                        onChange={(e) =>
                          setQuota((prev) => ({ ...prev, [d]: Number(e.target.value) }))
                        }
                        className="mt-1 w-full rounded border border-blue-200 bg-white px-2.5 py-1 text-sm"
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Question Selection & Candidate Enrollment */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Questions */}
        <div className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">
              2. Assign Questions ({selectedQuestionIds.length} selected · {totalSelectedMarks} Marks)
            </h2>
            <button
              type="button"
              onClick={() =>
                setSelectedQuestionIds(
                  selectedQuestionIds.length === questions.length
                    ? []
                    : questions.map((q) => q.id)
                )
              }
              className="text-xs font-semibold text-[#1E3A8A] hover:underline"
            >
              {selectedQuestionIds.length === questions.length ? "Clear All" : "Select All"}
            </button>
          </div>
          <div className="mt-4 max-h-96 space-y-2 overflow-y-auto pr-1">
            {questions.map((q) => {
              const checked = selectedQuestionIds.includes(q.id);
              return (
                <div
                  key={q.id}
                  onClick={() => toggleQuestion(q.id)}
                  className={`cursor-pointer rounded-lg border p-3 transition-colors ${
                    checked
                      ? "border-[#1E3A8A] bg-blue-50/80"
                      : "border-blue-100 bg-white hover:bg-blue-50/40"
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div
                      className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                        checked
                          ? "border-[#1E3A8A] bg-[#1E3A8A] text-white"
                          : "border-blue-300 bg-white"
                      }`}
                    >
                      {checked && <Check className="h-3 w-3" />}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
                        <span className="text-slate-700">{q.topic}</span>
                        <span className="text-slate-400">·</span>
                        <span className="capitalize text-[#1E3A8A]">{q.difficulty}</span>
                        <span className="text-slate-400">·</span>
                        <span className="text-slate-500">{q.marks}m</span>
                      </div>
                      <p className="mt-1 text-xs text-slate-800 line-clamp-2">{q.prompt}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Candidates */}
        <div className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-sky-50/40 p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">
              3. Enroll Candidates ({selectedCandidateIds.length} enrolled)
            </h2>
            <button
              type="button"
              onClick={() =>
                setSelectedCandidateIds(
                  selectedCandidateIds.length === candidates.length
                    ? []
                    : candidates.map((c) => c.id)
                )
              }
              className="text-xs font-semibold text-[#1E3A8A] hover:underline"
            >
              {selectedCandidateIds.length === candidates.length ? "Clear All" : "Select All"}
            </button>
          </div>
          <div className="mt-4 max-h-96 space-y-2 overflow-y-auto pr-1">
            {candidates.map((c) => {
              const checked = selectedCandidateIds.includes(c.id);
              return (
                <div
                  key={c.id}
                  onClick={() => toggleCandidate(c.id)}
                  className={`flex cursor-pointer items-center gap-3 rounded-lg border p-3 transition-colors ${
                    checked
                      ? "border-emerald-400 bg-emerald-50/70"
                      : "border-blue-100 bg-white hover:bg-blue-50/40"
                  }`}
                >
                  <div
                    className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                      checked
                        ? "border-emerald-600 bg-emerald-600 text-white"
                        : "border-blue-300 bg-white"
                    }`}
                  >
                    {checked && <Check className="h-3 w-3" />}
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{c.full_name}</p>
                    <p className="text-xs text-slate-500">{c.email}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </form>
  );
}
