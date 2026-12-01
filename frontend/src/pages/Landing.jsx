import {
  ArrowRight,
  AudioLines,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  MessageSquareText,
  RefreshCw,
  Target,
  UserRoundSearch,
} from "lucide-react";
import { Link } from "react-router-dom";
import Badge from "../components/common/Badge.jsx";
import Card from "../components/common/Card.jsx";
import { formatScore } from "../utils/formatScore.js";

const features = [
  {
    icon: UserRoundSearch,
    title: "Role-specific practice",
    description: "Questions tailored to your role, experience, and the topics you want to sharpen.",
    tone: "bg-brand-50 text-brand-700",
  },
  {
    icon: RefreshCw,
    title: "Natural follow-ups",
    description: "Go deeper when your answer leaves a useful thread to explore.",
    tone: "bg-violet-50 text-violet-700",
  },
  {
    icon: AudioLines,
    title: "Speak or type",
    description: "Practice out loud, review your transcript, or answer in your own words.",
    tone: "bg-sky-50 text-sky-700",
  },
  {
    icon: BrainCircuit,
    title: "Useful AI feedback",
    description: "See strengths, gaps, and a clear rubric across every response.",
    tone: "bg-emerald-50 text-emerald-700",
  },
  {
    icon: Target,
    title: "Focus on weak spots",
    description: "Know which topics deserve another round of focused practice.",
    tone: "bg-amber-50 text-amber-700",
  },
  {
    icon: BarChart3,
    title: "See your progress",
    description: "Track score trends and skill growth over your interview history.",
    tone: "bg-indigo-50 text-indigo-700",
  },
];

const steps = [
  ["01", "Choose your focus", "Pick a role, level, and the skills you want to practice."],
  ["02", "Take the interview", "Answer tailored questions by text or voice, at your own pace."],
  ["03", "Grow with feedback", "Get a detailed review and a practical plan for what to do next."],
];

export default function Landing() {
  return (
    <div className="-mt-8 sm:-mt-10 lg:-mt-12">
      <section className="relative overflow-hidden pb-16 pt-16 sm:pb-20 sm:pt-24 lg:pb-24 lg:pt-28">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10">
          <div className="absolute -left-32 top-0 h-96 w-96 rounded-full bg-brand-100/70 blur-3xl" />
          <div className="absolute -right-32 top-12 h-96 w-96 rounded-full bg-violet-100/70 blur-3xl" />
          <div className="absolute inset-0 bg-[radial-gradient(#94a3b8_0.7px,transparent_0.7px)] [background-size:24px_24px] opacity-[0.18]" />
        </div>
        <div className="mx-auto max-w-4xl text-center">
          <Badge tone="brand" className="px-3 py-1.5">
            <span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-brand-500" />
            Your next opportunity starts with practice
          </Badge>
          <h1 className="mt-7 text-4xl font-semibold leading-[1.08] tracking-tight text-slate-950 sm:text-5xl lg:text-6xl">
            Walk into your next interview{" "}
            <span className="text-gradient">ready for anything.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">
            Build real confidence with role-specific mock interviews, thoughtful AI feedback, and a practice plan that keeps getting smarter with you.
          </p>
          <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
            <Link to="/signup" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-brand-600 px-6 text-sm font-semibold text-white shadow-brand transition duration-150 hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2">
              Get started free <ArrowRight aria-hidden="true" className="h-4 w-4" />
            </Link>
            <Link to="/login" className="inline-flex min-h-12 items-center justify-center rounded-xl border border-slate-200 bg-white/80 px-6 text-sm font-semibold text-slate-700 shadow-sm transition duration-150 hover:border-slate-300 hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2">
              Log in to your account
            </Link>
          </div>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs font-medium text-slate-500">
            <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-600" /> Built around your goals</span>
            <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-600" /> Practice at your own pace</span>
          </div>
        </div>

        <div className="mx-auto mt-14 max-w-4xl rounded-2xl border border-white/80 bg-white/80 p-2 shadow-elevated backdrop-blur sm:mt-16">
          <div className="rounded-xl border border-slate-200/80 bg-gradient-to-br from-slate-50 to-white p-5 sm:p-8">
            <div className="flex items-center justify-between border-b border-slate-200 pb-4">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-brand-700"><BrainCircuit className="h-4 w-4" /></span>
                <div><p className="text-xs font-semibold text-slate-800">Practice session</p><p className="text-[11px] text-slate-500">Python Backend Developer</p></div>
              </div>
              <Badge tone="success" dot>In progress</Badge>
            </div>
            <div className="grid gap-5 pt-6 sm:grid-cols-[1fr_180px] sm:items-center">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-brand-600">Question 3 of 8 · APIs</p>
                <p className="mt-2 text-lg font-semibold leading-7 text-slate-900 sm:text-xl">How would you design an API that can evolve without breaking existing clients?</p>
                <div className="mt-5 h-2 overflow-hidden rounded-full bg-slate-200"><div className="h-full w-[38%] rounded-full bg-brand-600" /></div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Answer feedback</p>
                <p className="mt-2 text-2xl font-semibold text-slate-900">{formatScore(7.8)}<span className="text-sm font-medium text-slate-400"> / 10</span></p>
                <div className="mt-3 flex gap-1.5">
                  <span className="h-1.5 flex-1 rounded-full bg-emerald-500" />
                  <span className="h-1.5 flex-1 rounded-full bg-emerald-500" />
                  <span className="h-1.5 flex-1 rounded-full bg-amber-400" />
                  <span className="h-1.5 flex-1 rounded-full bg-slate-200" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="py-12 sm:py-16">
        <div className="mb-8 max-w-xl">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-600">Everything you need to improve</p>
          <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">Practice that feels like progress.</h2>
          <p className="mt-3 text-sm leading-6 text-slate-500 sm:text-base">A realistic interview loop, with useful coaching built in at every step.</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map(({ icon: Icon, title, description, tone }) => (
            <Card key={title} className="transition duration-150 hover:-translate-y-0.5 hover:shadow-elevated">
              <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}>
                <Icon aria-hidden="true" className="h-5 w-5" />
              </span>
              <h3 className="mt-5 text-base font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-500">{description}</p>
            </Card>
          ))}
        </div>
      </section>

      <section className="py-12 sm:py-16">
        <div className="mb-8 text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-600">How it works</p>
          <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">From first question to next opportunity.</h2>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {steps.map(([number, title, description]) => (
            <Card key={number} className="relative overflow-hidden">
              <span className="text-sm font-bold tracking-widest text-brand-600">{number}</span>
              <h3 className="mt-5 text-base font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-500">{description}</p>
            </Card>
          ))}
        </div>
      </section>

      <section className="py-12 sm:py-16">
        <div className="relative overflow-hidden rounded-3xl bg-slate-950 px-6 py-10 text-center sm:px-10 sm:py-14">
          <div aria-hidden="true" className="absolute -right-10 -top-32 h-72 w-72 rounded-full bg-brand-600/30 blur-3xl" />
          <MessageSquareText aria-hidden="true" className="relative mx-auto h-7 w-7 text-brand-300" />
          <h2 className="relative mt-4 text-2xl font-semibold tracking-tight text-white sm:text-3xl">Your next interview is a practice session away.</h2>
          <p className="relative mx-auto mt-3 max-w-xl text-sm leading-6 text-slate-300">Get a clear picture of where you are—and a plan to get where you want to be.</p>
          <Link to="/signup" className="relative mt-6 inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-5 text-sm font-semibold text-slate-900 transition hover:bg-brand-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-slate-950">
            Start practicing <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
