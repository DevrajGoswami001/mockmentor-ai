import { ArrowRight, CornerDownRight, Sparkles } from "lucide-react";
import Button from "../common/Button.jsx";

export default function FollowUpBanner({ question, onContinue }) {
  if (!question) return null;

  return (
    <aside
      role="status"
      className="rounded-2xl border border-brand-200 bg-gradient-to-br from-brand-50 to-white p-5 sm:p-6"
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-brand-700 shadow-sm ring-1 ring-brand-100">
            <CornerDownRight aria-hidden="true" className="h-4 w-4" />
          </span>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-semibold text-brand-950">Let’s go one level deeper</h3>
              <Sparkles aria-hidden="true" className="h-3.5 w-3.5 text-brand-500" />
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-700">{question.text}</p>
          </div>
        </div>
        <Button onClick={onContinue} className="shrink-0">
          Answer follow-up <ArrowRight aria-hidden="true" className="h-4 w-4" />
        </Button>
      </div>
    </aside>
  );
}
