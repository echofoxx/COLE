import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { Panel } from "../../components/Common";

interface Band { low: number; nominal: number; high: number; spread: number }
interface SensResp {
  band: number;
  steps: number;
  swept_factors: string[];
  summary: Record<string, Band>;
  points: { offset: number; scores: Record<string, number> }[];
  assumptions: string;
}

const METRIC_LABEL: Record<string, string> = {
  operational_status: "Operational Status",
  compromise: "Compromise",
  at_risk: "At Risk",
  coa_effect: "COA Effect",
};
const TONE: Record<string, string> = {
  operational_status: "bg-emerald-500",
  compromise: "bg-red-500",
  at_risk: "bg-amber-500",
  coa_effect: "bg-sky-500",
};

function RangeBar({ metric, band }: { metric: string; band: Band }) {
  const pct = (v: number) => `${Math.max(0, Math.min(1, v)) * 100}%`;
  const width = `${Math.max(0, band.high - band.low) * 100}%`;
  return (
    <div className="mb-3">
      <div className="flex justify-between text-xs text-slate-400">
        <span>{METRIC_LABEL[metric] ?? metric}</span>
        <span className="font-mono">
          {band.low} – <span className="text-slate-200">{band.nominal}</span> – {band.high}
        </span>
      </div>
      <div className="relative h-3 rounded bg-cole-edge overflow-hidden mt-0.5">
        {/* modeled range low..high */}
        <div
          className={`absolute h-full ${TONE[metric] ?? "bg-sky-500"} opacity-40`}
          style={{ left: pct(band.low), width }}
        />
        {/* nominal marker */}
        <div className="absolute h-full w-0.5 bg-white" style={{ left: pct(band.nominal) }} />
      </div>
    </div>
  );
}

export default function Sensitivity({ planId }: { planId: number }) {
  const [band, setBand] = useState(0.15);
  const [data, setData] = useState<SensResp | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    setErr("");
    api
      .get<SensResp>(`/api/plans/${planId}/sensitivity?band=${band}&steps=5`)
      .then(setData)
      .catch((e) => setErr(e.message));
  }, [planId, band]);

  return (
    <Panel
      title="Sensitivity / confidence bands"
      right={
        <label className="text-xs text-slate-400 flex items-center gap-2">
          band ±{band.toFixed(2)}
          <input
            type="range"
            min="0.05"
            max="0.4"
            step="0.05"
            value={band}
            onChange={(e) => setBand(Number(e.target.value))}
          />
        </label>
      }
    >
      {err && <div className="text-xs text-red-400">{err}</div>}
      {data && (
        <>
          <div className="text-[11px] text-slate-500 mb-2">
            Sweeps {data.swept_factors.join(" & ")} over ±{data.band} ({data.steps} points). White tick = nominal.
          </div>
          {Object.entries(data.summary).map(([metric, b]) => (
            <RangeBar key={metric} metric={metric} band={b} />
          ))}
          <div className="text-[10px] text-slate-500 mt-1">{data.assumptions}</div>
        </>
      )}
    </Panel>
  );
}
