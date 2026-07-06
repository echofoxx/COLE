import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../lib/api";
import type { CalculationRun } from "../../lib/types";
import { Meter, Panel } from "../../components/Common";
import { useAuth } from "../../store/auth";
import Compare from "./Compare";
import Sensitivity from "./Sensitivity";

function Tree({ label, children, defaultOpen = false }: { label: React.ReactNode; children: React.ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="ml-1">
      <button className="flex items-center gap-1 text-left text-sm py-0.5" onClick={() => setOpen(!open)}>
        <span className="text-slate-500 w-3 inline-block">{open ? "▾" : "▸"}</span>
        {label}
      </button>
      {open && <div className="ml-4 border-l border-cole-edge pl-3">{children}</div>}
    </div>
  );
}

function FuncTree({ node }: { node: any }) {
  return (
    <Tree
      label={
        <span>
          {node.name} <span className="font-mono text-amber-300">deg {node.degradation}</span>
        </span>
      }
    >
      {node.contributions?.map((c: any, i: number) => (
        <div key={i} className="text-xs text-slate-400">
          {c.kind === "node" ? `node #${c.node_id}` : `sub-func #${c.function_id}`} · weight {c.weight} · effect {c.effect}
        </div>
      ))}
      {node.sub_functions?.map((s: any) => (
        <FuncTree key={s.id} node={s} />
      ))}
    </Tree>
  );
}

export default function Results() {
  const can = useAuth((s) => s.can);
  const [params] = useSearchParams();
  const [runs, setRuns] = useState<CalculationRun[]>([]);
  const [run, setRun] = useState<CalculationRun | null>(null);
  const [status, setStatus] = useState("");
  const [mode, setMode] = useState<"single" | "compare">("single");

  useEffect(() => {
    api.get<CalculationRun[]>("/api/results").then((r) => {
      setRuns(r);
      const wanted = Number(params.get("run"));
      const pick = r.find((x) => x.id === wanted) || r[0] || null;
      if (pick) api.get<CalculationRun>(`/api/results/${pick.id}`).then(setRun);
    });
  }, [params]);

  async function exportRun() {
    if (!run) return;
    const data = await api.get<any>(`/api/results/${run.id}/export`);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `cole_run_${run.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
    setStatus("Exported (audited).");
  }

  const out = run?.outputs;
  const scores = out?.scores;

  return (
    <div className="grid grid-cols-[240px_1fr] gap-4">
      <Panel title="Calculation runs">
        <div className="flex gap-1 mb-2">
          <button
            className={`btn-ghost text-xs flex-1 ${mode === "single" ? "bg-cole-edge" : ""}`}
            onClick={() => setMode("single")}
          >
            Single
          </button>
          <button
            className={`btn-ghost text-xs flex-1 ${mode === "compare" ? "bg-cole-edge" : ""}`}
            onClick={() => setMode("compare")}
            disabled={runs.length < 2}
            title={runs.length < 2 ? "Need at least two runs to compare" : "Compare two COAs"}
          >
            Compare
          </button>
        </div>
        <div className="space-y-1">
          {runs.map((r) => (
            <button
              key={r.id}
              className={`w-full text-left text-xs px-2 py-1 rounded ${run?.id === r.id && mode === "single" ? "bg-sky-700 text-white" : "hover:bg-cole-edge"}`}
              onClick={() => {
                setMode("single");
                api.get<CalculationRun>(`/api/results/${r.id}`).then(setRun);
              }}
            >
              Run #{r.id} · plan {r.plan_id} · {r.model_version}
            </button>
          ))}
          {runs.length === 0 && <div className="text-xs text-slate-500">No runs yet. Calculate a plan.</div>}
        </div>
      </Panel>

      {mode === "compare" ? (
        <div>
          <h1 className="text-lg font-bold mb-3">Course-of-Action Comparison</h1>
          <Compare runs={runs} />
        </div>
      ) : (
      <div>
        {!run && <div className="text-sm text-slate-500">Select a run.</div>}
        {run && out && (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold">Results — Run #{run.id}</h1>
              <span className="badge bg-cole-edge text-slate-300">{run.model_version}</span>
              <button className="btn ml-auto" onClick={exportRun} disabled={!can("export")}>
                Export
              </button>
            </div>
            {status && <div className="text-xs text-emerald-400">{status}</div>}

            <div className="grid grid-cols-4 gap-3">
              <Panel><Meter label="Operational Status" value={scores.operational_status} tone="emerald" /></Panel>
              <Panel><Meter label="Compromise" value={scores.compromise} tone="red" /></Panel>
              <Panel><Meter label="At Risk" value={scores.at_risk} tone="amber" /></Panel>
              <Panel><Meter label="COA Effect" value={scores.coa_effect} tone="sky" /></Panel>
            </div>

            <Sensitivity planId={run.plan_id} />

            <Panel title="Result tree (drill to inputs)">
              <Tree label={<b>Calculation Details</b>} defaultOpen>
                <div className="text-xs text-slate-400">Effects model: {out.effects_model}</div>
                <div className="text-xs text-slate-400">Model version: {out.model_version}</div>
                <div className="text-xs text-slate-500 mt-1">{out.assumptions}</div>
              </Tree>

              <Tree label={<b>Attack Results</b>} defaultOpen>
                {out.attack_results.map((a: any, i: number) => (
                  <Tree
                    key={i}
                    label={
                      <span className="text-xs">
                        #{a.sequence_index + 1} {a.source_node?.name || "external"} → <span className="text-sky-300">{a.target_node.name}</span> · effect{" "}
                        <span className="font-mono text-amber-300">{a.effect}</span>
                      </span>
                    }
                  >
                    <div className="text-xs text-slate-400">Capability: {a.capability.name} ({a.capability.effect_type}) · {a.capability.accreditation_status}</div>
                    <div className="text-xs text-slate-400">Techniques: {a.capability.technique_tags.join(", ")}</div>
                    <div className="text-xs text-slate-400">Applied vulns: {a.applied_vulnerabilities.join(", ") || "none"}</div>
                    <Tree label={<span className="text-xs text-slate-300">traceability (formula & similarity)</span>}>
                      <div className="text-[11px] font-mono text-slate-400">{a.traceability.formula}</div>
                      <div className="text-[11px] text-slate-400">reliability {a.traceability.reliability} · vuln_applicability {a.traceability.vuln_applicability}</div>
                      <div className="text-[11px] text-slate-400">similarity {a.traceability.similarity.score}</div>
                      <table className="w-full text-[10px] mt-1">
                        <tbody>
                          {a.traceability.similarity.components.map((c: any) => (
                            <tr key={c.component} className="text-slate-400">
                              <td>{c.component}</td>
                              <td className="text-center">w{c.weight}</td>
                              <td className="text-center">raw {c.raw}</td>
                              <td>{(c.matched || []).join(",") || "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </Tree>
                  </Tree>
                ))}
              </Tree>

              <Tree label={<b>Attacks in Scenario (chain rollup)</b>}>
                <div className="text-xs text-slate-400">{out.chain_rollup.method}</div>
                {out.chain_rollup.per_step.map((p: any, i: number) => (
                  <div key={i} className="text-xs text-slate-400">
                    step {p.index + 1}: effect {p.step_effect} · cumulative {p.cumulative ?? p.cumulative_at_least_one}
                  </div>
                ))}
              </Tree>

              <Tree label={<b>Functional Analysis Results</b>}>
                {out.functional_analysis.map((f: any) => (
                  <FuncTree key={f.id} node={f} />
                ))}
              </Tree>

              <Tree label={<b>Capability Data</b>}>
                {out.attack_results.map((a: any, i: number) => (
                  <div key={i} className="text-xs text-slate-400">
                    {a.capability.name}: reliability {a.capability.reliability} · {a.capability.accreditation_status}
                  </div>
                ))}
              </Tree>

              <Tree label={<b>Effects Models</b>}>
                <div className="text-xs text-slate-400">{out.effects_model} · {out.model_version}</div>
              </Tree>
            </Panel>
          </div>
        )}
      </div>
      )}
    </div>
  );
}
