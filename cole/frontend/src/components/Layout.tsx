import { Link, useLocation, useNavigate } from "react-router-dom";
import { ClassBar, DataNoticeStrip } from "./Common";
import { useAuth } from "../store/auth";

const NAV = [
  ["/", "Gateway"],
  ["/oem", "Network"],
  ["/functional", "Functional"],
  ["/vulnerabilities", "Vulnerabilities"],
  ["/capabilities", "Capabilities"],
  ["/planner", "Mission Planning"],
  ["/results", "Results"],
  ["/admin", "Groups & Audit"],
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  const nav = useNavigate();
  const { session, logout } = useAuth();

  return (
    <div className="min-h-screen flex flex-col">
      <ClassBar position="top" />
      <header className="flex items-center gap-4 px-4 py-2 border-b border-cole-edge bg-cole-panel">
        <Link to="/" className="font-bold text-cole-accent tracking-wide">
          COLE
        </Link>
        <nav className="flex flex-wrap gap-1 text-sm">
          {NAV.map(([path, label]) => {
            const active = path === "/" ? loc.pathname === "/" : loc.pathname.startsWith(path);
            return (
              <Link
                key={path}
                to={path}
                className={`px-2 py-1 rounded ${active ? "bg-sky-700 text-white" : "text-slate-300 hover:bg-cole-edge"}`}
              >
                {label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex items-center gap-3 text-xs text-slate-400">
          <span>
            {session?.display_name} · {session?.groups.join(", ")}
          </span>
          <button
            className="btn-ghost"
            onClick={() => {
              logout();
              nav("/login");
            }}
          >
            Sign out
          </button>
        </div>
      </header>
      <DataNoticeStrip />
      <main className="flex-1 p-4">{children}</main>
      <ClassBar position="bottom" />
    </div>
  );
}
