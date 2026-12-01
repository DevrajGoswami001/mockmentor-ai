import Badge from "../common/Badge.jsx";
import { formatScore } from "../../utils/formatScore.js";
import { getScoreTone } from "../../utils/scoreTone.js";

const scoreTones = {
  success: "success",
  warning: "warning",
  danger: "danger",
};

export default function ScoreBadge({ label, score }) {
  const numericScore = Number(score);
  const tone = scoreTones[getScoreTone(numericScore)] || "neutral";

  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-sm text-slate-600">{label}</span>
      <Badge tone={tone} className="min-w-16 justify-center tabular-nums">
        {formatScore(numericScore)} / 10
      </Badge>
    </div>
  );
}
