import { BrainCircuit, LayoutDashboard, LogOut, Menu, Plus, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink } from "react-router-dom";
import useAuth from "../../hooks/useAuth.js";
import Button from "../common/Button.jsx";

const authenticatedLinks = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/interview/setup", label: "New interview", icon: Plus },
  { to: "/analytics", label: "Analytics" },
];

function getInitials(name = "") {
  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("");
  return initials.toUpperCase() || "MM";
}

function NavigationLink({ to, label, icon: Icon, onClick }) {
  return (
    <NavLink
      to={to}
      onClick={onClick}
      className={({ isActive }) =>
        `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition duration-150 ${
          isActive
            ? "bg-brand-50 text-brand-700"
            : "text-slate-600 hover:bg-slate-100 hover:text-slate-950"
        }`
      }
    >
      {Icon && <Icon aria-hidden="true" className="h-4 w-4" />}
      {label}
    </NavLink>
  );
}

export default function Navbar() {
  const { user, token, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const displayName = user?.full_name || user?.email || "Candidate";

  function closeMenu() {
    setMenuOpen(false);
  }

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/85 backdrop-blur-xl">
      <div className="page-shell flex h-16 items-center justify-between gap-4">
        <Link
          to={token ? "/dashboard" : "/"}
          onClick={closeMenu}
          className="flex shrink-0 items-center gap-2.5 rounded-lg text-slate-950"
          aria-label="MockMentor AI home"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-violet-500 text-white shadow-brand">
            <BrainCircuit aria-hidden="true" className="h-5 w-5" />
          </span>
          <span className="text-sm font-bold tracking-tight sm:text-base">MockMentor<span className="text-brand-600"> AI</span></span>
        </Link>

        {token ? (
          <>
            <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">
              {authenticatedLinks.map((item) => (
                <NavigationLink key={item.to} {...item} />
              ))}
            </nav>
            <div className="hidden items-center gap-3 md:flex">
              <div className="flex items-center gap-2.5 border-l border-slate-200 pl-4">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-700">
                  {getInitials(displayName)}
                </span>
                <span className="max-w-36 truncate text-sm font-medium text-slate-700">{displayName}</span>
              </div>
              <Button variant="ghost" size="sm" onClick={logout}>
                <LogOut aria-hidden="true" className="h-4 w-4" />
                <span>Log out</span>
              </Button>
            </div>
          </>
        ) : (
          <nav aria-label="Account navigation" className="hidden items-center gap-2 sm:flex">
            <Link to="/login" className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 transition hover:text-slate-950">Log in</Link>
            <Link to="/signup" className="inline-flex min-h-10 items-center justify-center rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2">Create account</Link>
          </nav>
        )}

        <Button
          variant="secondary"
          size="icon"
          className="md:hidden"
          onClick={() => setMenuOpen((open) => !open)}
          aria-expanded={menuOpen}
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </Button>
      </div>

      {menuOpen && (
        <div className="border-t border-slate-200 bg-white px-4 py-3 shadow-card md:hidden">
          <nav aria-label="Mobile navigation" className="page-shell grid gap-1 px-0">
            {token ? (
              <>
                {authenticatedLinks.map((item) => (
                  <NavigationLink key={item.to} {...item} onClick={closeMenu} />
                ))}
                <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-700">{getInitials(displayName)}</span>
                    <span className="truncate text-sm font-medium text-slate-700">{displayName}</span>
                  </div>
                  <Button variant="ghost" size="sm" onClick={() => { logout(); closeMenu(); }}>
                    <LogOut className="h-4 w-4" /> Log out
                  </Button>
                </div>
              </>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <Link to="/login" onClick={closeMenu} className="inline-flex min-h-10 items-center justify-center rounded-xl border border-slate-200 text-sm font-semibold text-slate-700">Log in</Link>
                <Link to="/signup" onClick={closeMenu} className="inline-flex min-h-10 items-center justify-center rounded-xl bg-brand-600 text-sm font-semibold text-white">Create account</Link>
              </div>
            )}
          </nav>
        </div>
      )}
    </header>
  );
}
