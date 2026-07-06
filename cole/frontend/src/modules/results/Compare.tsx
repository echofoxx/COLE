import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { CalculationRun } from "../../lib/types";
import { Panel } from "../../components/Common";

interface ScoreDelta {
  metric: string;
  a: number;
  b: number;
  delta: number;
  more_degradation: "a" | "b" | "tie";
}
interface AttackDelta {
  target_node_id: number;
  target_node_name: string;
  status: "both" | "only_a" | "only_b";
  a_effect: number | null;
  b_effect: number | null;
  delta: number | null;
  a_capability: string | null;
  b_capability: string | null;
}
interface FnDelta { name: string; a: number; b: number; delta: number }
interface Diff {
  a: { run_id: number; plan_id: number; model_version: string };
  b: { run_id: number; plan_id: number; model_version: string };
  headline: string;
  model_version_match: boolean;
  score_deltas: ScoreDelta[];
  attack_deltas: AttackDelta[];
  node_effect_deltas: { node_id: number; name: string; a: number; b: number; delta: number }[];
  function_deltas: FnDelta[];
}

const METRIC_LABEL: Record<string, string> = {
  operational_status: "Operational Status",
  compromise: "Compromise",
  at_risk: "At Risk",
  coa_effect: "COA Effect",
};

function Winner({ side, mine }: { side: "a" | "b"; mine: "a" | "b" | "tie" }) {
  if (mine !== side) return null;
  return <span className="badge bg-red-800 text-red-100 ml-1">more impact</span>;
}

function DeltaChip({ v }: { v: number | null }) {
  if (v === null) return <span className="text-slate-500">—</span>;
  const tone = v > 0 ? "text-red-300" : v < 0 ? "text-emerald-300" : "text-slate-400";
  const sign = v > 0 ? "+" : "";
  return <span className={`font-mono ${tone}`}>{sign}{v}</span>;
}

export default function Compare({ runs }: { runs: CalculationRun[] }) {
  const [aId, setAId] = useState<number | null>(null);
  const [bId, setBId] = useState<number | null>(null);
  const [diff, setDiff] = useState<Diff | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (runs.length >= 2) {
      setAId((cur) => cur ?? runs[1].id);
      setBId((cur) => cur ?? runs[0].id);
    }
  }, [runs]);

  useEffect(() => {
    if (aId && bId && aId !== bId) {
      setErr("");
      api.get<Diff>(`/api/results/compare?a=${aId}&b=${bId}`).then(setDiff).catch((e) => setErr(e.message));
    } else {
      setDiff(null);
    }
  }, [aId, bId]);

  const runLabel = (r: CalculationRun) => `Run #${r.id} · plan ${r.plan_id}`;

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Panel title="COA-A">
          <select className="input" value={aId ?? ""} onChange={(e) => setAId(Number(e.target.value))}>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>{runLabel(r)}</option>
            ))}
          </select>
        </Panel>
        <Panel title="COA-B">
          <select className="input" value={bId ?? ""} onChange={(e) => setBId(Number(e.target.value))}>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>{runLabel(r)}</option>
            ))}
          </select>
        </Panel>
      </div>

      {aId === bId && <div className="text-xs text-amber-300">Pick two different runs to compare.</div>}
      {err && <div className="text-xs text-red-400">{err}</div>}

      {diff && (
        <>
          <div className="panel p-3 border-l-4 border-l-sky-500">
            <div className="text-sm font-semibold text-slate-100">{diff.headline}</div>
            {!diff.model_version_match && (
              <div className="text-xs text-amber-300 mt-1">
                ⚠ Runs used different model versions ({diff.a.model_version} vs {diff.b.model_version}); deltas may not be directly comparable.
              </div>
            )}
          </div>

          <Panel title="Mission scores">
            <table className="w-full text-sm">
              <thead className="text-slate-400 text-xs border-b border-cole-edge">
                <tr>
                  <th className="text-left py-1">Metric</th>
                  <th className="text-right">COA-A (#{diff.a.run_id})</th>
                  <th className="text-right">COA-B (#{diff.b.run_id})</th>
                  <th className="text-right">Δ (B−A)</th>
                </tr>
              </thead>
              <tbody>
                {diff.score_deltas.map((s) => (
                  <tr key={s.metric} className="border-b border-cole-edge/40">
                    <td className="py-1">{METRIC_LABEL[s.metric] ?? s.metric}</td>
                    <td className="text-right font-mono">
                      {s.a}
                      <Winner side="a" mine={s.more_degradation} />
                    </td>
                    <td className="text-right font-mono">
                      {s.b}
                      <Winner side="b" mine={s.more_degradation} />
                    </td>
                    <td className="text-right"><DeltaChip v={s.delta} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>

          <div className="grid grid-cols-2 gap-3">
            <Panel title="Per-target attack effect">
              <table className="w-full text-xs">
                <thead className="text-slate-500">
                  <tr>
                    <th className="text-left py-1">Target</th>
                    <th className="text-right">A</th>
                    <th className="text-right">B</th>
                    <th className="text-right">Δ</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {diff.attack_deltas.map((r) => (
                    <tr key={r.target_node_id} className="border-b border-cole-edge/30">
                      <td className="py-1">
                        {r.target_node_name}
                        <div className="text-[10px] text-slate-500">
                          {r.a_capability || r.b_capability}
                        </div>
                      </td>
                      <td className="text-right font-mono">{r.a_effect ?? "—"}</td>
                      <td className="text-right font-mono">{r.b_effect ?? "—"}</td>
                      <td className="text-right"><DeltaChip v={r.delta} /></td>
                      <td className="text-right">
                        {r.status !== "both" && (
                          <span className="badge bg-cole-edge text-slate-300">{r.status.replace("_", " ")}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>

            <Panel title="Per-function degradation">
              <table className="w-full text-xs">
                <thead className="text-slate-500">
                  <tr>
                    <th className="text-left py-1">Function</th>
                    <th className="text-right">A</th>
                    <th className="text-right">B</th>
                    <th className="text-right">Δ</th>
                  </tr>
                </thead>
                <tbody>
                  {diff.function_deltas.map((f) => (
                    <tr key={f.name} className="border-b border-cole-edge/30">
                      <td className="py-1">{f.name}</td>
                      <td className="text-right font-mono">{f.a}</td>
                      <td className="text-right font-mono">{f.b}</td>
                      <td className="text-right"><DeltaChip v={f.delta} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
          </div>
          <div className="text-[11px] text-slate-500">
            Δ is B − A on the modeled scores. "more impact" marks the COA that degrades the mission more on that metric.
            All values are synthetic and unaccredited.
          </div>
        </>
      )}
    </div>
  );
}
