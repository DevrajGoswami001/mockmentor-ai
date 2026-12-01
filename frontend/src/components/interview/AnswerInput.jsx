import { Send } from "lucide-react";
import Button from "../common/Button.jsx";
import Textarea from "../common/Textarea.jsx";

const MAX_ANSWER_LENGTH = 10000;

export default function AnswerInput({
  value,
  onChange,
  onSubmit,
  onSkip,
  disabled = false,
}) {
  const isDisabled = disabled || !value.trim();

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (!isDisabled) onSubmit();
      }}
      className="grid gap-3"
    >
      <Textarea
        id="interview-answer"
        label="Your answer"
        rows={8}
        maxLength={MAX_ANSWER_LENGTH}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
        placeholder="Talk through your approach, the trade-offs you’d consider, and any examples that come to mind..."
        className="gap-2"
        textareaClassName="min-h-48 resize-y leading-7"
      />
      <div className="flex flex-col-reverse items-start justify-between gap-3 sm:flex-row sm:items-center">
        <p aria-live="polite" className="text-xs tabular-nums text-slate-400">
          {value.length.toLocaleString()} / {MAX_ANSWER_LENGTH.toLocaleString()} characters
        </p>
        <div className="flex w-full gap-2 sm:w-auto">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={onSkip}
            disabled={disabled}
            className="flex-1 sm:flex-none"
          >
            Skip question
          </Button>
          <Button
            type="submit"
            disabled={isDisabled}
            loading={disabled}
            className="flex-1 sm:flex-none"
          >
            <Send aria-hidden="true" className="h-4 w-4" />
            Submit answer
          </Button>
        </div>
      </div>
    </form>
  );
}
