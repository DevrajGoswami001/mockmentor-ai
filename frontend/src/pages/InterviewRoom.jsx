import { ArrowRight, Clock3, Flag } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import AnswerInput from "../components/interview/AnswerInput.jsx";
import FeedbackCard from "../components/interview/FeedbackCard.jsx";
import FollowUpBanner from "../components/interview/FollowUpBanner.jsx";
import ProgressBar from "../components/interview/ProgressBar.jsx";
import QuestionCard from "../components/interview/QuestionCard.jsx";
import VoiceRecorder from "../components/interview/VoiceRecorder.jsx";
import Badge from "../components/common/Badge.jsx";
import Button from "../components/common/Button.jsx";
import Card from "../components/common/Card.jsx";
import Loader from "../components/common/Loader.jsx";
import Modal from "../components/common/Modal.jsx";
import PageHeader from "../components/common/PageHeader.jsx";
import ResumeContext from "../components/common/ResumeContext.jsx";
import { Skeleton } from "../components/common/Skeleton.jsx";
import Toast from "../components/common/Toast.jsx";
import useInterview from "../hooks/useInterview.js";

function formatTime(seconds) {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
}

export default function InterviewRoom() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const interview = useInterview(sessionId);
  const startedSession = useRef(null);
  const [inputMode, setInputMode] = useState("text");
  const [voiceTranscribing, setVoiceTranscribing] = useState(false);
  const [skipConfirmationOpen, setSkipConfirmationOpen] = useState(false);

  useEffect(() => {
    if (startedSession.current === sessionId) return;
    startedSession.current = sessionId;
    interview.start();
  }, [interview.start, sessionId]);

  useEffect(() => {
    if (interview.session?.status === "completed") {
      navigate(`/report/${sessionId}`, { replace: true });
    }
  }, [interview.session?.status, navigate, sessionId]);

  if (interview.phase === "loading" && !interview.question) {
    return <Loader message="Loading your interview..." fullScreen />;
  }

  const questionNumber = Math.min(
    interview.progress.completed_count + (interview.question?.is_followup ? 0 : 1),
    interview.progress.total || 1
  );
  const isBusy =
    voiceTranscribing ||
    ["submitting", "skipping", "retrying"].includes(interview.phase);
  const canAnswer =
    interview.question &&
    !interview.saved &&
    !["loading", "submitting", "skipping"].includes(interview.phase);
  const sessionEnded = interview.session?.status === "completed";

  return (
    <section className="mx-auto max-w-3xl">
      <PageHeader
        eyebrow="Focus mode"
        title="Mock interview"
        description={interview.session
          ? `${interview.session.role} · ${interview.session.level}`
          : "Take a breath, think out loud, and show us how you solve problems."}
        actions={!sessionEnded && (
          <Button
            variant="secondary"
            onClick={interview.finish}
            disabled={isBusy || interview.phase === "loading"}
          >
            <Flag aria-hidden="true" className="h-4 w-4" />
            End interview
          </Button>
        )}
      />

      <Toast message={interview.error} onClose={interview.clearError} />

      {interview.session && (
        <>
          {interview.session.mode === "resume" && interview.session.resume_summary && (
            <ResumeContext
              summary={interview.session.resume_summary}
              className="mb-3"
            />
          )}
          <div className="mb-5 flex flex-wrap items-center gap-2">
            <Badge tone="neutral">{interview.session.role}</Badge>
            <Badge tone="neutral" className="capitalize">{interview.session.level}</Badge>
          </div>
        </>
      )}

      <Card className="mb-5">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
              <Clock3 aria-hidden="true" className="h-4 w-4" />
            </span>
            <span>Time on this question</span>
          </div>
          <span className="rounded-lg bg-slate-50 px-3 py-1.5 font-mono text-sm font-semibold tabular-nums text-slate-700" aria-live="off">
            {formatTime(interview.elapsedSeconds)}
          </span>
        </div>
        <ProgressBar
          answeredCount={interview.progress.answered_count}
          skippedCount={interview.progress.skipped_count}
          current={questionNumber}
          total={interview.progress.total}
        />
      </Card>

      {interview.phase === "loading" && <Loader message="Loading the next question..." />}

      {interview.question && (
        <>
          <QuestionCard question={interview.question} questionNumber={questionNumber} />
          {canAnswer && (
            <Card className="mt-5">
              <div className="mb-5 flex flex-col gap-4 border-b border-slate-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-950">Your answer</h2>
                  <p className="mt-1 text-xs text-slate-500">Share your reasoning, not just the conclusion.</p>
                </div>
                <div role="group" aria-label="Choose answer input" className="inline-flex w-fit rounded-xl bg-slate-100 p-1">
                  <button
                    type="button"
                    aria-pressed={inputMode === "text"}
                    onClick={() => setInputMode("text")}
                    disabled={isBusy}
                    className={`min-h-9 rounded-lg px-3 text-sm font-medium transition ${
                      inputMode === "text" ? "bg-white text-brand-700 shadow-sm" : "text-slate-500 hover:text-slate-800"
                    }`}
                  >
                    Type
                  </button>
                  <button
                    type="button"
                    aria-pressed={inputMode === "voice"}
                    onClick={() => setInputMode("voice")}
                    disabled={isBusy}
                    className={`min-h-9 rounded-lg px-3 text-sm font-medium transition ${
                      inputMode === "voice" ? "bg-white text-brand-700 shadow-sm" : "text-slate-500 hover:text-slate-800"
                    }`}
                  >
                    Speak
                  </button>
                </div>
              </div>
              {inputMode === "text" ? (
                <AnswerInput
                  value={interview.answer}
                  onChange={interview.updateAnswer}
                  onSubmit={interview.submit}
                  onSkip={() => setSkipConfirmationOpen(true)}
                  disabled={isBusy || interview.saved}
                />
              ) : (
                <VoiceRecorder
                  key={`${sessionId}-${interview.question.id}`}
                  sessionId={sessionId}
                  questionId={interview.question.id}
                  onSubmit={interview.submit}
                  onSkip={() => setSkipConfirmationOpen(true)}
                  onTypeInstead={() => setInputMode("text")}
                  onTranscribingChange={setVoiceTranscribing}
                  disabled={isBusy || interview.saved}
                />
              )}
            </Card>
          )}

          {isBusy && (
            <Card className="mt-5">
              {interview.phase === "submitting" || interview.phase === "retrying" ? (
                <div className="space-y-3 py-2" role="status">
                  <Skeleton className="h-4 w-40" />
                  <Skeleton className="h-3 w-full" />
                  <Skeleton className="h-3 w-4/5" />
                  <p className="text-sm font-medium text-slate-600">
                    Evaluating your answer...
                  </p>
                </div>
              ) : (
                <Loader message="Skipping question..." className="py-2" />
              )}
            </Card>
          )}

          {interview.saved && (
            <div className="mt-5 space-y-4">
              <FeedbackCard evaluation={interview.evaluation} />
              {interview.evaluationErrorCode && !interview.evaluation ? (
                <Card className="flex flex-col items-start justify-between gap-3 border-amber-200 bg-amber-50/60 sm:flex-row sm:items-center">
                  <p className="text-sm text-amber-900">
                    Your answer is saved. Its evaluation could not be completed.
                  </p>
                  <Button
                    onClick={interview.retryEvaluation}
                    disabled={isBusy}
                    variant="secondary"
                  >
                    Retry evaluation
                  </Button>
                </Card>
              ) : interview.followupQuestion ? (
                <FollowUpBanner
                  question={interview.followupQuestion}
                  onContinue={interview.nextQuestion}
                />
              ) : (
                <div className="flex justify-end">
                  <Button
                    onClick={
                      interview.isLastQuestion
                        ? interview.finish
                        : interview.nextQuestion
                    }
                    disabled={
                      !interview.evaluation ||
                      isBusy ||
                      interview.phase === "loading"
                    }
                  >
                    {interview.isLastQuestion ? "Finish interview" : "Next question"}
                    <ArrowRight aria-hidden="true" className="h-4 w-4" />
                  </Button>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {interview.phase === "error" && !interview.question && (
        <div className="flex justify-center pt-2">
          <Button onClick={interview.start}>Retry loading interview</Button>
        </div>
      )}

      {interview.phase === "completed" && (
        <Card className="mt-6">
          <div className="text-center">
            <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
              <Flag aria-hidden="true" className="h-5 w-5" />
            </span>
            <h2 className="mt-4 text-xl font-semibold text-slate-950">{sessionEnded ? "Interview complete" : "All questions answered or skipped"}</h2>
            <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
              {sessionEnded
                ? "Your practice session is wrapped up. Take a look at your personalized report."
                : "Your progress is saved. End the interview to complete this session and view your report."}
            </p>
            {sessionEnded && (
              <Link to="/dashboard" className="mt-5 inline-flex items-center gap-2 text-sm font-semibold text-brand-700 hover:text-brand-800">
                Return to dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            )}
          </div>
        </Card>
      )}

      <Modal
        open={skipConfirmationOpen}
        title="Skip this question?"
        onClose={() => setSkipConfirmationOpen(false)}
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => setSkipConfirmationOpen(false)}
              disabled={isBusy}
            >
              Keep question
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setSkipConfirmationOpen(false);
                interview.skip();
              }}
              disabled={isBusy}
            >
              Skip question
            </Button>
          </>
        }
      >
        <p className="text-sm leading-6 text-slate-600">It won’t be scored.</p>
      </Modal>
    </section>
  );
}
