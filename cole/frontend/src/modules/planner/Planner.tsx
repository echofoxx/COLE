import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import type { AttackStep, Capability, CalculationRun, MissionPlan, OEMDetail } from "../../lib/types";
import { AccreditationBadge, NonAccreditedWarning, Panel } from "../../components/Common";
import { useAuth } from "../../store/auth";

export default function Planner() {
  const can = useAuth((s) => s.can);
  const nav = useNavigate();
  const [oems, setOems] = useState<{ id: number; name: string }[]>([]);
  const [oemId, setOemId] = useState<number | null>(null);
  const [detail, setDetail] = useState<OEMDetail | null>(null);
  const [caps, setCaps] = useState<Capability[]>([]);
  const [plans, setPlans] = useState<MissionPlan[]>([]);
  const [plan, setPlan] = useState<MissionPlan | null>(null);
  const [tab, setTab] = useState<"calc" | "effects" | "path">("calc");
  const [status, setStatus] = useState("");

  useEffect(() => {
    api.get<{ id: number; name: string }[]>("/api/oems").then((l) => {
      setOems(l);
      if (l.length) setOemId(l[0].id);
    });
    api.get<Capability[]>("/api/capabilities").then(setCaps);
  }, []);
  useEffect(() => {
    if (!oemId) return;
    api.get<OEMDetail>(`/api/oems/${oemId}`).then(setDetail);
    api.get<MissionPlan[]>(`/api/plans?oem_id=${oemId}`).then((p) => {
      setPlans(p);
      setPlan(p[0] ?? null);
    });
  }, [oemId]);

  const nodeName = (id?: number | null) => (id ? detail?.nodes.find((n) => n.id === id)?.name || `#${id}` : "—");
  const capName = (id: number) => caps.find((c) => c.id === id)?.name || `cap ${id}`;
  const capOf = (id: number) => caps.find((c) => c.id === id);

  async function newPlan() {
    if (!oemId) return;
    const name = prompt("Plan name?");
    if (!name) return;
    const seq = confirm("Chained/exchange-chain sequencing? OK = chained, Cancel = single") ? "chained" : "single";
    const p = await api.post<MissionPlan>("/api/plans", { oem_id: oemId, name, sequencing_type: seq, steps: [] });
    const list = await api.get<MissionPlan[]>(`/api/plans?oem_id=${oemId}`);
    setPlans(list);
    setPlan(list.find((x) => x.id === p.id) ?? p);
  }

  async function savePlan(next: MissionPlan) {
    const saved = await api.put<MissionPlan>(`/api/plans/${next.id}`, {
      oem_id: next.oem_id,
      name: next.name,
      description: next.description,
      sequencing_type: next.sequencing_type,
      effects_model: next.effects_model,
      calc_settings: next.calc_settings,
      steps: next.steps.map((s, i) => ({ ...s, sequence_index: i })),
    });
    setPlan(saved);
    setStatus("Plan saved");
  }

  function addStep() {
    if (!plan || !detail) return;
    const target = detail.nodes[0];
    const step: AttackStep = {
      sequence_index: plan.steps.length,
      source_node_id: null,
      target_node_id: target.id,
      capability_id: caps[0]?.id,
    };
    setPlan({ ...plan, steps: [...plan.steps, step] });
  }
  function updateStep(i: number, patch: Partial<AttackStep>) {
    if (!plan) return;
    const steps = plan.steps.map((s, idx) => (idx === i ? { ...s, ...patch } : s));
    setPlan({ ...plan, steps });
  }
  function removeStep(i: number) {
    if (!plan) return;
    setPlan({ ...plan, steps: plan.steps.filter((_, idx) => idx !== i) });
  }

  async function calculate() {
    if (!plan) return;
    await savePlan(plan);
    const run = await api.post<CalculationRun>(`/api/plans/${plan.id}/calculate`);
    setStatus(`Calculated run #${run.id}`);
    nav(`/results?run=${run.id}`);
  }

  async function duplicatePlan() {
    if (!plan) return;
    await api.post(`/api/plans/${plan.id}/duplicate`);
    const list = await api.get<MissionPlan[]>(`/api/plans?oem_id=${oemId}`);
    setPlans(list);
  }
  async function deletePlan() {
    if (!plan) return;
    await api.del(`/api/plans/${plan.id}`);
    const list = await api.get<MissionPlan[]>(`/api/plans?oem_id=${oemId}`);
    setPlans(list);
    setPlan(list[0] ?? null);
  }

  return (
    <div>
      <div className="flex items-center gap-2 mb-3 flex-wrap">
        <h1 className="text-xl font-bold">Mission Planning</h1>
        <select className="input w-56" value={oemId ?? ""} onChange={(e) => setOemId(Number(e.target.value))}>
          {oems.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </select>
        <select className="input w-56" value={plan?.id ?? ""} onChange={(e) => setPlan(plans.find((p) => p.id === Number(e.target.value)) ?? null)}>
          {plans.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.sequencing_type})
            </option>
          ))}
        </select>
        <button className="btn-ghost" onClick={newPlan} disabled={!can("edit")}>New</button>
        <button className="btn-ghost" onClick={duplicatePlan} disabled={!plan || !can("edit")}>Duplicate</button>
        <button className="btn-ghost" onClick={deletePlan} disabled={!plan || !can("edit")}>Delete</button>
        <button className="btn ml-auto" onClick={calculate} disabled={!plan || !can("calculate")}>
          Calculate
        </button>
      </div>
      {status && <div className="text-xs text-emerald-400 mb-2">{status}</div>}

      {!plan && <div className="text-sm text-slate-500">No plan selected. Create one to begin.</div>}

      {plan && (
        <div className="grid grid-cols-[1fr_320px] gap-4">
          <Panel
            title="Attack steps"
            right={
              <div className="flex gap-2 items-center">
                <label className="text-xs text-slate-400">Sequencing</label>
                <select
                  className="input w-32"
                  value={plan.sequencing_type}
                  onChange={(e) => setPlan({ ...plan, sequencing_type: e.target.value })}
                >
                  <option value="single">single</option>
                  <option value="chained">chained</option>
                </select>
                <button className="btn-ghost" onClick={addStep}>+ attack</button>
                <button className="btn" onClick={() => savePlan(plan)}>Save</button>
              </div>
            }
          >
            <div className="space-y-2">
              {plan.steps.map((s, i) => {
                const cap = capOf(s.capability_id);
                return (
                  <div key={i} className="panel p-2">
                    <div className="flex items-center gap-2 flex-wrap text-sm">
                      <span className="badge bg-sky-800 text-sky-100">#{i + 1}</span>
                      <label className="text-xs text-slate-400">source</label>
                      <select
                        className="input w-36"
                        value={s.source_node_id ?? ""}
                        onChange={(e) => updateStep(i, { source_node_id: e.target.value ? Number(e.target.value) : null })}
                      >
                        <option value="">(external)</option>
                        {detail?.nodes.map((n) => (
                          <option key={n.id} value={n.id}>{n.name}</option>
                        ))}
                      </select>
                      <label className="text-xs text-slate-400">target</label>
                      <select
                        className="input w-36"
                        value={s.target_node_id}
                        onChange={(e) => updateStep(i, { target_node_id: Number(e.target.value) })}
                      >
                        {detail?.nodes.map((n) => (
                          <option key={n.id} value={n.id}>{n.name}</option>
                        ))}
                      </select>
                      <button className="btn-ghost text-xs ml-auto" onClick={() => removeStep(i)}>✕</button>
                    </div>
                    <div className="flex items-center gap-2 mt-1">
                      <label className="text-xs text-slate-400">capability</label>
                      <select
                        className="input w-56"
                        value={s.capability_id}
                        onChange={(e) => updateStep(i, { capability_id: Number(e.target.value) })}
                      >
                        {caps.map((c) => (
                          <option key={c.id} value={c.id}>{c.name}</option>
                        ))}
                      </select>
                      {cap && <AccreditationBadge status={cap.accreditation_status} />}
                    </div>
                    {cap && (
                      <div className="mt-1">
                        <div className="text-[11px] text-slate-500">
                          techniques: {cap.technique_tags.join(", ")}
                        </div>
                        <NonAccreditedWarning status={cap.accreditation_status} />
                      </div>
                    )}
                  </div>
                );
              })}
              {plan.steps.length === 0 && <div className="text-xs text-slate-500">No attack steps yet.</div>}
            </div>
          </Panel>

          <div>
            <div className="flex gap-1 mb-2">
              {(["calc", "effects", "path"] as const).map((t) => (
                <button
                  key={t}
                  className={`btn-ghost text-xs ${tab === t ? "bg-cole-edge" : ""}`}
                  onClick={() => setTab(t)}
                >
                  {t === "calc" ? "Calculation Details" : t === "effects" ? "Effects Models" : "Attack Path"}
                </button>
              ))}
            </div>
            <Panel>
              {tab === "calc" && (
                <div className="text-xs space-y-1 text-slate-300">
                  <div>Plan: {plan.name}</div>
                  <div>Sequencing: {plan.sequencing_type}</div>
                  <div>Effects model: {plan.effects_model}</div>
                  <div>Steps: {plan.steps.length}</div>
                  <div className="text-slate-500 mt-2">
                    "single" combines steps as 1 − ∏(1 − eᵢ); "chained" as ∏ eᵢ.
                  </div>
                </div>
              )}
              {tab === "effects" && (
                <div className="text-xs text-slate-300">
                  <div>Effect types in this plan:</div>
                  <ul className="list-disc ml-4 mt-1">
                    {plan.steps.map((s, i) => (
                      <li key={i}>
                        {capName(s.capability_id)} — {capOf(s.capability_id)?.effect_type}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {tab === "path" && (
                <div className="text-xs text-slate-300 space-y-1">
                  {plan.steps.map((s, i) => (
                    <div key={i} className="flex items-center gap-1">
                      <span className="text-slate-500">{nodeName(s.source_node_id)}</span>
                      <span>→</span>
                      <span className="text-sky-300">{nodeName(s.target_node_id)}</span>
                      <span className="text-slate-500">via {capName(s.capability_id)}</span>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
