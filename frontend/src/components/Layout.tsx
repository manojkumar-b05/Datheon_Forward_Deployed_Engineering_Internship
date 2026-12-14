import { Activity, FileSearch, FolderOpen, Gauge, LayoutDashboard, LogOut, Moon, Network, Search, Settings, Sun, Tags, Upload, Users } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ROLES, cx, initials } from "../lib/utils";
import { TierBadge } from "./ui";

export const Logo = ({ size = 28 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden>
    <rect width="32" height="32" rx="8" fill="var(--c-accent)" />
    <path d="M8 9l8 15 8-15" stroke="#fff" strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/pipeline", label: "Pipeline Studio", icon: Network },
  { to: "/ingestion", label: "Ingestion", icon: Upload },
  { to: "/explorer", label: "Explorer", icon: FolderOpen },
  { to: "/search", label: "Vector Search", icon: Search },
  { to: "/metadata", label: "Metadata", icon: Tags },
  { to: "/benchmarks", label: "Benchmarks", icon: Gauge },
  { to: "/monitoring", label: "Monitoring", icon: Activity },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const [theme, setTheme] = useState(document.documentElement.dataset.theme ?? "dark");
  const toggle = () => {
    const t = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t; localStorage.setItem("vexora.theme", t); setTheme(t);
  };
  const item = (to: string, label: string, Icon: typeof Search, end?: boolean) => (
    <NavLink key={to} to={to} end={end} title={label}
      className={({ isActive }) => cx("flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition", isActive ? "bg-accent/15 font-medium text-fg" : "text-muted hover:bg-panel2 hover:text-fg")}>
      <Icon className="h-[18px] w-[18px] shrink-0" /><span className="hidden md:inline">{label}</span>
    </NavLink>
  );
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-14 shrink-0 flex-col border-r border-line bg-panel px-2 py-4 md:w-60 md:px-3">
        <div className="mb-5 flex items-center gap-2.5 px-1.5"><Logo /><span className="hidden text-lg font-semibold tracking-tight md:inline">Vexora</span></div>
        <nav className="flex flex-1 flex-col gap-1">
          {NAV.map((n) => item(n.to, n.label, n.icon, n.end))}
          {user && user.tier >= 4 && item("/users", "Users", Users)}
        </nav>
        <div className="flex flex-col gap-1 border-t border-line pt-3">
          {item("/settings", "Settings", Settings)}
          <button onClick={toggle} className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted hover:bg-panel2 hover:text-fg" title="Toggle theme">
            {theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}<span className="hidden md:inline">{theme === "dark" ? "Light mode" : "Dark mode"}</span>
          </button>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-line bg-bg/80 px-4 backdrop-blur md:px-6">
          <div className="flex items-center gap-2 text-sm text-muted"><FileSearch className="h-4 w-4" /><span className="hidden sm:inline">Enterprise Document Intelligence &amp; Vector ETL</span></div>
          {user && (
            <div className="flex items-center gap-3">
              <TierBadge tier={user.tier} />
              <div className="flex items-center gap-2.5">
                <div className="grid h-8 w-8 place-items-center rounded-full bg-accent/20 text-xs font-semibold text-accent">{initials(user.full_name)}</div>
                <div className="hidden text-left leading-tight sm:block"><div className="text-sm font-medium">{user.full_name}</div><div className="text-xs text-muted">{ROLES[user.tier]}</div></div>
              </div>
              <button onClick={logout} title="Sign out" className="rounded-lg p-2 text-muted hover:bg-panel2 hover:text-fg"><LogOut className="h-4 w-4" /></button>
            </div>
          )}
        </header>
        <main className="fade-in mx-auto w-full max-w-[1400px] flex-1 p-4 md:p-6"><Outlet /></main>
      </div>
    </div>
  );
}
