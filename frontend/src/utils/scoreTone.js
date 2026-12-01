export function getScoreTone(score) {
  const numericScore = Number(score);
  if (numericScore >= 7) return "success";
  if (numericScore >= 4) return "warning";
  return "danger";
}

export function getScoreClasses(score) {
  const tone = getScoreTone(score);
  return {
    success: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    warning: "bg-amber-50 text-amber-800 ring-amber-200",
    danger: "bg-red-50 text-red-700 ring-red-200",
  }[tone];
}
