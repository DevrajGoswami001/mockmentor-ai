import Spinner from "./Spinner.jsx";

export default function Loader({
  message = "Loading...",
  fullScreen = false,
  className = "",
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center justify-center gap-3 text-sm text-slate-600 ${
        fullScreen ? "min-h-[60vh]" : "py-8"
      } ${className}`}
    >
      <Spinner />
      <span>{message}</span>
    </div>
  );
}
