import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { OEM } from "../../lib/types";
import { Panel } from "../../components/Common";
import { useAuth } from "../../store/auth";

interface Group { id: number; name: string; description: string }
interface UserT { id: number; username: string; display_name: string; permissions: string }
interface AuditEvent { id: number; username: string; action: string; entity_type: string; entity_id?: number; detail: string }

export default function Admin() {
  const can = useAuth((s) => s.can);
  const [groups, setGroups] = useState<Group[]>([]);
  const [users, setUsers] = useState<UserT[]>([]);
  const [oems, setOems] = useState<OEM[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [status, setStatus] = useState("");

  function load() {
    api.get<Group[]>("/api/admin/groups").then(setGroups);
    api.get<UserT[]>("/api/admin/users").then(setUsers);
    api.get<OEM[]>("/api/oems").then(setOems);
    api.get<AuditEvent[]>("/api/admin/audit").then(setAudit);
  }
  useEffect(load, []);

  async function newGroup() {
    const name = prompt("Group name?");
    if (!name) return;
    try {
      await api.post("/api/admin/groups", { name });
      load();
    } catch (e: any) {
      setStatus(e.message);
    }
  }
  async function addMember(groupId: number) {
    const uid = prompt(`User id to add (${users.map((u) => `${u.id}=${u.username}`).join(", ")})`);
    if (!uid) return;
    try {
      await api.post(`/api/admin/groups/${groupId}/members/${uid}`);
      setStatus("Member added");
    } catch (e: any) {
      setStatus(e.message);
    }
  }
  async function moveOem(oemId: number, groupId: number) {
    try {
      await api.patch(`/api/oems/${oemId}/group?group_id=${groupId}`);
      setStatus("OEM moved");
      load();
    } catch (e: any) {
      setStatus(e.message);
    }
  }

  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="space-y-4">
        <Panel title="Groups" right={<button className="btn-ghost" onClick={newGroup} disabled={!can("manage_groups")}>+ group</button>}>
          {groups.map((g) => (
            <div key={g.id} className="flex items-center gap-2 py-1 text-sm">
              <span className="badge bg-cole-edge text-slate-300">#{g.id}</span>
              <span>{g.name}</span>
              <button className="btn-ghost text-xs ml-auto" onClick={() => addMember(g.id)} disabled={!can("manage_groups")}>
                + member
              </button>
            </div>
          ))}
        </Panel>

        <Panel title="Users">
          {users.map((u) => (
            <div key={u.id} className="py-1 text-sm">
              <span className="badge bg-cole-edge text-slate-300 mr-2">#{u.id}</span>
              {u.username} <span className="text-slate-500 text-xs">— {u.permissions}</span>
            </div>
          ))}
        </Panel>

        <Panel title="Move OEM between groups">
          {oems.map((o) => (
            <div key={o.id} className="flex items-center gap-2 py-1 text-sm">
              <span>{o.name}</span>
              <select
                className="input w-32 ml-auto"
                value={o.owner_group_id ?? ""}
                onChange={(e) => moveOem(o.id, Number(e.target.value))}
                disabled={!can("manage_groups")}
              >
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>{g.name}</option>
                ))}
              </select>
            </div>
          ))}
        </Panel>
        {status && <div className="text-xs text-emerald-400">{status}</div>}
      </div>

      <Panel title="Audit log (edits · imports · calcs · exports)">
        <div className="max-h-[75vh] overflow-auto text-xs">
          <table className="w-full">
            <thead className="text-slate-500 text-left">
              <tr>
                <th className="pr-2">user</th>
                <th className="pr-2">action</th>
                <th className="pr-2">entity</th>
                <th>detail</th>
              </tr>
            </thead>
            <tbody>
              {audit.map((a) => (
                <tr key={a.id} className="border-b border-cole-edge/30">
                  <td className="pr-2 text-slate-400">{a.username}</td>
                  <td className="pr-2">
                    <span className="badge bg-cole-edge text-slate-300">{a.action}</span>
                  </td>
                  <td className="pr-2 text-slate-400">{a.entity_type}{a.entity_id ? ` #${a.entity_id}` : ""}</td>
                  <td className="text-slate-400">{a.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
