export function formatScore(score) {
  if (score == null || score === "") return "—";
  const numericScore = Number(score);
  return Number.isFinite(numericScore) ? numericScore.toFixed(1) : "—";
}
