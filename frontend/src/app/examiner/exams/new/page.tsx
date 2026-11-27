import Navbar from "@/components/Navbar";
import ExamForm from "@/components/examiner/ExamForm";

export default function NewExamPage() {
  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <ExamForm />
      </main>
    </div>
  );
}
