import {
  ArrowLeft,
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  FileText,
  Printer,
  Target,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Badge from "../components/common/Badge.jsx";
import Card from "../components/common/Card.jsx";
import EmptyState from "../components/common/EmptyState.jsx";
import Loader from "../components/common/Loader.jsx";
import PageHeader from "../components/common/PageHeader.jsx";
import ResumeContext from "../components/common/ResumeContext.jsx";
import StatCard from "../components/common/StatCard.jsx";
import Toast from "../components/common/Toast.jsx";
import { getReport, regenerateReport } from "../services/analyticsService.js";
import { formatDate } from "../utils/date.js";
import { formatScore } from "../utils/formatScore.js";
import { getScoreTone } from "../utils/scoreTone.js";

const dimensions = ["correctness", "relevance", "depth", "clarity"];

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || error.message
    || "Could not load this report.";
}

function ScoreBadge({ score }) {
  return (
    <Badge tone={getScoreTone(score)} className="px-3 py-1.5 tabular-nums">
      {formatScore(score)} / 10
    </Badge>
  );
}

function BulletList({ items, tone = "neutral" }) {
  const color = tone === "success" ? "bg-emerald-500" : tone === "warning" ? "bg-amber-500" : "bg-brand-500";
  return (
    <ul className="space-y-2.5">
      {items.map((item, index) => (
        <li key={`${item}-${index}`} className="flex gap-2.5 text-sm leading-6 text-slate-600">
          <span aria-hidden="true" className={`mt-2 h-1.5 w-1.5 shrink-0 rounded-full ${color}`} />
          {item}
        </li>
      ))}
    </ul>
  );
}

export default function Report() {
  const { sessionId } = useParams();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [checkedTasks, setCheckedTasks] = useState({});

  useEffect(() => {
    let active = true;
    getReport(sessionId)
      .then((result) => {
        if (active) setReport(result);
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [sessionId]);

  async function retryReport() {
    setLoading(true);
    setError("");
    try {
      setReport(await regenerateReport(sessionId));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }

  if (loading) return <Loader message="Preparing your report..." fullScreen />;
  if (error) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <Toast message={error} />
        <button
          type="button"
          onClick={retryReport}
          className="inline-flex min-h-10 items-center rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700"
        >
          Retry report generation
        </button>
      </div>
    );
  }
  if (!report) {
    return (
      <Card className="mx-auto max-w-2xl">
        <EmptyState
          icon={FileText}
          title="No report is available"
          description="This interview report could not be found."
          action={<Link to="/dashboard" className="font-semibold text-brand-700 hover:text-brand-800">Return to dashboard</Link>}
        />
      </Card>
    );
  }

  const improvementPlan = report.seven_day_improvement_plan || [];
  const evaluatedQuestions = report.questions.filter((item) => item.evaluation);
  const scoreTone = getScoreTone(report.overall_score);
  const scoreColors = {
    success: "text-emerald-700 bg-emerald-50",
    warning: "text-amber-800 bg-amber-50",
    danger: "text-red-700 bg-red-50",
  };
  const sourceForTopic = (source) => source === "resume" ? "Resume" : report.role;

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Interview recap"
        title="Your practice, reviewed."
        description={report.summary}
        actions={
          <div className="flex flex-wrap gap-2 print-hidden">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
            >
              <Printer aria-hidden="true" className="h-4 w-4" /> Print or save as PDF
            </button>
            <Link to="/dashboard" className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50">
              <ArrowLeft aria-hidden="true" className="h-4 w-4" /> Dashboard
            </Link>
          </div>
        }
      />

      {report.mode === "resume" && report.resume_summary && (
        <ResumeContext summary={report.resume_summary} className="mb-3" />
      )}
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <Badge tone="neutral">{report.role}</Badge>
        <Badge tone="neutral" className="capitalize">{report.level}</Badge>
        <span className="text-xs text-slate-500">Interviewed {formatDate(report.created_at)}</span>
        <span className="text-xs text-slate-400">Session #{report.session_id}</span>
      </div>

      <Card className="mb-5 flex flex-wrap items-center justify-between gap-5 bg-gradient-to-br from-white to-brand-50/50">
        <div>
          <p className="text-sm font-semibold text-slate-500">Overall score</p>
          <p className={`mt-1 inline-flex items-baseline rounded-2xl px-4 py-2 text-4xl font-bold tabular-nums ${scoreColors[scoreTone]}`}>
            {formatScore(report.overall_score)}
            <span className="ml-1 text-base font-semibold">/ 10</span>
          </p>
          <p className="mt-2 text-xs text-slate-500">Average of evaluated answers only</p>
        </div>
        <div className="grid min-w-48 grid-cols-2 gap-3 text-center">
          <div className="rounded-xl bg-white/80 p-3">
            <p className="text-xl font-bold text-slate-900">{report.answered_count}</p>
            <p className="text-xs text-slate-500">Answered</p>
          </div>
          <div className="rounded-xl bg-white/80 p-3">
            <p className="text-xl font-bold text-slate-900">{report.skipped_count}</p>
            <p className="text-xs text-slate-500">Skipped</p>
          </div>
          <div className="rounded-xl bg-white/80 p-3">
            <p className="text-xl font-bold text-slate-900">{report.followup_count}</p>
            <p className="text-xs text-slate-500">Follow-ups</p>
          </div>
          <div className="rounded-xl bg-white/80 p-3">
            <p className="text-xl font-bold text-slate-900">{report.evaluated_count}</p>
            <p className="text-xs text-slate-500">Evaluated</p>
          </div>
        </div>
      </Card>

      <section aria-label="Rubric scores" className="mb-6">
        <Card>
          <h2 className="mb-4 text-base font-semibold text-slate-950">Rubric breakdown</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {dimensions.map((dimension) => {
              const score = report.dimension_averages[dimension];
              return (
                <div key={dimension}>
                  <div className="mb-1.5 flex justify-between text-sm">
                    <span className="capitalize font-medium text-slate-700">{dimension}</span>
                    <span className="font-semibold tabular-nums text-slate-900">{formatScore(score)} / 10</span>
                  </div>
                  <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${
                        getScoreTone(score) === "success"
                          ? "bg-emerald-500"
                          : getScoreTone(score) === "warning"
                            ? "bg-amber-500"
                            : "bg-red-500"
                      }`}
                      style={{ width: `${Math.min(100, Math.max(0, score * 10))}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </section>

      <Card className="bg-gradient-to-br from-white to-brand-50/50">
        <div className="flex items-start gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-100 text-brand-700">
            <FileText aria-hidden="true" className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-base font-semibold text-slate-950">Overall assessment</h2>
            <p className="mt-2 text-sm leading-7 text-slate-600">{report.overall_assessment}</p>
          </div>
        </div>
      </Card>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <Card>
          <div className="mb-4 flex items-center gap-2">
            <CheckCircle2 aria-hidden="true" className="h-4 w-4 text-emerald-600" />
            <h2 className="text-base font-semibold text-slate-950">Your strengths</h2>
          </div>
          {report.top_strengths.length
            ? <BulletList items={report.top_strengths} tone="success" />
            : <p className="text-sm leading-6 text-slate-500">There isn’t enough evaluated evidence to call out specific strengths yet.</p>}
        </Card>
        <Card>
          <div className="mb-4 flex items-center gap-2">
            <Target aria-hidden="true" className="h-4 w-4 text-amber-600" />
            <h2 className="text-base font-semibold text-slate-950">Areas to strengthen</h2>
          </div>
          {report.key_weaknesses.length
            ? <BulletList items={report.key_weaknesses} tone="warning" />
            : <p className="text-sm leading-6 text-slate-500">No specific weaknesses were identified in this session.</p>}
        </Card>
      </div>

      {report.resume_insights && (
        <section className="mt-8">
          <h2 className="mb-4 text-lg font-semibold tracking-tight text-slate-950">Resume insights</h2>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <h3 className="mb-4 text-sm font-semibold text-emerald-700">Explained convincingly</h3>
              {report.resume_insights.convincingly_explained.length
                ? <BulletList items={report.resume_insights.convincingly_explained} tone="success" />
                : <p className="text-sm text-slate-500">No convincing explanation could be established from the evaluated answers.</p>}
            </Card>
            <Card>
              <h3 className="mb-4 text-sm font-semibold text-amber-700">Needs more specific evidence</h3>
              {report.resume_insights.vague_or_unsubstantiated.length
                ? <BulletList items={report.resume_insights.vague_or_unsubstantiated} tone="warning" />
                : <p className="text-sm text-slate-500">No vague resume claims were identified in the available answers.</p>}
            </Card>
          </div>
        </section>
      )}

      <section className="mt-10">
        <div className="mb-5">
          <h2 className="text-lg font-semibold tracking-tight text-slate-950">Topic-by-topic feedback</h2>
          <p className="mt-1 text-sm text-slate-500">Narrative coaching and code-computed averages for evaluated answers.</p>
        </div>
        {report.topic_wise_feedback.length || report.topic_averages.length ? (
          <div className="grid gap-4 md:grid-cols-2">
            {report.topic_wise_feedback.map((item, index) => {
              const matchingAverages = report.topic_averages.filter((average) => average.topic === item.topic);
              return (
                <Card key={`${item.topic}-${index}`} className="space-y-4">
                  <h3 className="text-base font-semibold text-slate-900">{item.topic}</h3>
                  {matchingAverages.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {matchingAverages.map((average) => (
                        <Badge key={average.source} tone={getScoreTone(average.average_score)}>
                          {sourceForTopic(average.source)} · {formatScore(average.average_score)} / 10
                        </Badge>
                      ))}
                    </div>
                  )}
                  <p className="text-sm leading-6 text-slate-600">{item.score_comment}</p>
                  <div className="border-t border-slate-100 pt-4">
                    <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Advice</p>
                    <p className="text-sm leading-6 text-slate-600">{item.advice}</p>
                  </div>
                </Card>
              );
            })}
            {report.topic_averages
              .filter((average) => !report.topic_wise_feedback.some((item) => item.topic === average.topic))
              .map((average) => (
                <Card key={`${average.source}-${average.topic}`} className="space-y-2">
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-base font-semibold text-slate-900">{average.topic}</h3>
                    <ScoreBadge score={average.average_score} />
                  </div>
                  <p className="text-xs text-slate-500">{sourceForTopic(average.source)} · {average.attempts} evaluated {average.attempts === 1 ? "answer" : "answers"}</p>
                </Card>
              ))}
          </div>
        ) : (
          <Card>
            <EmptyState
              icon={Target}
              title="Topic insights will build over time"
              description="Complete and evaluate a few more answers to get topic-specific feedback."
              className="py-8"
            />
          </Card>
        )}
        {report.recommended_topics_to_study.length > 0 && (
          <Card className="mt-4">
            <h3 className="mb-3 text-sm font-semibold text-slate-900">Recommended topics to study</h3>
            <BulletList items={report.recommended_topics_to_study} />
          </Card>
        )}
      </section>

      <section className="mt-10">
        <div className="mb-5">
          <h2 className="text-lg font-semibold tracking-tight text-slate-950">Your 7-day improvement plan</h2>
          <p className="mt-1 text-sm text-slate-500">Check off concrete steps as you complete them.</p>
        </div>
        <Card>
          <ol className="divide-y divide-slate-100">
            {improvementPlan.map((item) => (
              <li key={item.day} className="flex gap-4 py-4 first:pt-0 last:pb-0">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-xs font-bold text-brand-700">
                  {String(item.day).padStart(2, "0")}
                </span>
                <div className="min-w-0 flex-1">
                  <h3 className="text-sm font-semibold text-slate-900">{item.focus}</h3>
                  <ul className="mt-2 space-y-2">
                    {item.tasks.map((task, index) => {
                      const taskKey = `${item.day}-${index}`;
                      return (
                        <li key={taskKey} className="flex items-start gap-2 text-sm leading-6 text-slate-600">
                          <input
                            type="checkbox"
                            checked={Boolean(checkedTasks[taskKey])}
                            onChange={(event) => setCheckedTasks((current) => ({ ...current, [taskKey]: event.target.checked }))}
                            className="mt-1 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 print-hidden"
                            aria-label={`Mark day ${item.day} task complete`}
                          />
                          <CalendarDays aria-hidden="true" className="mt-1 h-3.5 w-3.5 shrink-0 text-brand-500" />
                          <span>{task}</span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </li>
            ))}
          </ol>
        </Card>
      </section>

      <section className="mt-10">
        <div className="mb-5">
          <h2 className="text-lg font-semibold tracking-tight text-slate-950">Question-by-question</h2>
          <p className="mt-1 text-sm text-slate-500">Review your answer, score, feedback, and a model answer.</p>
          {evaluatedQuestions.length === 0 && <p className="mt-2 text-sm text-slate-500">No answers were evaluated in this session.</p>}
        </div>
        <div className="space-y-3">
          {report.questions.map((item, index) => (
            <details key={item.question_id} className="group rounded-2xl border border-slate-200 bg-white shadow-card">
              <summary className="flex cursor-pointer list-none items-center gap-4 p-4 sm:p-5 focus-visible:outline-none">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-sm font-semibold text-slate-600">{String(index + 1).padStart(2, "0")}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-xs font-medium text-slate-500">{item.topic}{item.is_followup ? " · Follow-up" : ""}</span>
                  <span className="mt-1 block line-clamp-2 text-sm font-semibold leading-6 text-slate-900">{item.question}</span>
                </span>
                {item.status === "skipped" && <Badge tone="neutral">Skipped</Badge>}
                {item.evaluation && <ScoreBadge score={item.evaluation.overall_score} />}
                <ArrowUpRight aria-hidden="true" className="h-4 w-4 shrink-0 text-slate-400 transition group-open:rotate-45" />
              </summary>
              <div className="border-t border-slate-100 px-4 py-5 sm:px-5">
                <div className="grid gap-5 lg:grid-cols-2">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      {item.transcript ? "Your transcript" : "Your answer"}
                    </p>
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                      {item.status === "skipped" ? "Skipped" : item.transcript || item.answer_text || "Not answered"}
                    </p>
                  </div>
                  <div>
                    {item.evaluation ? (
                      <>
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Key feedback</p>
                        <p className="mt-2 text-sm leading-6 text-slate-700">{item.evaluation.feedback}</p>
                        {item.evaluation.weaknesses.length > 0 && (
                          <div className="mt-3"><BulletList items={item.evaluation.weaknesses} tone="warning" /></div>
                        )}
                        <details className="mt-4 rounded-xl border border-slate-200 p-3">
                          <summary className="cursor-pointer text-sm font-semibold text-brand-700">View model answer</summary>
                          <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-600">{item.evaluation.improved_answer_example}</p>
                        </details>
                      </>
                    ) : (
                      <p className="text-sm text-slate-500">{item.status === "skipped" ? "This question was skipped and is not included in score averages." : "This answer has not been evaluated."}</p>
                    )}
                  </div>
                </div>
              </div>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}
