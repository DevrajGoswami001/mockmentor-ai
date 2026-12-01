export default function ProgressBar({
  answeredCount = 0,
  skippedCount = 0,
  current,
  total = 0,
}) {
  const progressValue = current ?? answeredCount + skippedCount;
  const percentage = total > 0 ? Math.min((progressValue / total) * 100, 100) : 0;
  const safeCurrent = Math.min(progressValue, total);

  return (
    <div>
      <div className="mb-2 flex items-center justify-between gap-3">
        <span className="text-sm font-semibold text-slate-800">
          Question {total > 0 ? Math.min(Math.max(safeCurrent, 1), total) : 0} of {total}
        </span>
        <span className="text-xs text-slate-500">
          {answeredCount} answered · {skippedCount} skipped
        </span>
      </div>
      <div
        role="progressbar"
        aria-label="Interview question progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={safeCurrent}
        className="h-2 overflow-hidden rounded-full bg-slate-100"
      >
        <div
          className="h-full rounded-full bg-gradient-to-r from-brand-600 to-violet-500 transition-[width] duration-300"
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}
