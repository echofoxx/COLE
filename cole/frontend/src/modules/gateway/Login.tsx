import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import { useAuth } from "../../store/auth";
import { ClassBar, CLASSIFICATION, DATA_NOTICE } from "../../components/Common";
import type { SessionInfo } from "../../lib/types";

export default function Login() {
  const nav = useNavigate();
  const setSession = useAuth((s) => s.setSession);
  const [username, setUsername] = useState("analyst");
  const [password, setPassword] = useState("analyst");
  const [sessionName, setSessionName] = useState("Planning session 1");
  const [err, setErr] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      const s = await api.post<SessionInfo>("/api/auth/login", {
        username,
        password,
        session_name: sessionName,
      });
      setSession(s);
      nav("/");
    } catch (e: any) {
      setErr(e.message || "Login failed");
    }
  }

  return (
    <div className="min-h-screen flex flex-col">
      <ClassBar position="top" />
      <div className="flex-1 flex items-center justify-center">
        <form onSubmit={submit} className="panel p-6 w-80 space-y-3">
          <div className="text-center">
            <div className="text-2xl font-bold text-cole-accent">COLE</div>
            <div className="text-xs text-slate-400">Cyberspace Operations Lethality &amp; Effectiveness</div>
          </div>
          <div className="text-[11px] text-amber-300 text-center">{DATA_NOTICE}</div>
          <label className="block text-xs text-slate-400">Named session</label>
          <input className="input" value={sessionName} onChange={(e) => setSessionName(e.target.value)} />
          <label className="block text-xs text-slate-400">Username</label>
          <input className="input" value={username} onChange={(e) => setUsername(e.target.value)} />
          <label className="block text-xs text-slate-400">Password</label>
          <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          {err && <div className="text-xs text-red-400">{err}</div>}
          <button className="btn w-full">Sign in</button>
          <div className="text-[11px] text-slate-500 leading-relaxed">
            Demo users: <code>admin/admin</code>, <code>analyst/analyst</code>, <code>planner/planner</code>
          </div>
        </form>
      </div>
      <div className="text-center text-[11px] text-slate-600 pb-1">{CLASSIFICATION}</div>
      <ClassBar position="bottom" />
    </div>
  );
}
