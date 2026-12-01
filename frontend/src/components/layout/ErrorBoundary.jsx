import { Component } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle } from "lucide-react";
import Button from "../common/Button.jsx";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
          <div className="max-w-md text-center">
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-50 text-amber-700">
              <AlertTriangle aria-hidden="true" className="h-7 w-7" />
            </span>
            <h1 className="mt-5 text-2xl font-semibold tracking-tight text-slate-950">Something went wrong</h1>
            <p className="mt-2 text-sm leading-6 text-slate-500">The page hit an unexpected error. Your account and interview data are safe.</p>
            <div className="mt-6 flex justify-center gap-3">
              <Button onClick={() => window.location.reload()}>Reload page</Button>
              <Link to="/" className="inline-flex min-h-10 items-center rounded-xl border border-slate-200 bg-white px-4 text-sm font-semibold text-slate-700">Go home</Link>
            </div>
          </div>
        </main>
      );
    }

    return this.props.children;
  }
}
