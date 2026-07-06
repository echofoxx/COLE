import { useCallback, useEffect, useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from "reactflow";
import { api } from "../../lib/api";
import type { BoundaryT, NodeT, OEMDetail } from "../../lib/types";
import { Panel } from "../../components/Common";
import { useAuth } from "../../store/auth";

const PALETTE: { type: string; label: string; group: string }[] = [
  { type: "server", label: "Server", group: "Infra" },
  { type: "router", label: "Router", group: "Infra" },
  { type: "firewall", label: "Firewall", group: "Infra" },
  { type: "database", label: "Database", group: "Infra" },
  { type: "hmi", label: "HMI", group: "OT/ICS" },
  { type: "plc", label: "PLC / Controller", group: "OT/ICS" },
  { type: "rtu", label: "RTU", group: "OT/ICS" },
  { type: "sensor", label: "Sensor", group: "OT/ICS" },
  { type: "radio", label: "Radio / Datalink", group: "OT/ICS" },
  { type: "uav_control", label: "UAV/UARS Control", group: "OT/ICS" },
  { type: "persona", label: "Persona", group: "Persona" },
];

const LAYERS = ["functional", "geographic", "osi-l1", "osi-l2", "osi-l3", "osi-l7", "network", "persona", "time"];

const NODE_COLORS: Record<string, string> = {
  plc: "#f59e0b",
  hmi: "#38bdf8",
  rtu: "#a78bfa",
  sensor: "#34d399",
  firewall: "#f87171",
  router: "#94a3b8",
  server: "#60a5fa",
  database: "#22d3ee",
  radio: "#fb7185",
  uav_control: "#facc15",
  persona: "#c084fc",
};

export default function OemEditor() {
  const can = useAuth((s) => s.can);
  const [oems, setOems] = useState<{ id: number; name: string }[]>([]);
  const [oemId, setOemId] = useState<number | null>(null);
  const [detail, setDetail] = useState<OEMDetail | null>(null);
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [selected, setSelected] = useState<NodeT | null>(null);
  const [activeLayers, setActiveLayers] = useState<string[]>([]);
  const [vulnMap, setVulnMap] = useState<Record<number, any[]>>({});
  const [status, setStatus] = useState("");

  const loadList = useCallback(async () => {
    const list = await api.get<{ id: number; name: string }[]>("/api/oems");
    setOems(list);
    if (!oemId && list.length) setOemId(list[0].id);
  }, [oemId]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  const loadOem = useCallback(async (id: number) => {
    const d = await api.get<OEMDetail>(`/api/oems/${id}`);
    setDetail(d);
    const vres = await api.get<{ vulnerable_nodes: Record<number, any[]> }>(`/api/vulnerabilities/for-oem/${id}`);
    setVulnMap(vres.vulnerable_nodes || {});
  }, []);

  useEffect(() => {
    if (oemId) loadOem(oemId);
  }, [oemId, loadOem]);

  // Rebuild React Flow graph whenever detail / layers / vulns change.
  useEffect(() => {
    if (!detail) return;
    const boundaryNodes: Node[] = detail.boundaries.map((b: BoundaryT) => ({
      id: `b-${b.id}`,
      position: { x: b.x, y: b.y },
      data: { label: `${b.name} (${b.boundary_type})` },
      style: {
        width: b.width,
        height: b.height,
        background: "rgba(56,189,248,0.05)",
        border: "1px dashed #334155",
        borderRadius: 8,
        color: "#64748b",
        fontSize: 11,
      },
      selectable: false,
      draggable: false,
      zIndex: 0,
    }));
    const visible = detail.nodes.filter(
      (n) => activeLayers.length === 0 || n.layers.some((l) => activeLayers.includes(l))
    );
    const rfNodes: Node[] = visible.map((n) => {
      const isVuln = !!vulnMap[n.id];
      return {
        id: String(n.id),
        position: { x: n.x, y: n.y },
        data: { label: `${n.name}\n[${n.node_type}]${isVuln ? " ⚠" : ""}` },
        style: {
          background: "#111a2e",
          color: "#e2e8f0",
          border: `2px solid ${isVuln ? "#ef4444" : NODE_COLORS[n.node_type] || "#38bdf8"}`,
          borderRadius: 8,
          fontSize: 11,
          whiteSpace: "pre-line",
          width: 150,
        },
        zIndex: 1,
      };
    });
    setNodes([...boundaryNodes, ...rfNodes]);
    const visibleIds = new Set(visible.map((n) => n.id));
    setEdges(
      detail.links
        .filter((l) => visibleIds.has(l.source_id) && visibleIds.has(l.target_id))
        .map((l) => ({
          id: String(l.id),
          source: String(l.source_id),
          target: String(l.target_id),
          label: l.relationship_type,
          animated: l.relationship_type === "data_flow",
          markerEnd: l.directed ? { type: "arrowclosed" as any } : undefined,
          style: { stroke: "#475569" },
          labelStyle: { fill: "#94a3b8", fontSize: 9 },
        }))
    );
  }, [detail, activeLayers, vulnMap, setNodes, setEdges]);

  const onConnect = useCallback(
    async (c: Connection) => {
      if (!oemId || !c.source || !c.target) return;
      if (c.source.startsWith("b-") || c.target.startsWith("b-")) return;
      setEdges((eds) => addEdge({ ...c, style: { stroke: "#475569" } }, eds));
      await api.post(`/api/oems/${oemId}/links`, {
        source_id: Number(c.source),
        target_id: Number(c.target),
        directed: true,
        relationship_type: "network_path",
      });
      loadOem(oemId);
    },
    [oemId, setEdges, loadOem]
  );

  const onNodeClick = useCallback(
    (_: unknown, node: Node) => {
      if (node.id.startsWith("b-")) return;
      const n = detail?.nodes.find((x) => x.id === Number(node.id)) || null;
      setSelected(n);
    },
    [detail]
  );

  const onNodeDragStop = useCallback(
    async (_: unknown, node: Node) => {
      if (!oemId || node.id.startsWith("b-")) return;
      const n = detail?.nodes.find((x) => x.id === Number(node.id));
      if (!n) return;
      await api.put(`/api/oems/${oemId}/nodes/${n.id}`, { ...n, x: node.position.x, y: node.position.y });
    },
    [oemId, detail]
  );

  async function addNode(type: string, label: string) {
    if (!oemId) return;
    await api.post(`/api/oems/${oemId}/nodes`, {
      name: `New ${label}`,
      node_type: type,
      x: 200 + Math.random() * 200,
      y: 200 + Math.random() * 150,
      layers: ["network"],
    });
    loadOem(oemId);
  }

  async function createOem() {
    const name = prompt("New OEM name?");
    if (!name) return;
    const o = await api.post<{ id: number }>("/api/oems", { name });
    await loadList();
    setOemId(o.id);
  }

  async function duplicateOem() {
    if (!oemId) return;
    const o = await api.post<{ id: number }>(`/api/oems/${oemId}/duplicate`);
    await loadList();
    setOemId(o.id);
    setStatus("Duplicated OEM");
  }

  async function saveNode() {
    if (!selected || !oemId) return;
    await api.put(`/api/oems/${oemId}/nodes/${selected.id}`, selected);
    setStatus(`Saved ${selected.name}`);
    loadOem(oemId);
  }

  const grouped = useMemo(() => {
    const g: Record<string, typeof PALETTE> = {};
    PALETTE.forEach((p) => (g[p.group] ||= []).push(p));
    return g;
  }, []);

  return (
    <div className="grid grid-cols-[220px_1fr_300px] gap-3 h-[calc(100vh-160px)]">
      {/* Palette + OEM controls */}
      <div className="space-y-3 overflow-auto">
        <Panel title="OEM">
          <select
            className="input mb-2"
            value={oemId ?? ""}
            onChange={(e) => setOemId(Number(e.target.value))}
          >
            {oems.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
          <div className="flex flex-wrap gap-1">
            <button className="btn-ghost" onClick={createOem} disabled={!can("edit")}>New</button>
            <button className="btn-ghost" onClick={duplicateOem} disabled={!can("edit")}>Duplicate</button>
            <button className="btn-ghost" onClick={() => oemId && loadOem(oemId)}>Reopen</button>
          </div>
        </Panel>

        <Panel title="Palette">
          {Object.entries(grouped).map(([group, items]) => (
            <div key={group} className="mb-2">
              <div className="text-[11px] uppercase text-slate-500 mb-1">{group}</div>
              <div className="flex flex-wrap gap-1">
                {items.map((p) => (
                  <button
                    key={p.type}
                    className="btn-ghost text-xs"
                    onClick={() => addNode(p.type, p.label)}
                    disabled={!can("edit") || !oemId}
                    style={{ borderColor: NODE_COLORS[p.type] }}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </Panel>

        <Panel title="Layer toggles">
          <div className="flex flex-wrap gap-1">
            {LAYERS.map((l) => (
              <button
                key={l}
                className={`badge ${activeLayers.includes(l) ? "bg-sky-700 text-white" : "bg-cole-edge text-slate-300"}`}
                onClick={() =>
                  setActiveLayers((cur) => (cur.includes(l) ? cur.filter((x) => x !== l) : [...cur, l]))
                }
              >
                {l}
              </button>
            ))}
          </div>
          <div className="text-[10px] text-slate-500 mt-1">No layer selected = show all.</div>
        </Panel>
      </div>

      {/* Canvas */}
      <div className="panel overflow-hidden">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onNodeClick={onNodeClick}
          onNodeDragStop={onNodeDragStop}
          fitView
          proOptions={{ hideAttribution: true }}
        >
          <Background color="#1e293b" gap={20} />
          <Controls />
          <MiniMap pannable zoomable style={{ background: "#0b1120" }} />
        </ReactFlow>
      </div>

      {/* Property panel */}
      <div className="overflow-auto">
        <Panel title="Node Properties">
          {!selected && <div className="text-xs text-slate-500">Select a node to edit its properties.</div>}
          {selected && (
            <div className="space-y-2 text-sm">
              <Field label="Name">
                <input className="input" value={selected.name} onChange={(e) => setSelected({ ...selected, name: e.target.value })} />
              </Field>
              <Field label="Type">
                <input className="input" value={selected.node_type} onChange={(e) => setSelected({ ...selected, node_type: e.target.value })} />
              </Field>
              <Field label="Role">
                <input className="input" value={selected.role} onChange={(e) => setSelected({ ...selected, role: e.target.value })} />
              </Field>
              <Field label="Hardware">
                <input className="input" value={selected.hardware} onChange={(e) => setSelected({ ...selected, hardware: e.target.value })} />
              </Field>
              <Field label="Services (comma)">
                <input
                  className="input"
                  value={selected.services.join(", ")}
                  onChange={(e) => setSelected({ ...selected, services: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) })}
                />
              </Field>
              <Field label="Software (name:ver, ...)">
                <input
                  className="input"
                  value={selected.software.map((s) => (s.version ? `${s.name}:${s.version}` : s.name)).join(", ")}
                  onChange={(e) =>
                    setSelected({
                      ...selected,
                      software: e.target.value
                        .split(",")
                        .map((s) => s.trim())
                        .filter(Boolean)
                        .map((s) => {
                          const [name, version] = s.split(":");
                          return { name, version };
                        }),
                    })
                  }
                />
              </Field>
              <Field label="Layers (comma)">
                <input
                  className="input"
                  value={selected.layers.join(", ")}
                  onChange={(e) => setSelected({ ...selected, layers: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) })}
                />
              </Field>
              <Field label="Mission relevance">
                <input
                  className="input"
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  value={selected.mission_relevance}
                  onChange={(e) => setSelected({ ...selected, mission_relevance: Number(e.target.value) })}
                />
              </Field>
              {vulnMap[selected.id] && (
                <div className="rounded border border-red-700 bg-red-950/40 p-2 text-xs">
                  <div className="font-semibold text-red-300 mb-1">⚠ Flagged vulnerabilities</div>
                  {vulnMap[selected.id].map((v: any) => (
                    <div key={v.synthetic_id}>
                      {v.synthetic_id} — {v.title} (sev {v.severity})
                    </div>
                  ))}
                </div>
              )}
              <button className="btn w-full" onClick={saveNode} disabled={!can("edit")}>Save node</button>
            </div>
          )}
        </Panel>
        {status && <div className="text-xs text-emerald-400 mt-2">{status}</div>}
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-[11px] text-slate-400 mb-0.5">{label}</label>
      {children}
    </div>
  );
}
