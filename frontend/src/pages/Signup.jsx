import { BrainCircuit, Eye, EyeOff, Mail, UserRound } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import Button from "../components/common/Button.jsx";
import Input from "../components/common/Input.jsx";
import Toast from "../components/common/Toast.jsx";
import useAuth from "../hooks/useAuth.js";

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || "Could not create the account. Please try again.";
}

export default function Signup() {
  const { token, signup } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (token) {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!fullName.trim()) {
      setError("Full name is required.");
      return;
    }
    if (!email.trim()) {
      setError("Email is required.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    setSubmitting(true);
    try {
      await signup({ email: email.trim(), password, full_name: fullName.trim() });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="relative mx-auto flex min-h-[68vh] max-w-md items-center justify-center py-8">
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-8 top-8 -z-10 h-64 rounded-full bg-gradient-to-br from-brand-100/70 via-violet-100/50 to-sky-100/40 blur-3xl" />
      <div className="w-full rounded-3xl border border-white/80 bg-white/90 p-6 shadow-elevated backdrop-blur sm:p-9">
        <div className="mb-7 text-center">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-600 to-violet-500 text-white shadow-brand">
            <BrainCircuit aria-hidden="true" className="h-6 w-6" />
          </span>
          <p className="mt-4 text-sm font-bold tracking-tight text-slate-950">MockMentor<span className="text-brand-600"> AI</span></p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-950">Create your account</h1>
          <p className="mt-2 text-sm text-slate-500">Build confidence with practice tailored to you.</p>
        </div>

        <Toast message={error} />

        <form onSubmit={handleSubmit} className="grid gap-4">
          <Input
            label="Full name"
            type="text"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            autoComplete="name"
            placeholder="Sam Candidate"
            required
            endAdornment={<UserRound aria-hidden="true" className="mr-2 h-4 w-4 text-slate-400" />}
          />
          <Input
            label="Email address"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="email"
            placeholder="you@example.com"
            required
            endAdornment={<Mail aria-hidden="true" className="mr-2 h-4 w-4 text-slate-400" />}
          />
          <Input
            label="Password"
            type={showPassword ? "text" : "password"}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="new-password"
            placeholder="At least 8 characters"
            minLength={8}
            required
            hint="Use at least 8 characters."
            endAdornment={
              <button
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="mr-1 flex h-9 w-9 items-center justify-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            }
          />
          <Button type="submit" loading={submitting} className="mt-1 w-full">
            Create account
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-500">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-brand-700 hover:text-brand-800">Sign in</Link>
        </p>
      </div>
    </section>
  );
}
