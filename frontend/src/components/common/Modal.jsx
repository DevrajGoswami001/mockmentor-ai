import { X } from "lucide-react";
import { useEffect, useId } from "react";
import Button from "./Button.jsx";

export default function Modal({
  open,
  title,
  children,
  onClose,
  footer,
}) {
  const titleId = useId();

  useEffect(() => {
    if (!open) return undefined;
    function handleKeyDown(event) {
      if (event.key === "Escape") onClose?.();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose?.();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-elevated"
      >
        <header className="mb-5 flex items-start justify-between gap-4">
          <h2 id={titleId} className="text-lg font-semibold text-slate-900">{title}</h2>
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            aria-label="Close dialog"
            className="-mr-2 -mt-2"
          >
            <X className="h-4 w-4" />
          </Button>
        </header>
        <div>{children}</div>
        {footer && <footer className="mt-6 flex justify-end gap-3">{footer}</footer>}
      </section>
    </div>
  );
}
