import {
  ArrowRight,
  BarChart3,
  CalendarDays,
  CircleCheck,
  Clock3,
  FileText,
  Layers3,
  MessageSquareText,
  Plus,
  Target,
  Trash2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Badge from "../components/common/Badge.jsx";
import Button from "../components/common/Button.jsx";
import Card from "../components/common/Card.jsx";
import EmptyState from "../components/common/EmptyState.jsx";
import Modal from "../components/common/Modal.jsx";
import PageHeader from "../components/common/PageHeader.jsx";
import ResumeContext from "../components/common/ResumeContext.jsx";
import { DashboardSkeleton, Skeleton } from "../components/common/Skeleton.jsx";
import StatCard from "../components/common/StatCard.jsx";
import Toast from "../components/common/Toast.jsx";
import useAuth from "../hooks/useAuth.js";
import { getAnalyticsOverview } from "../services/analyticsService.js";
import { deleteSession, listSessions } from "../services/interviewService.js";
import { formatDate } from "../utils/date.js";
import { formatScore } from "../utils/formatScore.js";
import { getScoreTone } from "../utils/scoreTone.js";

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || error.message
    || "Could not load sessions.";
}

const statusTones = {
  created: "neutral",
  in_progress: "brand",
  completed: "success",
  abandoned: "danger",
};

const scoreAccents = {
  success: "green",
  warning: "amber",
  danger: "red",
};

function getFirstName(name = "") {
  return name.trim().split(/\s+/)[0] || "there";
}

function formatStatus(status = "") {
  return status.replaceAll("_", " ");
}

function SessionCard({ session, onDelete, deleting }) {
  const isComplete = session.status === "completed";
  const resumeSummary = session.mode === "resume" ? session.resume_summary : null;
  const sessionLink = isComplete
    ? `/report/${session.id}`
    : `/interview/${session.id}`;
  const actionLabel = isComplete ? "View report" : "Resume";
  const ActionIcon = isComplete ? FileText : ArrowRight;
  const date = formatDate(session.created_at, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });

  return (
    <Card as="article" className="flex h-full flex-col transition duration-150 hover:-translate-y-0.5 hover:shadow-elevated">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate text-base font-semibold text-slate-950">
            {resumeSummary?.candidate_name || session.role}
          </h3>
          <p className="mt-1 text-xs text-slate-500">Created {date}</p>
        </div>
        <Badge tone={statusTones[session.status] || "neutral"} dot className="capitalize">
          {formatStatus(session.status)}
        </Badge>
      </div>

      {resumeSummary && (
        <ResumeContext
          summary={resumeSummary}
          showCandidate={false}
          className="mt-4"
        />
      )}

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Badge tone="neutral">{session.level}</Badge>
        {resumeSummary && (
          <span className="text-xs text-slate-500">Role: {session.role}</span>
        )}
        <span className="inline-flex items-center gap-1 text-xs text-slate-500">
          <Layers3 className="h-3.5 w-3.5" />
          {session.total_questions} questions
        </span>
      </div>

      <div className="mt-4 flex min-h-7 flex-wrap gap-1.5">
        {session.topics.slice(0, 3).map((topic) => (
          <span key={topic} className="rounded-md bg-slate-50 px-2 py-1 text-xs text-slate-600">{topic}</span>
        ))}
        {session.topics.length > 3 && (
          <span className="rounded-md bg-slate-50 px-2 py-1 text-xs text-slate-500">+{session.topics.length - 3}</span>
        )}
      </div>

      <div className="mt-auto flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
        {isComplete && session.overall_score != null ? (
          <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
            getScoreTone(session.overall_score) === "success"
              ? "bg-emerald-50 text-emerald-700"
              : getScoreTone(session.overall_score) === "warning"
                ? "bg-amber-50 text-amber-800"
                : "bg-red-50 text-red-700"
          }`}>
            Score {formatScore(session.overall_score)} / 10
          </span>
        ) : (
          <span className="text-xs text-slate-500">
            {session.status === "in_progress" ? "Ready when you are" : "Not started"}
          </span>
        )}
        <div className="flex items-center gap-1">
          {(session.status === "in_progress" || isComplete) && (
            <Link
              to={sessionLink}
              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg px-2 text-sm font-semibold text-brand-700 transition hover:bg-brand-50"
            >
              {actionLabel}
              <ActionIcon aria-hidden="true" className="h-4 w-4" />
            </Link>
          )}
          <Button
            variant="ghost"
            size="icon"
            onClick={() => onDelete(session)}
            disabled={deleting}
            aria-label={`Delete ${session.role} interview`}
            className="h-9 w-9 text-slate-400 hover:text-red-600"
          >
            <Trash2 aria-hidden="true" className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </Card>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [overview, setOverview] = useState(null);
  const [overviewError, setOverviewError] = useState("");
  const [sessionToDelete, setSessionToDelete] = useState(null);
  const [deletingSessionId, setDeletingSessionId] = useState(null);

  useEffect(() => {
    let active = true;
    listSessions()
      .then((items) => {
        if (active) setSessions(items);
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    getAnalyticsOverview()
      .then((summary) => {
        if (active) setOverview(summary);
      })
      .catch((requestError) => {
        if (active) setOverviewError(getErrorMessage(requestError));
      });
    return () => {
      active = false;
    };
  }, []);

  async function confirmDeleteSession() {
    if (!sessionToDelete || deletingSessionId !== null) return;
    const sessionId = sessionToDelete.id;
    setDeletingSessionId(sessionId);
    setError("");
    try {
      await deleteSession(sessionId);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setDeletingSessionId(null);
      return;
    }

    setSessions((current) => current.filter((session) => session.id !== sessionId));
    setSessionToDelete(null);
    try {
      setSessions(await listSessions());
    } catch {
      setError("Session deleted, but the list could not be refreshed. Reload the page.");
    } finally {
      setDeletingSessionId(null);
    }
  }

  if (loading) return <DashboardSkeleton />;

  const weakestTopic = overview?.weakest_topic?.topic || "Build your history";
  const average = overview ? `${formatScore(overview.average_score)} / 10` : "—";
  const averageTone = overview ? getScoreTone(overview.average_score) : "brand";

  return (
    <div>
      <PageHeader
        eyebrow="Your workspace"
        title={`Welcome back, ${getFirstName(user?.full_name)}.`}
        description="A little practice today can make a big difference tomorrow."
        actions={
          <Link to="/interview/setup" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 hover:shadow-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2">
            <Plus aria-hidden="true" className="h-4 w-4" />
            Start new interview
          </Link>
        }
      />

      {(error || overviewError) && (
        <div className="mb-6 grid gap-3">
          {error && <Toast message={error} />}
          {overviewError && <Toast message={overviewError} />}
        </div>
      )}

      <section aria-label="Performance summary">
        <div className="mb-4 flex items-center gap-2">
          <BarChart3 aria-hidden="true" className="h-4 w-4 text-brand-600" />
          <h2 className="text-sm font-semibold text-slate-700">Your progress</h2>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {overview ? (
            <>
              <StatCard label="Sessions" value={overview.total_sessions} icon={CalendarDays} detail="practice sessions" />
              <StatCard label="Completed" value={overview.completed_sessions} icon={CircleCheck} accent="green" detail="ready for reports" />
              <StatCard label="Answers evaluated" value={overview.answers_evaluated} icon={MessageSquareText} accent="green" detail="across all sessions" />
              <StatCard label="Questions skipped" value={overview.skipped_count} icon={Clock3} accent="amber" detail="not included in scores" />
              <StatCard label="Average score" value={average} icon={Target} accent={scoreAccents[averageTone] || "brand"} detail="across evaluated answers" />
              <StatCard label="Weakest topic" value={weakestTopic} icon={Target} accent="amber" detail={overview.weakest_topic ? `${overview.weakest_topic.attempts} attempts` : "practice to unlock"} />
            </>
          ) : overviewError ? (
            <Card className="sm:col-span-2 xl:col-span-4">
              <p className="text-sm text-slate-500">Progress stats aren’t available right now. Your interview history is still here.</p>
            </Card>
          ) : (
            Array.from({ length: 6 }, (_, index) => (
              <Card key={index} className="space-y-4">
                <Skeleton className="h-4 w-24" />
                <Skeleton className="h-8 w-32" />
              </Card>
            ))
          )}
        </div>
      </section>

      <section className="mt-10">
        <div className="mb-5 flex items-end justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold tracking-tight text-slate-950">Past interviews</h2>
            <p className="mt-1 text-sm text-slate-500">Pick up where you left off or revisit a completed report.</p>
          </div>
          {sessions.length > 0 && (
            <span className="text-xs font-medium text-slate-500">{sessions.length} total</span>
          )}
        </div>

        {sessions.length === 0 ? (
          <Card className="overflow-hidden">
            <EmptyState
              icon={CircleCheck}
              title="Your interview history starts here"
              description="Choose a role and a few topics to get your first tailored mock interview."
              action={
                <Link to="/interview/setup" className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white transition hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2">
                  <Plus className="h-4 w-4" /> Start your first interview
                </Link>
              }
            />
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {sessions.map((session) => (
              <SessionCard
                key={session.id}
                session={session}
                onDelete={setSessionToDelete}
                deleting={deletingSessionId === session.id}
              />
            ))}
          </div>
        )}
      </section>

      <Modal
        open={Boolean(sessionToDelete)}
        title="Delete interview?"
        onClose={() => {
          if (deletingSessionId === null) setSessionToDelete(null);
        }}
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => setSessionToDelete(null)}
              disabled={deletingSessionId !== null}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={confirmDeleteSession}
              loading={deletingSessionId !== null}
            >
              Delete session
            </Button>
          </>
        }
      >
        <p className="text-sm leading-6 text-slate-600">
          Delete {sessionToDelete?.role} and its questions and answers? This can’t be undone.
        </p>
      </Modal>
    </div>
  );
}
