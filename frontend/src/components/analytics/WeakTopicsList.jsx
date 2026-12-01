import { ArrowUpRight, Target } from "lucide-react";
import Badge from "../common/Badge.jsx";
import EmptyState from "../common/EmptyState.jsx";
import { getScoreTone } from "../../utils/scoreTone.js";
import { formatScore } from "../../utils/formatScore.js";

export default function WeakTopicsList({ topics }) {
  if (!topics.length) {
    return (
      <EmptyState
        icon={Target}
        title="No topics to flag yet"
        description="As you complete more interviews, we’ll highlight the areas where a little more practice can help."
        className="py-8"
      />
    );
  }

  return (
    <ul className="divide-y divide-slate-100">
      {topics.map((item) => (
        <li key={`${item.source}-${item.role}-${item.topic}`} className="flex items-center justify-between gap-4 py-4 first:pt-0 last:pb-0">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-800">{item.topic}</p>
            <p className="mt-1 truncate text-xs text-slate-500">
              {item.source === "resume" ? "Resume" : item.role} · {item.attempts} {item.attempts === 1 ? "attempt" : "attempts"}
            </p>
            <div className="mt-2 h-1.5 w-36 overflow-hidden rounded-full bg-slate-100" aria-label={`${formatScore(item.average_score)} out of 10`}>
              <div
                className={`h-full rounded-full ${
                  getScoreTone(item.average_score) === "success"
                    ? "bg-emerald-500"
                    : getScoreTone(item.average_score) === "warning"
                      ? "bg-amber-500"
                      : "bg-red-500"
                }`}
                style={{ width: `${Math.min(100, Math.max(0, item.average_score * 10))}%` }}
              />
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <Badge tone={getScoreTone(item.average_score)}>{formatScore(item.average_score)} / 10</Badge>
            <ArrowUpRight aria-hidden="true" className="h-4 w-4 text-slate-400" />
          </div>
        </li>
      ))}
    </ul>
  );
}
