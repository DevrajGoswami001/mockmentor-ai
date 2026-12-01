import {
  ArrowRight,
  Check,
  CircleHelp,
  Clock3,
  FileText,
  Layers3,
  Trash2,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Badge from "../components/common/Badge.jsx";
import Button from "../components/common/Button.jsx";
import Card from "../components/common/Card.jsx";
import EmptyState from "../components/common/EmptyState.jsx";
import Loader from "../components/common/Loader.jsx";
import Modal from "../components/common/Modal.jsx";
import PageHeader from "../components/common/PageHeader.jsx";
import Select from "../components/common/Select.jsx";
import Toast from "../components/common/Toast.jsx";
import { createSession, listRoles, startSession } from "../services/interviewService.js";
import {
  activateResume,
  deleteResume,
  listResumes,
  uploadResume,
} from "../services/resumeService.js";

const levels = [
  { value: "beginner", label: "Beginner", detail: "Build your foundations" },
  { value: "intermediate", label: "Intermediate", detail: "Show how you apply it" },
  { value: "advanced", label: "Advanced", detail: "Go deeper on trade-offs" },
];

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || error.message
    || "Something went wrong.";
}

export default function InterviewSetup() {
  const navigate = useNavigate();
  const [roles, setRoles] = useState([]);
  const [roleId, setRoleId] = useState("");
  const [topics, setTopics] = useState([]);
  const [level, setLevel] = useState("beginner");
  const [questionCount, setQuestionCount] = useState(5);
  const [loadingRoles, setLoadingRoles] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [pendingSessionId, setPendingSessionId] = useState(null);
  const [mode, setMode] = useState("role");
  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [includeResumeQuestions, setIncludeResumeQuestions] = useState(false);
  const [resumeQuestionRatio, setResumeQuestionRatio] = useState(40);
  const [loadingResumes, setLoadingResumes] = useState(true);
  const [uploadProgress, setUploadProgress] = useState(null);
  const [readingResume, setReadingResume] = useState(false);
  const [draggingResume, setDraggingResume] = useState(false);
  const [resumeToDelete, setResumeToDelete] = useState(null);
  const [deletingResume, setDeletingResume] = useState(false);
  const fileInputRef = useRef(null);

  const selectedRole = roles.find((role) => role.id === roleId);
  const selectedResume = resumes.find(
    (resume) => String(resume.id) === selectedResumeId
  );

  useEffect(() => {
    let active = true;
    listRoles()
      .then((availableRoles) => {
        if (!active) return;
        setRoles(availableRoles);
        if (availableRoles.length > 0) {
          setRoleId(availableRoles[0].id);
          setTopics(availableRoles[0].topics);
        }
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoadingRoles(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    listResumes()
      .then((availableResumes) => {
        if (!active) return;
        setResumes(availableResumes);
        const activeResume = availableResumes.find((resume) => resume.is_active);
        if (activeResume) setSelectedResumeId(String(activeResume.id));
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoadingResumes(false);
      });
    return () => {
      active = false;
    };
  }, []);

  function chooseRole(nextRoleId) {
    const role = roles.find((item) => item.id === nextRoleId);
    setRoleId(nextRoleId);
    setTopics(role?.topics || []);
  }

  function toggleTopic(topic) {
    setTopics((current) =>
      current.includes(topic)
        ? current.filter((item) => item !== topic)
        : [...current, topic]
    );
  }

  async function handleResumeUpload(file) {
    if (!file) return;
    setError("");
    setUploadProgress(0);
    setReadingResume(false);
    try {
      const uploadedResume = await uploadResume(file, (event) => {
        const total = event.total || file.size;
        const progress = total ? Math.min(100, Math.round((event.loaded / total) * 100)) : 0;
        setUploadProgress(progress);
        if (progress >= 100) setReadingResume(true);
      });
      const availableResumes = await listResumes();
      setResumes(availableResumes);
      setSelectedResumeId(String(uploadedResume.id));
      setIncludeResumeQuestions(Boolean(uploadedResume.parsed_profile));
    } catch (requestError) {
      try {
        const availableResumes = await listResumes();
        setResumes(availableResumes);
      } catch {
        // Keep the original upload or parsing error visible.
      }
      setError(getErrorMessage(requestError));
    } finally {
      setUploadProgress(null);
      setReadingResume(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  function handleResumeDrop(event) {
    event.preventDefault();
    setDraggingResume(false);
    handleResumeUpload(event.dataTransfer.files?.[0]);
  }

  async function handleActivateResume(resumeId) {
    setError("");
    try {
      const activeResume = await activateResume(resumeId);
      setResumes((current) =>
        current.map((resume) => ({
          ...resume,
          is_active: resume.id === activeResume.id,
        }))
      );
      setSelectedResumeId(String(activeResume.id));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    }
  }

  async function confirmDeleteResume() {
    if (!resumeToDelete) return;
    setDeletingResume(true);
    setError("");
    try {
      await deleteResume(resumeToDelete.id);
      const availableResumes = await listResumes();
      setResumes(availableResumes);
      if (String(resumeToDelete.id) === selectedResumeId) {
        const activeResume = availableResumes.find((resume) => resume.is_active);
        setSelectedResumeId(activeResume ? String(activeResume.id) : "");
        setIncludeResumeQuestions(false);
      }
      setResumeToDelete(null);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setDeletingResume(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      let sessionId = pendingSessionId;
      if (sessionId === null) {
        const session = await createSession({
          role: roleId,
          level,
          mode,
          topics: mode === "role" ? topics : [],
          total_questions: Number(questionCount),
          resume_id: mode === "resume"
            ? selectedResume?.id || null
            : includeResumeQuestions
              ? selectedResume?.id || null
              : null,
          resume_question_ratio: mode === "resume"
            ? 100
            : includeResumeQuestions
              ? Number(resumeQuestionRatio)
              : 0,
        });
        sessionId = session.id;
        setPendingSessionId(sessionId);
      }
      await startSession(sessionId);
      setPendingSessionId(null);
      navigate(`/interview/${sessionId}`);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRetryStart() {
    if (pendingSessionId === null) return;
    setError("");
    setSubmitting(true);
    try {
      await startSession(pendingSessionId);
      setPendingSessionId(null);
      navigate(`/interview/${pendingSessionId}`);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  if (loadingRoles) return <Loader message="Loading interview roles..." fullScreen />;

  if (roles.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <EmptyState
          icon={CircleHelp}
          title="No interview roles are available"
          description="We couldn’t load the role catalog. Try refreshing in a moment."
        />
        {error && <Toast message={error} className="mb-4" />}
      </Card>
    );
  }

  return (
    <div>
      <PageHeader
        eyebrow="Make it yours"
        title="Set up your interview"
        description="Choose a role, focus areas, and difficulty. We’ll shape the practice around your goals."
      />
      <Card className="mb-6">
        <div className="mb-3">
          <h2 className="text-sm font-semibold text-slate-900">Interview mode</h2>
          <p className="mt-1 text-xs text-slate-500">Choose whether questions focus on a role or only on your resume.</p>
        </div>
        <div role="group" aria-label="Interview mode" className="grid gap-3 sm:grid-cols-2">
          {[
            { value: "role", label: "Role-based", detail: "Practice role topics, with optional resume questions." },
            { value: "resume", label: "From my resume", detail: "Every question is grounded in your projects and skills." },
          ].map((item) => {
            const active = mode === item.value;
            return (
              <button
                key={item.value}
                type="button"
                aria-pressed={active}
                onClick={() => setMode(item.value)}
                className={`rounded-xl border p-4 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2 ${
                  active
                    ? "border-brand-300 bg-brand-50/70 ring-1 ring-brand-200"
                    : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                }`}
              >
                <span className="flex items-center justify-between gap-3 text-sm font-semibold text-slate-900">
                  {item.label}
                  {active && <Check aria-hidden="true" className="h-4 w-4 text-brand-600" />}
                </span>
                <span className="mt-1 block text-xs leading-5 text-slate-500">{item.detail}</span>
              </button>
            );
          })}
        </div>
      </Card>
      {error && (
        <div className="mb-5">
          <Toast message={error} />
          {pendingSessionId !== null && (
            <Button
              type="button"
              onClick={handleRetryStart}
              loading={submitting}
              disabled={submitting}
              className="mt-3"
            >
              Try again
            </Button>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit} className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-5">
          <Card>
            <div className="mb-5 flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                <Layers3 aria-hidden="true" className="h-4 w-4" />
              </span>
              <div>
                <h2 className="text-base font-semibold text-slate-950">Choose your role</h2>
                <p className="mt-0.5 text-xs text-slate-500">Pick the role you’re preparing for.</p>
              </div>
            </div>
            <Select
              label="Job role"
              value={roleId}
              onChange={(event) => chooseRole(event.target.value)}
            >
              {roles.map((role) => (
                <option key={role.id} value={role.id}>{role.name}</option>
              ))}
            </Select>
          </Card>

          <Card>
            <div className="mb-5 flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                <FileText aria-hidden="true" className="h-4 w-4" />
              </span>
              <div>
                <h2 className="text-base font-semibold text-slate-950">
                  {mode === "resume" ? "Choose your resume" : "Resume-based questions"}
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  {mode === "resume"
                    ? "All questions will be grounded in this profile."
                    : "Add questions about your projects, skills, and experience."}
                </p>
              </div>
            </div>

            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDraggingResume(true);
              }}
              onDragLeave={(event) => {
                if (event.currentTarget === event.target) setDraggingResume(false);
              }}
              onDrop={handleResumeDrop}
              className={`rounded-xl border border-dashed p-5 text-center transition ${
                draggingResume
                  ? "border-brand-400 bg-brand-50"
                  : "border-slate-300 bg-slate-50/60"
              }`}
            >
              <UploadCloud aria-hidden="true" className="mx-auto h-6 w-6 text-brand-600" />
              <p className="mt-2 text-sm font-medium text-slate-800">
                Drop a resume here or{" "}
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploadProgress !== null}
                  className="font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800 disabled:opacity-50"
                >
                  browse files
                </button>
              </p>
              <p className="mt-1 text-xs text-slate-500">PDF or DOCX, up to 5 MB</p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                className="sr-only"
                aria-label="Upload a PDF or DOCX resume"
                disabled={uploadProgress !== null}
                onChange={(event) => handleResumeUpload(event.target.files?.[0])}
              />
              {uploadProgress !== null && (
                <div className="mx-auto mt-4 max-w-sm" aria-live="polite">
                  <div className="mb-1 flex justify-between text-xs text-slate-600">
                    <span>{readingResume ? "Reading your resume..." : "Uploading..."}</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-200">
                    <div
                      className="h-full rounded-full bg-brand-600 transition-all"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}
            </div>

            <div className="mt-5">
              <h3 className="text-sm font-semibold text-slate-800">Your resumes</h3>
              {loadingResumes ? (
                <p className="mt-3 text-sm text-slate-500">Loading resumes...</p>
              ) : resumes.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">No resumes uploaded yet.</p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {resumes.map((resume) => (
                    <li
                      key={resume.id}
                      className={`flex items-center gap-2 rounded-xl border p-3 ${
                        selectedResumeId === String(resume.id)
                          ? "border-brand-200 bg-brand-50/60"
                          : "border-slate-200 bg-white"
                      }`}
                    >
                      <button
                        type="button"
                        disabled={!resume.parsed_profile}
                        onClick={() => setSelectedResumeId(String(resume.id))}
                        className="min-w-0 flex-1 text-left disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        <span className="block truncate text-sm font-medium text-slate-800">
                          {resume.original_filename}
                        </span>
                        <span className="mt-1 flex flex-wrap items-center gap-2">
                          {resume.is_active && <Badge tone="success">Active</Badge>}
                          {!resume.parsed_profile && <Badge tone="warning">Could not parse</Badge>}
                          {selectedResumeId === String(resume.id) && resume.parsed_profile && (
                            <span className="text-xs text-brand-700">Selected</span>
                          )}
                        </span>
                      </button>
                      {!resume.is_active && resume.parsed_profile && (
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => handleActivateResume(resume.id)}
                        >
                          Make active
                        </Button>
                      )}
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label={`Delete ${resume.original_filename}`}
                        onClick={() => setResumeToDelete(resume)}
                        className="h-9 w-9 text-slate-500 hover:text-red-600"
                      >
                        <Trash2 aria-hidden="true" className="h-4 w-4" />
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {selectedResume?.parsed_profile && (
              <div className="mt-4 rounded-xl bg-slate-50 p-4">
                <h3 className="text-sm font-semibold text-slate-800">Parsed profile preview</h3>
                <p className="mt-1 text-xs leading-5 text-slate-600">{selectedResume.parsed_profile.summary}</p>
                <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Skills</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {selectedResume.parsed_profile.skills.map((skill) => (
                    <Badge key={skill} tone="neutral">{skill}</Badge>
                  ))}
                  {selectedResume.parsed_profile.skills.length === 0 && (
                    <span className="text-xs text-slate-500">No skills detected</span>
                  )}
                </div>
                <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Projects</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {selectedResume.parsed_profile.projects.map((project) => (
                    <Badge key={project.name} tone="brand">{project.name}</Badge>
                  ))}
                  {selectedResume.parsed_profile.projects.length === 0 && (
                    <span className="text-xs text-slate-500">No projects detected</span>
                  )}
                </div>
              </div>
            )}

            {mode === "role" && (
              <label className="mt-5 flex items-start gap-3 border-t border-slate-100 pt-4">
                <input
                  type="checkbox"
                  checked={includeResumeQuestions}
                  disabled={!selectedResume?.parsed_profile}
                  onChange={(event) => setIncludeResumeQuestions(event.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                />
                <span>
                  <span className="block text-sm font-medium text-slate-800">Include questions from my resume</span>
                  <span className="mt-0.5 block text-xs text-slate-500">Questions will reference claims and details from the selected profile.</span>
                </span>
              </label>
            )}
            {mode === "role" && (
              <div className="mt-4">
                <div className="flex items-center justify-between gap-3">
                  <label htmlFor="resume-question-ratio" className="text-sm text-slate-700">Resume question percentage</label>
                  <output htmlFor="resume-question-ratio" className="text-sm font-semibold text-slate-800">
                    {includeResumeQuestions ? resumeQuestionRatio : 0}%
                  </output>
                </div>
                <input
                  id="resume-question-ratio"
                  type="range"
                  min="0"
                  max="70"
                  step="5"
                  value={resumeQuestionRatio}
                  disabled={!includeResumeQuestions}
                  onChange={(event) => setResumeQuestionRatio(Number(event.target.value))}
                  className="mt-3 h-2 w-full cursor-pointer appearance-none rounded-full bg-slate-200 accent-brand-600 disabled:cursor-not-allowed disabled:opacity-50"
                />
                <div className="mt-1 flex justify-between text-xs text-slate-400"><span>0%</span><span>70%</span></div>
              </div>
            )}
          </Card>

          <Card>
            <div className="mb-5">
              <h2 className="text-base font-semibold text-slate-950">Experience level</h2>
              <p className="mt-1 text-xs text-slate-500">Questions will be calibrated to your current level.</p>
            </div>
            <div role="group" aria-label="Experience level" className="grid gap-3 sm:grid-cols-3">
              {levels.map((item) => {
                const active = level === item.value;
                return (
                  <button
                    key={item.value}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setLevel(item.value)}
                    className={`relative rounded-xl border p-4 text-left transition duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2 ${
                      active
                        ? "border-brand-300 bg-brand-50/70 ring-1 ring-brand-200"
                        : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                    }`}
                  >
                    {active && <Check aria-hidden="true" className="absolute right-3 top-3 h-4 w-4 text-brand-600" />}
                    <span className={`block text-sm font-semibold ${active ? "text-brand-800" : "text-slate-800"}`}>{item.label}</span>
                    <span className="mt-1 block text-xs leading-5 text-slate-500">{item.detail}</span>
                  </button>
                );
              })}
            </div>
          </Card>

          {mode === "role" && <Card>
            <div className="mb-5">
              <h2 className="text-base font-semibold text-slate-950">Focus topics</h2>
              <p className="mt-1 text-xs text-slate-500">Choose one or more areas for this practice session.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {(selectedRole?.topics || []).map((topic) => {
                const active = topics.includes(topic);
                return (
                  <button
                    key={topic}
                    type="button"
                    aria-pressed={active}
                    onClick={() => toggleTopic(topic)}
                    className={`inline-flex min-h-9 items-center gap-1.5 rounded-full border px-3 text-sm font-medium transition duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2 ${
                      active
                        ? "border-brand-200 bg-brand-50 text-brand-700"
                        : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
                    }`}
                  >
                    {active && <Check aria-hidden="true" className="h-3.5 w-3.5" />}
                    {topic}
                  </button>
                );
              })}
            </div>
            <p className="mt-4 text-xs text-slate-500" aria-live="polite">
              {topics.length} {topics.length === 1 ? "topic" : "topics"} selected
            </p>
          </Card>}

          <Card>
            <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-950">Question count</h2>
                <p className="mt-1 text-xs text-slate-500">Choose between 1 and 20 questions.</p>
              </div>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  aria-label="Remove one question"
                  onClick={() => setQuestionCount((count) => Math.max(1, Number(count) - 1))}
                  className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-lg text-slate-600 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                >
                  −
                </button>
                <output className="w-9 text-center text-lg font-semibold text-slate-900" aria-live="polite">{questionCount}</output>
                <button
                  type="button"
                  aria-label="Add one question"
                  onClick={() => setQuestionCount((count) => Math.min(20, Number(count) + 1))}
                  className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-lg text-slate-600 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                >
                  +
                </button>
              </div>
            </div>
            <label htmlFor="question-count" className="sr-only">Number of questions</label>
            <input
              id="question-count"
              type="range"
              min="1"
              max="20"
              value={Number(questionCount) || 1}
              onChange={(event) => setQuestionCount(event.target.value)}
              className="mt-5 h-2 w-full cursor-pointer appearance-none rounded-full bg-slate-200 accent-brand-600"
            />
            <div className="mt-1 flex justify-between text-xs text-slate-400"><span>1</span><span>20</span></div>
          </Card>
        </div>

        <aside className="space-y-4 lg:sticky lg:top-24">
          <Card className="overflow-hidden border-brand-100 bg-gradient-to-br from-white via-white to-brand-50/70">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-100 text-brand-700">
              <Sparkles aria-hidden="true" className="h-5 w-5" />
            </span>
            <h2 className="mt-4 text-base font-semibold text-slate-950">Your session, at a glance</h2>
            <p className="mt-1 text-sm leading-6 text-slate-500">A focused practice plan made just for you.</p>

            <dl className="mt-6 space-y-4 border-t border-slate-200/80 pt-5">
              <div className="flex items-start justify-between gap-4">
                <dt className="text-sm text-slate-500">Role</dt>
                <dd className="text-right text-sm font-medium text-slate-800">{selectedRole?.name || "—"}</dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-sm text-slate-500">Level</dt>
                <dd><Badge tone="brand" className="capitalize">{level}</Badge></dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-sm text-slate-500">Mode</dt>
                <dd className="text-right text-sm font-medium text-slate-800">
                  {mode === "resume" ? "From my resume" : "Role-based"}
                </dd>
              </div>
              {mode === "role" && <div className="flex items-start justify-between gap-4">
                <dt className="text-sm text-slate-500">Topics</dt>
                <dd className="max-w-40 text-right text-sm font-medium text-slate-800">{topics.length ? topics.join(", ") : "Choose at least one"}</dd>
              </div>}
              <div className="flex items-center justify-between gap-4">
                <dt className="flex items-center gap-1.5 text-sm text-slate-500"><Clock3 className="h-4 w-4" /> Questions</dt>
                <dd className="text-sm font-semibold text-slate-800">{questionCount}</dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-sm text-slate-500">Resume</dt>
                <dd className="max-w-40 text-right text-sm font-medium text-slate-800">
                  {mode === "resume" || includeResumeQuestions
                    ? selectedResume?.original_filename || "Choose a resume"
                    : "Not included"}
                </dd>
              </div>
              {mode === "role" && <div className="flex items-center justify-between gap-4">
                <dt className="text-sm text-slate-500">Resume questions</dt>
                <dd className="text-sm font-semibold text-slate-800">
                  {includeResumeQuestions ? resumeQuestionRatio : 0}%
                </dd>
              </div>}
            </dl>

            <Button
              type="submit"
              loading={submitting}
              disabled={
                !questionCount
                || (mode === "role" && topics.length === 0)
                || (mode === "resume" && !selectedResume?.parsed_profile)
              }
              className="mt-6 w-full"
            >
              {submitting ? "Preparing your interview..." : "Start interview"}
              {!submitting && <ArrowRight aria-hidden="true" className="h-4 w-4" />}
            </Button>
            {submitting && (
              <p className="mt-3 text-center text-xs text-slate-500" role="status">
                Preparing your interview, this can take up to a minute...
              </p>
            )}
          </Card>
          <div className="flex gap-2 rounded-xl border border-slate-200/70 bg-white/70 p-4 text-xs leading-5 text-slate-500">
            <CircleHelp aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
            You can answer by typing or recording your voice during the interview.
          </div>
        </aside>
      </form>

      <Modal
        open={Boolean(resumeToDelete)}
        title="Delete resume?"
        onClose={() => {
          if (!deletingResume) setResumeToDelete(null);
        }}
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => setResumeToDelete(null)}
              disabled={deletingResume}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={confirmDeleteResume}
              loading={deletingResume}
            >
              Delete resume
            </Button>
          </>
        }
      >
        <p className="text-sm leading-6 text-slate-600">
          Delete {resumeToDelete?.original_filename} and its stored profile? This can’t be undone.
        </p>
      </Modal>
    </div>
  );
}
