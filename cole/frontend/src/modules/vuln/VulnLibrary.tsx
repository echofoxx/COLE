import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import type { Vulnerability } from "../../lib/types";
import { Panel } from "../../components/Common";
import { useAuth } from "../../store/auth";

export default function VulnLibrary() {
  const can = useAuth((s) => s.can);
  const [vulns, setVulns] = useState<Vulnerability[]>([]);
  const [q, setQ] = useState("");
  const [sevMin, setSevMin] = useState(0);
  const [expMin, setExpMin] = useState(0);
  const [status, setStatus] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  function load() {
    api
      .get<Vulnerability[]>(`/api/vulnerabilities?q=${encodeURIComponent(q)}&severity_min=${sevMin}&exploitability_min=${expMin}`)
      .then(setVulns);
  }
  useEffect(load, [q, sevMin, expMin]);

  async function onImport(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.upload<{ created: number; updated: number; total: number }>(
        "/api/vulnerabilities/import",
        file
      );
      setStatus(`Imported: ${res.created} new / ${res.updated} updated (offline NVD-style).`);
      load();
    } catch (err: any) {
      setStatus(err.message);
    }
    if (fileRef.current) fileRef.current.value = "";
  }

  async function addManual() {
    const sid = prompt("Synthetic ID (e.g. SYN-CVE-2026-1000)?");
    if (!sid) return;
    const title = prompt("Title?") || "Synthetic vuln";
    await api.post("/api/vulnerabilities", {
      synthetic_id: sid,
      title,
      affected_software: prompt("Affected software?") || "",
      affected_service: prompt("Affected service?") || "",
      severity: Number(prompt("Severity 0-10?") || "5"),
      exploitability: Number(prompt("Exploitability 0-1?") || "0.5"),
      source: "manual",
    });
    load();
  }

  return (
    <div>
      <div className="flex items-center gap-3 mb-3 flex-wrap">
        <h1 className="text-xl font-bold">Vulnerability Management</h1>
        <input className="input w-56" placeholder="search…" value={q} onChange={(e) => setQ(e.target.value)} />
        <label className="text-xs text-slate-400">
          sev ≥ {sevMin}
          <input type="range" min="0" max="10" value={sevMin} onChange={(e) => setSevMin(Number(e.target.value))} />
        </label>
        <label className="text-xs text-slate-400">
          exploit ≥ {expMin}
          <input type="range" min="0" max="1" step="0.05" value={expMin} onChange={(e) => setExpMin(Number(e.target.value))} />
        </label>
        <div className="ml-auto flex gap-2">
          <button className="btn-ghost" onClick={addManual} disabled={!can("edit")}>
            + Manual
          </button>
          <button className="btn" onClick={() => fileRef.current?.click()} disabled={!can("import")}>
            Import NVD-style JSON
          </button>
          <input ref={fileRef} type="file" accept="application/json" hidden onChange={onImport} />
        </div>
      </div>
      {status && <div className="text-xs text-emerald-400 mb-2">{status}</div>}
      <Panel>
        <div className="overflow-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-slate-400 text-xs border-b border-cole-edge">
              <tr>
                <th className="py-1 pr-2">Synthetic ID</th>
                <th className="pr-2">Title</th>
                <th className="pr-2">Software</th>
                <th className="pr-2">Service</th>
                <th className="pr-2">Sev</th>
                <th className="pr-2">Exploit</th>
                <th className="pr-2">Source</th>
              </tr>
            </thead>
            <tbody>
              {vulns.map((v) => (
                <tr key={v.id} className="border-b border-cole-edge/40">
                  <td className="py-1 pr-2 font-mono text-xs text-sky-300">{v.synthetic_id}</td>
                  <td className="pr-2">{v.title}</td>
                  <td className="pr-2 text-slate-400">{v.affected_software}</td>
                  <td className="pr-2 text-slate-400">{v.affected_service}</td>
                  <td className="pr-2">{v.severity}</td>
                  <td className="pr-2">{v.exploitability}</td>
                  <td className="pr-2">
                    <span className="badge bg-cole-edge text-slate-300">{v.source}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
