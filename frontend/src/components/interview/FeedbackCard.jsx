import { CheckCircle2, Lightbulb, Target } from "lucide-react";
import Card from "../common/Card.jsx";
import ScoreBadge from "./ScoreBadge.jsx";
import { formatScore } from "../../utils/formatScore.js";
import { getScoreTone } from "../../utils/scoreTone.js";

const rubricDimensions = [
  ["Correctness", "correctness"],
  ["Relevance", "relevance"],
  ["Depth", "depth"],
  ["Clarity", "clarity"],
];

function EvidenceList({ title, items, emptyMessage, tone = "neutral" }) {
  const styles = {
    success: {
      icon: "bg-emerald-50 text-emerald-600",
      bullet: "bg-emerald-500",
    },
    warning: {
      icon: "bg-amber-50 text-amber-700",
      bullet: "bg-amber-500",
    },
    neutral: {
      icon: "bg-slate-100 text-slate-600",
      bullet: "bg-slate-400",
    },
  };
  const appearance = styles[tone];

  return (
    <section className="rounded-xl border border-slate-200/80 bg-white p-4">
      <div className="flex items-center gap-2">
        <span className={`flex h-7 w-7 items-center justify-center rounded-lg ${appearance.icon}`}>
          {tone === "success" ? <CheckCircle2 className="h-4 w-4" /> : <Target className="h-4 w-4" />}
        </span>
        <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      </div>
      {items.length > 0 ? (
        <ul className="mt-3 space-y-2">
          {items.map((item, index) => (
            <li key={`${title}-${index}`} className="flex gap-2 text-sm leading-6 text-slate-600">
              <span aria-hidden="true" className={`mt-2 h-1.5 w-1.5 shrink-0 rounded-full ${appearance.bullet}`} />
              {item}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-sm leading-6 text-slate-500">{emptyMessage}</p>
      )}
    </section>
  );
}

function RubricBar({ label, score }) {
  const tone = getScoreTone(score);
  const barColor = {
    success: "bg-emerald-500",
    warning: "bg-amber-500",
    danger: "bg-red-500",
  }[tone];

  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="text-slate-600">{label}</span>
        <span className="font-semibold tabular-nums text-slate-700">
          {formatScore(score)} / 10
        </span>
      </div>
      <div
        className="h-1.5 overflow-hidden rounded-full bg-slate-200"
        role="meter"
        aria-label={`${label} score`}
        aria-valuemin={0}
        aria-valuemax={10}
        aria-valuenow={score}
      >
        <div
          className={`h-full rounded-full ${barColor}`}
          style={{ width: `${Math.min(10, Math.max(0, score)) * 10}%` }}
        />
      </div>
    </div>
  );
}

export default function FeedbackCard({ evaluation }) {
  if (!evaluation) return null;

  return (
    <Card as="article" aria-label="Answer evaluation" className="space-y-6">
      <div className="flex flex-col gap-5 border-b border-slate-100 pb-5 sm:flex-row sm:items-start sm:justify-between">
        <div className="max-w-lg">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-600">Answer review</p>
          <h2 className="mt-1 text-lg font-semibold text-slate-950">Here’s how you did</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">{evaluation.feedback}</p>
        </div>
        <div className="w-full rounded-xl bg-slate-50 p-4 sm:max-w-56">
          <ScoreBadge label="Overall" score={evaluation.overall_score} />
          <div className="mt-3 grid gap-2 border-t border-slate-200 pt-3">
            {rubricDimensions.map(([label, field]) => (
              <RubricBar key={field} label={label} score={evaluation[field]} />
            ))}
          </div>
        </div>
      </div>

      {evaluation.confidence === "low" && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          Low confidence: the question or answer may have been ambiguous.
        </p>
      )}

      <div className="grid gap-3 md:grid-cols-2">
        <EvidenceList
          title="What went well"
          items={evaluation.strengths || []}
          emptyMessage="Keep building on your explanation with concrete evidence."
          tone="success"
        />
        <EvidenceList
          title="Areas to strengthen"
          items={evaluation.weaknesses || []}
          emptyMessage="No specific weaknesses were identified."
          tone="warning"
        />
      </div>

      <EvidenceList
        title="Points to revisit"
        items={evaluation.missing_points || []}
        emptyMessage="You covered the expected key points."
        tone="warning"
      />

      <details className="group rounded-xl border border-brand-100 bg-brand-50/50 p-4">
        <summary className="flex cursor-pointer list-none items-center gap-2 text-sm font-semibold text-brand-800 focus-visible:outline-none">
          <Lightbulb aria-hidden="true" className="h-4 w-4" />
          Model answer
          <span className="ml-auto text-xs font-medium text-brand-600 group-open:hidden">Show</span>
          <span className="ml-auto hidden text-xs font-medium text-brand-600 group-open:inline">Hide</span>
        </summary>
        <p className="mt-4 border-t border-brand-100 pt-4 text-sm leading-7 text-slate-700">
          {evaluation.improved_answer_example}
        </p>
      </details>
    </Card>
  );
}
