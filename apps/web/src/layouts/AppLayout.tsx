import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  Database,
  FileSpreadsheet,
  GitCompare,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Sun,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { StatusBadge } from "../components/Badge";
import { useTheme } from "../hooks/useTheme";
import { api } from "../services/api";
import type { ScanSummary } from "../types/api";
import { formatDateTime } from "../utils/format";

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
  end?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/app", label: "Overview", icon: <LayoutDashboard className="w-4 h-4" />, end: true },
  { to: "/app/datasets", label: "Datasets", icon: <Database className="w-4 h-4" /> },
  { to: "/app/scans/new", label: "New Scan", icon: <Plus className="w-4 h-4" /> },
  { to: "/app/scans", label: "Scan History", icon: <History className="w-4 h-4" />, end: true },
  { to: "/app/comparisons", label: "Comparisons", icon: <GitCompare className="w-4 h-4" /> },
  { to: "/app/reports", label: "Reports", icon: <FileSpreadsheet className="w-4 h-4" /> },
  { to: "/app/docs", label: "Documentation", icon: <BookOpen className="w-4 h-4" /> },
  { to: "/app/settings", label: "Settings", icon: <Settings className="w-4 h-4" /> },
];

function getPageMeta(pathname: string): { title: string; crumbs: string[] } {
  if (pathname === "/app") return { title: "Overview", crumbs: ["Workspace", "Overview"] };
  if (pathname.startsWith("/app/datasets"))
    return { title: "Datasets", crumbs: ["Workspace", "Datasets"] };
  if (pathname === "/app/scans/new")
    return { title: "New Dataset Scan", crumbs: ["Workspace", "Scans", "New Scan"] };
  if (pathname.match(/^\/app\/scans\/[^/]+\/run$/))
    return { title: "Scan Execution", crumbs: ["Workspace", "Scans", "Live Run"] };
  if (pathname.match(/^\/app\/scans\/[^/]+$/))
    return { title: "Audit Results", crumbs: ["Workspace", "Scans", "Audit Details"] };
  if (pathname.startsWith("/app/scans"))
    return { title: "Scan History", crumbs: ["Workspace", "Scan History"] };
  if (pathname.startsWith("/app/comparisons"))
    return { title: "Dataset Comparisons", crumbs: ["Workspace", "Comparisons"] };
  if (pathname.startsWith("/app/reports"))
    return { title: "Audit Reports", crumbs: ["Workspace", "Reports"] };
  if (pathname.startsWith("/app/docs"))
    return { title: "Documentation", crumbs: ["Workspace", "Documentation"] };
  if (pathname.startsWith("/app/settings"))
    return { title: "Settings", crumbs: ["Workspace", "Settings"] };
  return { title: "DataGate", crumbs: ["Workspace"] };
}

export function DataGateLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg
        width="28"
        height="28"
        viewBox="0 0 28 28"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
        aria-hidden="true"
      >
        <rect width="28" height="28" rx="7" fill="#4F46E5" />
        <path
          d="M8 8.5H14.5C18.0899 8.5 21 11.4101 21 15C21 18.5899 18.0899 21.5 14.5 21.5H8V8.5Z"
          stroke="white"
          strokeWidth="2.1"
        />
        <path d="M12 13L14.2 15.2L17.5 11.8" stroke="#5EEAD4" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {!compact && (
        <div className="leading-tight">
          <div className="text-sm font-semibold tracking-tight text-white">DataGate</div>
          <div className="text-[10px] font-medium text-slate-400">Dataset Quality QC</div>
        </div>
      )}
    </div>
  );
}

export function AppLayout({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [recentScans, setRecentScans] = useState<ScanSummary[]>([]);
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const { title, crumbs } = getPageMeta(location.pathname);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    setMobileNavOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    api
      .listScans()
      .then((rows) => {
        if (active) setRecentScans(rows.slice(0, 6));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [location.pathname]);

  const activeScanCount = recentScans.filter(
    (s) => s.status === "running" || s.status === "pending"
  ).length;

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    const q = searchQuery.trim();
    navigate(q ? `/app/scans?q=${encodeURIComponent(q)}` : "/app/scans");
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-slate-950 text-slate-200 border-r border-slate-800/80">
      <div className="h-14 px-4 flex items-center justify-between border-b border-slate-800/80">
        <Link to="/" className="hover:opacity-90 transition-opacity">
          <DataGateLogo />
        </Link>
        <button
          type="button"
          onClick={() => setMobileNavOpen(false)}
          className="lg:hidden p-1.5 text-slate-400 hover:text-white"
          aria-label="Close navigation menu"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Primary Sidebar">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                  : "text-slate-400 hover:text-slate-100 hover:bg-slate-900"
              }`
            }
          >
            {item.icon}
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-3 border-t border-slate-800/80 space-y-2.5">
        <div className="rounded-lg bg-slate-900 border border-slate-800 p-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-teal-400 font-medium">
            <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
            <span>Local-First Mode</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400 leading-relaxed">
            Bound to 127.0.0.1. Read-only scans. Zero external uploads or telemetry.
          </p>
        </div>

        <div className="flex items-center justify-between px-2 py-1.5 text-xs text-slate-400">
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-6 h-6 rounded-full bg-indigo-600/30 border border-indigo-500/40 text-indigo-200 flex items-center justify-center font-semibold text-[11px] shrink-0">
              DG
            </div>
            <div className="truncate">
              <div className="text-slate-200 font-medium truncate">Local Workspace</div>
              <div className="text-[10px] text-slate-500">Edition: MVP Community</div>
            </div>
          </div>
          <BarChart3 className="w-3.5 h-3.5 text-slate-500 shrink-0" />
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile sidebar drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="relative w-64 max-w-[80vw] h-full z-10">{sidebarContent}</div>
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
              aria-label="Open navigation menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                {crumbs.map((c, idx) => (
                  <span key={c} className="flex items-center gap-1.5">
                    {idx > 0 && <span>/</span>}
                    <span>{c}</span>
                  </span>
                ))}
              </div>
              <h1 className="text-base font-semibold tracking-tight text-slate-900 dark:text-white truncate">
                {title}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <form onSubmit={handleSearchSubmit} className="hidden md:flex items-center relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 pointer-events-none" />
              <input
                ref={searchInputRef}
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search scans... (Ctrl+K)"
                aria-label="Search scans or paths"
                className="w-60 pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-800 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
              />
            </form>

            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                aria-label="Recent scan activity"
              >
                <Bell className="w-4 h-4" />
                {activeScanCount > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-indigo-600 text-white text-[10px] font-bold flex items-center justify-center">
                    {activeScanCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-lg p-3 z-40">
                  <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
                    <span className="text-xs font-semibold">Recent Scan Activity</span>
                    <Activity className="w-3.5 h-3.5 text-slate-400" />
                  </div>
                  {recentScans.length === 0 ? (
                    <p className="py-4 text-xs text-slate-500 text-center">
                      No scans run yet in this local workspace.
                    </p>
                  ) : (
                    <ul className="mt-2 space-y-2 max-h-64 overflow-y-auto">
                      {recentScans.map((s) => (
                        <li key={s.id}>
                          <Link
                            to={
                              s.status === "running"
                                ? `/app/scans/${s.id}/run`
                                : `/app/scans/${s.id}`
                            }
                            onClick={() => setNotifOpen(false)}
                            className="block p-2 rounded-lg hover:bg-slate-50 dark:hover:bg-slate-800"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-medium truncate">{s.name}</span>
                              <StatusBadge status={s.status} />
                            </div>
                            <div className="text-[11px] text-slate-500 mt-0.5">
                              {s.total_images} images · {s.total_issues} issues ·{" "}
                              {formatDateTime(s.started_at)}
                            </div>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle light or dark theme"
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <Link
              to="/app/scans/new"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium shadow-sm transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>New Scan</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
