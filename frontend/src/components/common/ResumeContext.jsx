import Badge from "./Badge.jsx";

export default function ResumeContext({
  summary,
  showCandidate = true,
  className = "",
}) {
  if (!summary) return null;

  const chips = [
    ...(summary.top_skills || []),
    ...(summary.top_projects || []),
  ].filter(Boolean).slice(0, 5);

  return (
    <div className={`rounded-xl border border-brand-100 bg-brand-50/50 p-3 ${className}`}>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="brand">Resume interview</Badge>
        {showCandidate && (
          <span className="text-sm font-semibold text-slate-900">
            {summary.candidate_name}
          </span>
        )}
      </div>
      <p className="mt-2 truncate text-xs text-slate-600">
        Resume: {summary.original_filename}
      </p>
      {chips.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5" aria-label="Resume skills and projects">
          {chips.map((chip, index) => (
            <Badge key={`${chip}-${index}`} tone="neutral">{chip}</Badge>
          ))}
        </div>
      )}
    </div>
  );
}
