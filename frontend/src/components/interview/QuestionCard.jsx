import { Bookmark, Sparkles } from "lucide-react";
import Badge from "../common/Badge.jsx";
import Card from "../common/Card.jsx";

export default function QuestionCard({ question, questionNumber }) {
  if (!question) return null;

  return (
    <Card as="article" className="relative overflow-hidden border-slate-200 p-6 sm:p-8">
      <div aria-hidden="true" className="absolute -right-10 -top-12 h-40 w-40 rounded-full bg-brand-50 blur-3xl" />
      <div className="relative">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-700">
              <Sparkles aria-hidden="true" className="h-4 w-4" />
            </span>
            <span className="text-sm font-semibold text-slate-700">Question {questionNumber}</span>
            {question.is_followup && <Badge tone="brand">Follow-up of previous question</Badge>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {question.source === "resume" && <Badge tone="info">From your resume</Badge>}
            <Badge tone="neutral"><Bookmark aria-hidden="true" className="mr-1 h-3 w-3" />{question.topic}</Badge>
          </div>
        </div>
        <h2 className="mt-7 max-w-2xl text-xl font-semibold leading-relaxed tracking-tight text-slate-950 sm:text-2xl">
          {question.text}
        </h2>
        <div className="mt-6 flex items-center gap-2 border-t border-slate-100 pt-4">
          <span className="text-xs font-medium uppercase tracking-wide text-slate-400">Difficulty</span>
          <Badge tone={question.difficulty === "hard" ? "warning" : question.difficulty === "easy" ? "success" : "neutral"} className="capitalize">
            {question.difficulty}
          </Badge>
        </div>
      </div>
    </Card>
  );
}
