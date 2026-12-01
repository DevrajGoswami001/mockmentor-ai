import { Mic, Pause, Play, RotateCcw, Square, UploadCloud } from "lucide-react";
import { useState } from "react";
import useRecorder from "../../hooks/useRecorder.js";
import { transcribeAnswer } from "../../services/interviewService.js";
import Button from "../common/Button.jsx";
import Textarea from "../common/Textarea.jsx";
import Toast from "../common/Toast.jsx";

function formatDuration(seconds) {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
}

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || error.message
    || "Could not transcribe the recording.";
}

export default function VoiceRecorder({
  sessionId,
  questionId,
  onSubmit,
  onSkip,
  onTypeInstead,
  onTranscribingChange,
  disabled = false,
}) {
  const recorder = useRecorder();
  const [transcript, setTranscript] = useState(null);
  const [audioPath, setAudioPath] = useState(null);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [uploadError, setUploadError] = useState("");

  async function handleTranscribe() {
    if (!recorder.audioBlob || isTranscribing) return;
    setIsTranscribing(true);
    onTranscribingChange?.(true);
    setUploadError("");
    try {
      const result = await transcribeAnswer(sessionId, questionId, recorder.audioBlob);
      if (!result.transcript?.trim()) {
        setUploadError("We could not hear anything, please try again.");
        return;
      }
      setTranscript(result.transcript);
      setAudioPath(result.audio_path);
    } catch (error) {
      setUploadError(getErrorMessage(error));
    } finally {
      setIsTranscribing(false);
      onTranscribingChange?.(false);
    }
  }

  function handleRerecord() {
    recorder.reset();
    setTranscript(null);
    setAudioPath(null);
    setUploadError("");
  }

  const recording = recorder.status === "recording";
  const paused = recorder.status === "paused";
  const busy = disabled || isTranscribing;

  return (
    <div className="space-y-5">
      {recorder.status === "idle" && !recorder.audioBlob && (
        <div className="flex flex-col items-center rounded-2xl border border-slate-200 bg-slate-50/80 px-5 py-8 text-center">
          <Button
            type="button"
            size="icon"
            className="h-16 w-16 rounded-full"
            onClick={recorder.start}
            disabled={busy}
            aria-label="Start answering"
          >
            <Mic aria-hidden="true" className="h-7 w-7" />
          </Button>
          <p className="mt-4 text-sm font-semibold text-slate-800">Start answering</p>
          <p className="mt-1 text-xs text-slate-500">
            Record up to {formatDuration(recorder.maxDurationSeconds)}
          </p>
        </div>
      )}

      {(recording || paused || recorder.status === "requesting" || recorder.status === "processing") && (
        <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
          <div className="flex items-center gap-3">
            {(recording || paused) && (
              <span className="relative flex h-3 w-3" aria-hidden="true">
                {recording && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-60" />}
                <span className={`relative inline-flex h-3 w-3 rounded-full ${recording ? "bg-red-500" : "bg-amber-500"}`} />
              </span>
            )}
            <div>
              <p aria-live="polite" className="text-sm font-semibold text-slate-800">
                {recording
                  ? "Recording your answer"
                  : paused
                    ? "Recording paused"
                    : recorder.status === "requesting"
                      ? "Requesting microphone..."
                      : "Finishing recording..."}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Maximum {formatDuration(recorder.maxDurationSeconds)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`min-w-16 rounded-lg px-3 py-1.5 text-center font-mono text-sm font-semibold tabular-nums ${
                recording ? "bg-red-50 text-red-700" : "bg-white text-slate-700"
              }`}
              aria-live="off"
            >
              {formatDuration(recorder.durationSeconds)}
            </span>
            {recording && (
              <Button type="button" variant="secondary" size="sm" onClick={recorder.pause} disabled={busy}>
                <Pause aria-hidden="true" className="h-4 w-4" /> Pause
              </Button>
            )}
            {paused && (
              <Button type="button" variant="secondary" size="sm" onClick={recorder.resume} disabled={busy}>
                <Play aria-hidden="true" className="h-4 w-4" /> Resume
              </Button>
            )}
            {(recording || paused) && (
              <>
                <Button type="button" variant="danger" size="sm" onClick={recorder.stop} disabled={busy}>
                  <Square aria-hidden="true" className="h-4 w-4 fill-current" /> Stop
                </Button>
                <Button type="button" variant="secondary" size="sm" onClick={handleRerecord} disabled={busy}>
                  Cancel
                </Button>
              </>
            )}
          </div>
        </div>
      )}

      {recorder.error && <Toast message={recorder.error} />}
      {uploadError && <Toast message={uploadError} />}

      {recorder.audioUrl && (
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-3">
          <p className="text-sm font-semibold text-slate-800">Listen to your recording</p>
          <audio controls src={recorder.audioUrl} aria-label="Recorded answer preview" className="w-full" />
        </div>
      )}

      {recorder.audioBlob && transcript === null && (
        <>
          {isTranscribing && (
            <p className="text-sm font-medium text-slate-600" role="status">
              Converting your speech to text... the first time can take a minute
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="button" onClick={handleTranscribe} loading={isTranscribing} disabled={busy}>
              <UploadCloud aria-hidden="true" className="h-4 w-4" />
              Transcribe
            </Button>
            <Button type="button" variant="secondary" onClick={handleRerecord} disabled={busy}>
              <RotateCcw aria-hidden="true" className="h-4 w-4" /> Re-record
            </Button>
          </div>
        </>
      )}

      {transcript !== null && (
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
          <Textarea
            id="voice-answer-transcript"
            label="Review your transcript"
            hint="Check and fix any misheard words"
            rows={7}
            maxLength={10000}
            value={transcript}
            onChange={(event) => setTranscript(event.target.value)}
            disabled={busy}
            textareaClassName="min-h-36 resize-y leading-7"
          />
          <div className="flex flex-col-reverse items-start justify-between gap-3 sm:flex-row sm:items-center">
            <span className="text-xs tabular-nums text-slate-400">
              {transcript.length.toLocaleString()} / 10,000 characters
            </span>
            <div className="flex w-full flex-wrap gap-2 sm:w-auto">
              <Button type="button" variant="secondary" onClick={handleRerecord} disabled={busy}>
                <RotateCcw aria-hidden="true" className="h-4 w-4" /> Re-record
              </Button>
              <Button type="button" variant="secondary" size="sm" onClick={onSkip} disabled={busy}>
                Skip question
              </Button>
              <Button
                type="button"
                onClick={() => onSubmit({
                  text: transcript,
                  inputType: "voice",
                  audioPath: audioPath || undefined,
                })}
                disabled={busy || !transcript.trim()}
                loading={disabled}
              >
                Submit answer
              </Button>
            </div>
          </div>
        </div>
      )}

      {uploadError && onTypeInstead && (
        <div className="flex justify-end">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={onTypeInstead}
            disabled={busy}
          >
            Type my answer instead
          </Button>
        </div>
      )}

      {!transcript && (
        <div className="flex justify-end">
          <Button type="button" variant="secondary" size="sm" onClick={onSkip} disabled={busy}>
            Skip question
          </Button>
        </div>
      )}
    </div>
  );
}
