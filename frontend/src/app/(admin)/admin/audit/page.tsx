"use client";
import { useEffect, useState } from "react";
import { adminAudit, type AuditEvent } from "@/lib/admin";

export default function AdminAuditPage() {
  const [items, setItems] = useState<AuditEvent[]>([]);
  const [filter, setFilter] = useState("");
  const [actor, setActor] = useState("");
  const [error, setError] = useState("");
  const load = (actorFilter = actor) => {
    adminAudit({ limit: 100, actor: actorFilter || undefined })
      .then((r) => setItems(r.items))
      .catch(() => setError("Audit unavailable or not permitted."));
  };
  useEffect(() => {
    load("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const shown = filter
    ? items.filter(
        (i) =>
          i.action.includes(filter) ||
          String(i.user_id ?? "").includes(filter) ||
          (i.actor ?? "").includes(filter) ||
          (i.result ?? "").includes(filter)
      )
    : items;
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-white">Audit events</h1>
      {error && <p className="text-sm text-red-400">{error}</p>}
      <div className="flex gap-2">
        <input value={actor} onChange={(e) => setActor(e.target.value)} placeholder="Staff actor (e.g. staff:1)" className="px-3 py-1 rounded bg-white/5 text-white text-sm" />
        <button className="text-xs px-3 py-1 rounded bg-amber-400/80 font-semibold" onClick={() => load()}>Filter by actor</button>
        <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter by action, subject or result" className="px-3 py-1 rounded bg-white/5 text-white text-sm" />
      </div>
      <table className="w-full text-sm text-white/80">
        <thead><tr className="text-left text-white/40"><th>ID</th><th>Actor</th><th>Action</th><th>Subject</th><th>Result</th><th>At</th></tr></thead>
        <tbody>
          {shown.slice(0, 100).map((i) => (
            <tr key={i.id} className="border-t border-white/10">
              <td>{i.id}</td><td>{i.actor || "—"}</td><td>{i.action}</td><td>{i.user_id ?? "—"}</td><td>{i.result || "—"}</td><td>{i.at ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {shown.length === 0 && !error && <p className="text-sm text-white/40">No events match.</p>}
    </div>
  );
}
