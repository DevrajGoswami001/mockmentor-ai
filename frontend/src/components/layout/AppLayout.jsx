import { Link } from "react-router-dom";
import Navbar from "./Navbar.jsx";

export default function AppLayout({ children }) {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="page-shell min-w-0 flex-1 py-8 sm:py-10 lg:py-12">
        {children}
      </main>
      <footer className="border-t border-slate-200/80 bg-white/70">
        <div className="page-shell flex flex-col gap-2 py-5 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between">
          <span>© {new Date().getFullYear()} MockMentor AI</span>
          <span>Practice with purpose. Interview with confidence.</span>
          <Link to="/" className="font-medium text-slate-600 transition hover:text-brand-700">Back to home</Link>
        </div>
      </footer>
    </div>
  );
}
