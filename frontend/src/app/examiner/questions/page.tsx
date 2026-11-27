"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import {
  Difficulty,
  MarkingScheme,
  Question,
  QuestionOption,
  QuestionType,
} from "@/lib/types";
import {
  Plus,
  Search,
  Edit2,
  Trash2,
  X,
  Loader2,
  ArrowLeft,
  CheckCircle2,
} from "lucide-react";

const DIFF_BADGE: Record<Difficulty, string> = {
  easy: "bg-emerald-50 text-emerald-700 border-emerald-200",
  medium: "bg-amber-50 text-amber-800 border-amber-200",
  hard: "bg-rose-50 text-rose-700 border-rose-200",
};

const PREDEFINED_TOPICS = [
  "Algorithms",
  "Databases",
  "Networks",
  "Operating Systems",
  "Distributed Systems",
  "Data Structures",
  "Software Engineering",
  "Cybersecurity",
];

export default function QuestionBankPage() {
  const [questions, setQuestions] = useState<Question[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [topicFilter, setTopicFilter] = useState("");
  const [diffFilter, setDiffFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Modal State
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [topic, setTopic] = useState("Algorithms");
  const [difficulty, setDifficulty] = useState<Difficulty>("medium");
  const [questionType, setQuestionType] = useState<QuestionType>("single_mcq");
  const [prompt, setPrompt] = useState("");
  const [marks, setMarks] = useState(2);
  const [negativeMarks, setNegativeMarks] = useState(0);
  const [markingScheme, setMarkingScheme] = useState<MarkingScheme>("exact");
  const [explanation, setExplanation] = useState("");
  const [options, setOptions] = useState<QuestionOption[]>([
    { id: "opt_1", text: "" },
    { id: "opt_2", text: "" },
    { id: "opt_3", text: "" },
    { id: "opt_4", text: "" },
  ]);
  const [correctIds, setCorrectIds] = useState<string[]>(["opt_1"]);
  const [saving, setSaving] = useState(false);

  const loadQuestions = async () => {
    setLoading(true);
    try {
      const data = await api.getQuestions();
      setQuestions(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load questions");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    const init = async () => {
      try {
        const data = await api.getQuestions();
        if (active) setQuestions(data);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load questions");
      } finally {
        if (active) setLoading(false);
      }
    };
    void init();
    return () => {
      active = false;
    };
  }, []);

  const openCreateModal = () => {
    setEditingId(null);
    setTopic("Algorithms");
    setDifficulty("medium");
    setQuestionType("single_mcq");
    setPrompt("");
    setMarks(2);
    setNegativeMarks(0.5);
    setMarkingScheme("exact");
    setExplanation("");
    setOptions([
      { id: "opt_1", text: "" },
      { id: "opt_2", text: "" },
      { id: "opt_3", text: "" },
      { id: "opt_4", text: "" },
    ]);
    setCorrectIds(["opt_1"]);
    setModalOpen(true);
  };

  const openEditModal = (q: Question) => {
    setEditingId(q.id);
    setTopic(q.topic);
    setDifficulty(q.difficulty);
    setQuestionType(q.question_type);
    setPrompt(q.prompt);
    setMarks(q.marks);
    setNegativeMarks(q.negative_marks);
    setMarkingScheme(q.marking_scheme);
    setExplanation(q.explanation || "");
    setOptions(
      q.options.length > 0
        ? q.options
        : [
            { id: "opt_1", text: "" },
            { id: "opt_2", text: "" },
          ]
    );
    setCorrectIds(q.correct_option_ids);
    setModalOpen(true);
  };

  const toggleCorrectOption = (optId: string) => {
    if (questionType === "single_mcq") {
      setCorrectIds([optId]);
    } else {
      setCorrectIds((prev) =>
        prev.includes(optId) ? prev.filter((id) => id !== optId) : [...prev, optId]
      );
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const parsedMarks = Number(marks);
    const parsedNeg = Number(negativeMarks);
    if (parsedMarks <= 0) {
      setError("Marks must be greater than 0.");
      return;
    }
    if (parsedNeg < 0 || parsedNeg > parsedMarks) {
      setError("Negative marks cannot be negative or greater than normal marks.");
      return;
    }

    const validOptions =
      questionType === "written"
        ? []
        : options.filter((o) => o.text.trim().length > 0);
    const validCorrectIds =
      questionType === "written"
        ? []
        : correctIds.filter((id) => validOptions.some((o) => o.id === id));

    if (questionType !== "written") {
      if (validOptions.length < 2) {
        setError("MCQ questions must have at least 2 non-empty options.");
        return;
      }
      if (validCorrectIds.length === 0) {
        setError("Please mark at least one non-empty option as correct.");
        return;
      }
      if (questionType === "single_mcq" && validCorrectIds.length !== 1) {
        setError("Single MCQ questions must have exactly one correct option.");
        return;
      }
    }

    setSaving(true);
    try {
      const payload = {
        topic: topic.trim(),
        difficulty,
        question_type: questionType,
        prompt: prompt.trim(),
        options: validOptions,
        correct_option_ids: validCorrectIds,
        marks: Number(marks),
        negative_marks: Number(negativeMarks),
        marking_scheme: markingScheme,
        explanation: explanation.trim() || null,
      };

      if (editingId) {
        await api.updateQuestion(editingId, payload);
      } else {
        await api.createQuestion(payload);
      }
      setModalOpen(false);
      await loadQuestions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save question");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this question from the question bank?")) return;
    try {
      await api.deleteQuestion(id);
      setQuestions((prev) => prev.filter((q) => q.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete question");
    }
  };

  const topics = Array.from(
    new Set([...PREDEFINED_TOPICS, ...questions.map((q) => q.topic)])
  );
  const filtered = questions.filter((q) => {
    if (topicFilter && q.topic !== topicFilter) return false;
    if (diffFilter && q.difficulty !== diffFilter) return false;
    if (typeFilter && q.question_type !== typeFilter) return false;
    if (search) {
      const s = search.toLowerCase();
      return q.prompt.toLowerCase().includes(s) || q.topic.toLowerCase().includes(s);
    }
    return true;
  });

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Link
              href="/examiner"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E3A8A] hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Examiner Studio
            </Link>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">Question Bank</h1>
            <p className="text-sm text-slate-600">
              Reusable repository supporting Single MCQ, Multi-Select, and Written questions.
            </p>
          </div>
          <button
            onClick={openCreateModal}
            className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"
          >
            <Plus className="h-4 w-4" />
            New Question
          </button>
        </div>

        {/* Filters */}
        <div className="mt-6 grid gap-3 sm:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-blue-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search prompt..."
              className="w-full rounded-lg border border-blue-200 bg-white py-2 pl-9 pr-3 text-sm focus:border-[#1E3A8A] focus:outline-none"
            />
          </div>
          <select
            value={topicFilter}
            onChange={(e) => setTopicFilter(e.target.value)}
            className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Topics</option>
            {topics.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <select
            value={diffFilter}
            onChange={(e) => setDiffFilter(e.target.value)}
            className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Difficulties</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Types</option>
            <option value="single_mcq">Single MCQ</option>
            <option value="multi_select">Multi-Select</option>
            <option value="written">Written Response</option>
          </select>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {/* Question List */}
        <div className="mt-6 space-y-3">
          {loading ? (
            <div className="py-16 text-center">
              <Loader2 className="mx-auto h-7 w-7 animate-spin text-[#1E3A8A]" />
            </div>
          ) : (
            filtered.map((q) => (
              <div
                key={q.id}
                className="rounded-xl border border-blue-200 bg-gradient-to-br from-white to-blue-50/40 p-5 shadow-xs"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-2 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-blue-100/80 px-2 py-0.5 text-xs font-semibold text-blue-900">
                        {q.topic}
                      </span>
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${
                          DIFF_BADGE[q.difficulty]
                        }`}
                      >
                        {q.difficulty}
                      </span>
                      <span className="rounded bg-sky-50 border border-sky-200 px-2 py-0.5 text-xs font-medium text-sky-800">
                        {q.question_type.replace("_", " ")}
                      </span>
                      <span className="text-xs font-semibold text-slate-600">
                        +{q.marks} Marks
                        {q.negative_marks > 0 ? ` / -${q.negative_marks} Neg` : ""}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-slate-900">{q.prompt}</p>
                    {q.options.length > 0 && (
                      <div className="grid gap-1.5 pt-1 sm:grid-cols-2">
                        {q.options.map((opt) => {
                          const isCorr = q.correct_option_ids.includes(opt.id);
                          return (
                            <div
                              key={opt.id}
                              className={`flex items-center gap-2 rounded-md border px-2.5 py-1.5 text-xs ${
                                isCorr
                                  ? "border-emerald-200 bg-emerald-50 font-semibold text-emerald-800"
                                  : "border-blue-100 bg-blue-50/50 text-slate-700"
                              }`}
                            >
                              {isCorr && <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />}
                              <span>{opt.text}</span>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => openEditModal(q)}
                      className="rounded-lg p-2 text-slate-500 hover:bg-blue-50 hover:text-[#1E3A8A]"
                      title="Edit Question"
                    >
                      <Edit2 className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(q.id)}
                      className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                      title="Delete Question"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </main>

      {/* Create / Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/50 p-4">
          <div className="my-8 w-full max-w-2xl rounded-2xl border border-blue-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">
                {editingId ? "Edit Question" : "Create New Question"}
              </h2>
              <button
                onClick={() => setModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-blue-50"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {error && (
              <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSave} className="mt-4 space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Topic</label>
                  <select
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                  >
                    {topics.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Difficulty
                  </label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value as Difficulty)}
                    className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                  >
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Type</label>
                  <select
                    value={questionType}
                    onChange={(e) => setQuestionType(e.target.value as QuestionType)}
                    className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                  >
                    <option value="single_mcq">Single MCQ</option>
                    <option value="multi_select">Multi-Select</option>
                    <option value="written">Written Response</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Question Prompt
                </label>
                <textarea
                  required
                  rows={3}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Marks</label>
                  <input
                    type="number"
                    step="0.5"
                    min="0.5"
                    required
                    value={marks}
                    onChange={(e) => {
                      const nextMarks = Number(e.target.value);
                      setMarks(nextMarks);
                      if (nextMarks > 0 && negativeMarks > nextMarks) {
                        setNegativeMarks(nextMarks);
                      }
                    }}
                    className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Negative Marks (Max {marks})
                  </label>
                  <input
                    type="number"
                    step="0.25"
                    min="0"
                    max={marks}
                    required
                    value={negativeMarks}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      setNegativeMarks(val > marks ? marks : Math.max(0, val));
                    }}
                    className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                  />
                </div>
                {questionType === "multi_select" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700">
                      Multi-Select Scoring
                    </label>
                    <select
                      value={markingScheme}
                      onChange={(e) => setMarkingScheme(e.target.value as MarkingScheme)}
                      className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                    >
                      <option value="exact">Exact Match</option>
                      <option value="partial">Partial Credit</option>
                    </select>
                  </div>
                )}
              </div>

              {questionType !== "written" && (
                <div className="space-y-2">
                  <label className="block text-xs font-semibold text-slate-700">
                    Options (Check the correct answer{questionType === "multi_select" ? "s" : ""})
                  </label>
                  {options.map((opt, idx) => (
                    <div key={opt.id} className="flex items-center gap-2">
                      <input
                        type={questionType === "single_mcq" ? "radio" : "checkbox"}
                        name="correct_option"
                        checked={correctIds.includes(opt.id)}
                        onChange={() => toggleCorrectOption(opt.id)}
                        className="h-4 w-4 accent-[#1E3A8A]"
                      />
                      <input
                        type="text"
                        placeholder={`Option ${idx + 1}`}
                        value={opt.text}
                        onChange={(e) => {
                          const val = e.target.value;
                          setOptions((prev) =>
                            prev.map((item) =>
                              item.id === opt.id ? { ...item, text: val } : item
                            )
                          );
                        }}
                        className="flex-1 rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-1.5 text-sm"
                      />
                    </div>
                  ))}
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Explanation (Optional, shown after publication)
                </label>
                <input
                  type="text"
                  value={explanation}
                  onChange={(e) => setExplanation(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-blue-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-blue-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
                >
                  {saving && <Loader2 className="h-4 w-4 animate-spin" />}
                  Save Question
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
