import { ArrowLeft, CircleHelp } from "lucide-react";
import Button from "../components/common/Button.jsx";

export default function NotFound() {
  return (
    <section className="mx-auto flex min-h-[55vh] max-w-lg flex-col items-center justify-center text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
        <CircleHelp aria-hidden="true" className="h-7 w-7" />
      </span>
      <p className="mt-6 text-sm font-semibold uppercase tracking-[0.16em] text-brand-600">404 · Page not found</p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">This page took a wrong turn.</h1>
      <p className="mt-3 text-sm leading-6 text-slate-500">The link may be outdated, or the page may have moved. Let’s get you back on track.</p>
      <Button className="mt-6" onClick={() => window.history.back()}>
        <ArrowLeft aria-hidden="true" className="h-4 w-4" />
        Go back
      </Button>
    </section>
  );
}
