import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { Capability, OEMDetail } from "../../lib/types";
import { AccreditationBadge, NonAccreditedWarning, Panel } from "../../components/Common";

const TACTICS = [
  "Recon", "Resource Dev", "Initial Access", "Execution", "Persistence", "Priv Esc",
  "Defense Evasion", "Cred Access", "Discovery", "Lateral Movement", "Collection", "C2", "Exfil", "Impact",
];

interface Ranked {
  capability_id: number;
  name: string;
  effect_type: string;
  technique_tags: string[];
  reliability: number;
  accreditation_status: string;
  expected_effect: string;
  prerequisites: string[];
  similarity: { score: number; model_version: string; components: any[] };
}

export default function CapabilityLibrary() {
  const [caps, setCaps] = useState<Capability[]>([]);
  const [q, setQ] = useState("");
  const [tactic, setTactic] = useState("");
  const [oems, setOems] = useState<{ id: number; name: string }[]>([]);
  const [oemId, setOemId] = useState<number | null>(null);
  const [detail, setDetail] = useState<OEMDetail | null>(null);
  const [nodeId, setNodeId] = useState<number | null>(null);
  const [ranked, setRanked] = useState<Ranked[]>([]);
  const [open, setOpen] = useState<number | null>(null);

  useEffect(() => {
    api.get<{ id: number; name: string }[]>("/api/oems").then((l) => {
      setOems(l);
      if (l.length) setOemId(l[0].id);
    });
  }, []);
  useEffect(() => {
    if (oemId) api.get<OEMDetail>(`/api/oems/${oemId}`).then((d) => { setDetail(d); setNodeId(d.nodes[0]?.id ?? null); });
  }, [oemId]);
  useEffect(() => {
    api.get<Capability[]>(`/api/capabilities?q=${encodeURIComponent(q)}&technique=${encodeURIComponent(tactic)}`).then(setCaps);
  }, [q, tactic]);
  useEffect(() => {
    if (nodeId) api.get<{ ranked: Ranked[] }>(`/api/capabilities/rank/for-node/${nodeId}`).then((r) => setRanked(r.ranked));
  }, [nodeId]);

  return (
    <div className="grid grid-cols-2 gap-4">
      <div>
        <div className="flex items-center gap-2 mb-3 flex-wrap">
          <h1 className="text-xl font-bold">Capability Management</h1>
          <input className="input w-40" placeholder="keyword…" value={q} onChange={(e) => setQ(e.target.value)} />
          <select className="input w-40" value={tactic} onChange={(e) => setTactic(e.target.value)}>
            <option value="">All tactics</option>
            {TACTICS.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        <Panel title={`Catalog (${caps.length})`}>
          <div className="space-y-2 max-h-[70vh] overflow-auto">
            {caps.map((c) => (
              <div key={c.id} className="panel p-2">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{c.name}</span>
                  <AccreditationBadge status={c.accreditation_status} />
                  <span className="badge bg-cole-edge text-slate-300 ml-auto">{c.effect_type}</span>
                </div>
                <div className="text-xs text-slate-400 mt-1">{c.description}</div>
                <div className="text-[11px] text-slate-500 mt-1">
                  Techniques: {c.technique_tags.join(", ")} · reliability {c.reliability}
                </div>
                <div className="mt-1">
                  <NonAccreditedWarning status={c.accreditation_status} />
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div>
        <div className="flex items-center gap-2 mb-3 flex-wrap">
          <h2 className="font-semibold">Similarity ranking vs node</h2>
          <select className="input w-40" value={oemId ?? ""} onChange={(e) => setOemId(Number(e.target.value))}>
            {oems.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
          <select className="input w-44" value={nodeId ?? ""} onChange={(e) => setNodeId(Number(e.target.value))}>
            {detail?.nodes.map((n) => (
              <option key={n.id} value={n.id}>
                {n.name} [{n.node_type}]
              </option>
            ))}
          </select>
        </div>
        <Panel title="Ranked candidate capabilities">
          <div className="space-y-2 max-h-[70vh] overflow-auto">
            {ranked.map((r) => (
              <div key={r.capability_id} className="panel p-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm text-sky-300">{(r.similarity.score * 100).toFixed(0)}%</span>
                  <span className="font-semibold text-sm">{r.name}</span>
                  <AccreditationBadge status={r.accreditation_status} />
                  <button
                    className="btn-ghost text-xs ml-auto"
                    onClick={() => setOpen(open === r.capability_id ? null : r.capability_id)}
                  >
                    {open === r.capability_id ? "hide" : "why?"}
                  </button>
                </div>
                <div className="h-1.5 rounded bg-cole-edge overflow-hidden mt-1">
                  <div className="h-full bg-sky-500" style={{ width: `${r.similarity.score * 100}%` }} />
                </div>
                {open === r.capability_id && (
                  <div className="mt-2 text-xs">
                    <div className="text-slate-400 mb-1">
                      Effect: {r.expected_effect} · techniques {r.technique_tags.join(", ")}
                    </div>
                    <NonAccreditedWarning status={r.accreditation_status} />
                    <table className="w-full mt-1">
                      <thead className="text-slate-500 text-[10px]">
                        <tr>
                          <th className="text-left">component</th>
                          <th>weight</th>
                          <th>raw</th>
                          <th>contribution</th>
                          <th className="text-left">matched</th>
                        </tr>
                      </thead>
                      <tbody>
                        {r.similarity.components.map((c: any) => (
                          <tr key={c.component} className="text-slate-300">
                            <td>{c.component}</td>
                            <td className="text-center">{c.weight}</td>
                            <td className="text-center">{c.raw}</td>
                            <td className="text-center">{c.contribution}</td>
                            <td className="text-slate-400">{(c.matched || []).join(", ") || "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <div className="text-[10px] text-slate-500 mt-1">model {r.similarity.model_version}</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
