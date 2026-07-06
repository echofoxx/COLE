import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { MissionFunction, OEMDetail } from "../../lib/types";
import { Panel } from "../../components/Common";

export default function Functional() {
  const [oems, setOems] = useState<{ id: number; name: string }[]>([]);
  const [oemId, setOemId] = useState<number | null>(null);
  const [detail, setDetail] = useState<OEMDetail | null>(null);
  const [funcs, setFuncs] = useState<MissionFunction[]>([]);

  useEffect(() => {
    api.get<{ id: number; name: string }[]>("/api/oems").then((l) => {
      setOems(l);
      if (l.length) setOemId(l[0].id);
    });
  }, []);

  useEffect(() => {
    if (!oemId) return;
    api.get<OEMDetail>(`/api/oems/${oemId}`).then(setDetail);
    api.get<MissionFunction[]>(`/api/oems/${oemId}/functions`).then(setFuncs);
  }, [oemId]);

  const nodeName = (id: number) => detail?.nodes.find((n) => n.id === id)?.name || `node ${id}`;
  const roots = funcs.filter((f) => !f.parent_id);
  const childrenOf = (id: number) => funcs.filter((f) => f.parent_id === id);

  async function addRoot() {
    if (!oemId) return;
    const name = prompt("Mission function name?");
    if (!name) return;
    await api.post(`/api/oems/${oemId}/functions`, { name, weight: 1.0 });
    api.get<MissionFunction[]>(`/api/oems/${oemId}/functions`).then(setFuncs);
  }

  async function addChild(parent: MissionFunction) {
    if (!oemId) return;
    const name = prompt(`Sub-function of "${parent.name}"?`);
    if (!name) return;
    await api.post(`/api/oems/${oemId}/functions`, { name, parent_id: parent.id, weight: 0.5 });
    api.get<MissionFunction[]>(`/api/oems/${oemId}/functions`).then(setFuncs);
  }

  function FuncNode({ f, depth }: { f: MissionFunction; depth: number }) {
    return (
      <div style={{ marginLeft: depth * 18 }} className="mb-1">
        <div className="flex items-center gap-2 panel px-2 py-1">
          <span className="text-slate-100 text-sm">{f.name}</span>
          <span className="badge bg-cole-edge text-slate-300">w {f.weight}</span>
          {f.node_weights?.length > 0 && (
            <span className="text-[11px] text-slate-400">
              → {f.node_weights.map((nw) => `${nodeName(nw.node_id)} (${nw.weight})`).join(", ")}
            </span>
          )}
          <button className="btn-ghost ml-auto text-xs" onClick={() => addChild(f)}>
            + sub
          </button>
        </div>
        {childrenOf(f.id).map((c) => (
          <FuncNode key={c.id} f={c} depth={depth + 1} />
        ))}
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto">
      <div className="flex items-center gap-3 mb-3">
        <h1 className="text-xl font-bold">Functional Characterization</h1>
        <select className="input w-72" value={oemId ?? ""} onChange={(e) => setOemId(Number(e.target.value))}>
          {oems.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </select>
        <button className="btn ml-auto" onClick={addRoot}>
          + Mission function
        </button>
      </div>
      <Panel title="Mission / Function hierarchy">
        {roots.length === 0 && <div className="text-xs text-slate-500">No functions yet.</div>}
        {roots.map((r) => (
          <FuncNode key={r.id} f={r} depth={0} />
        ))}
      </Panel>
      <div className="text-xs text-slate-500 mt-2">
        Each function carries a weight and maps to supporting nodes; the scoring engine propagates node effects up
        this tree to Operational Status / Compromise / At-Risk scores.
      </div>
    </div>
  );
}
