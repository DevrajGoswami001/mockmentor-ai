import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import Button from "./Button.jsx";

const styles = {
  error: {
    container: "border-red-200 bg-red-50 text-red-800",
    icon: AlertCircle,
  },
  success: {
    container: "border-emerald-200 bg-emerald-50 text-emerald-800",
    icon: CheckCircle2,
  },
  info: {
    container: "border-brand-200 bg-brand-50 text-brand-800",
    icon: Info,
  },
};

export default function Toast({ message, onClose, type = "error", className = "" }) {
  if (!message) return null;
  const appearance = styles[type] || styles.error;
  const Icon = appearance.icon;

  return (
    <div
      role={type === "error" ? "alert" : "status"}
      aria-live={type === "error" ? "assertive" : "polite"}
      className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${appearance.container} ${className}`}
    >
      <Icon aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
      <p className="min-w-0 flex-1 leading-5">{message}</p>
      {onClose && (
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          aria-label="Dismiss notification"
          className="-mr-2 -mt-2 h-8 w-8"
        >
          <X className="h-4 w-4" />
        </Button>
      )}
    </div>
  );
}
