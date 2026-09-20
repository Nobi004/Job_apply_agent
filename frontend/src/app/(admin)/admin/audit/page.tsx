"use client";
import { useEffect, useState } from "react";
import { adminAudit } from "@/lib/admin";

interface AuditRow {
  id: number;
  user_id?: number | null;
  action: string;
  at?: string;
}

export default function AdminAuditPage() {
  const [items, setItems] = useState<AuditRow[]>([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    adminAudit()
      .then((r) => setItems(r.items as AuditRow[]))
      .catch(() => setError("Audit unavailable or not permitted."));
  }, []);
  const shown = filter ? items.filter((i) => i.action.includes(filter) || String(i.user_id ?? "").includes(filter)) : items;
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-white">Audit events</h1>
      {error && <p className="text-sm text-red-400">{error}</p>}
      <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter by action or subject" className="px-3 py-1 rounded bg-white/5 text-white text-sm" />
      <table className="w-full text-sm text-white/80">
        <thead><tr className="text-left text-white/40"><th>ID</th><th>Action</th><th>Subject</th><th>At</th></tr></thead>
        <tbody>
          {shown.slice(0, 100).map((i) => (
            <tr key={i.id} className="border-t border-white/10">
              <td>{i.id}</td><td>{i.action}</td><td>{i.user_id ?? "—"}</td><td>{i.at ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {shown.length === 0 && !error && <p className="text-sm text-white/40">No events match.</p>}
    </div>
  );
}
