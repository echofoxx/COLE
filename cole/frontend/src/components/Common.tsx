import React from "react";

export const CLASSIFICATION = "UNCLASSIFIED // FOR TRAINING USE ONLY";
export const DATA_NOTICE = "SYNTHETIC / TRAINING DATA — NOT ACCREDITED";

export function ClassBar({ position }: { position: "top" | "bottom" }) {
  return (
    <div
      className="w-full text-center text-xs font-bold tracking-wide text-white py-1 bg-classbar"
      style={{ position: "sticky", [position]: 0, zIndex: 50 } as React.CSSProperties}
    >
      {CLASSIFICATION}
    </div>
  );
}

export function AccreditationBadge({ status }: { status: string }) {
  return <span className={`badge badge-${status}`}>{status.replace("_", "-")}</span>;
}

export function NonAccreditedWarning({ status }: { status: string }) {
  if (status === "accredited") return null;
  const msg =
    status === "deprecated"
      ? "DEPRECATED model/data — do not use for planning."
      : "NON-ACCREDITED / UNDER REVIEW — modeled results are for training only.";
  return (
    <div className="rounded border border-amber-600 bg-amber-950/50 text-amber-200 text-xs px-2 py-1">
      ⚠ {msg}
    </div>
  );
}

export function DataNoticeStrip() {
  return (
    <div className="text-[11px] text-amber-300/80 border-b border-amber-900/40 bg-amber-950/20 px-3 py-0.5">
      {DATA_NOTICE}
    </div>
  );
}

export function Panel({ title, children, right }: { title?: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className="panel p-3">
      {title && (
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
          {right}
        </div>
      )}
      {children}
    </div>
  );
}

export function Meter({ label, value, tone = "sky" }: { label: string; value: number; tone?: string }) {
  const pct = Math.round(value * 100);
  const color =
    tone === "red" ? "bg-red-500" : tone === "amber" ? "bg-amber-500" : tone === "emerald" ? "bg-emerald-500" : "bg-sky-500";
  return (
    <div>
      <div className="flex justify-between text-xs text-slate-400">
        <span>{label}</span>
        <span className="font-mono">{pct}%</span>
      </div>
      <div className="h-2 rounded bg-cole-edge overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
