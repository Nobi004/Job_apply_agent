"use client";
import { useEffect, useState } from "react";

interface CaseRow {
  id: number;
  user_id: number;
  category: string;
  status: string;
}

async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem("careeros_admin_token");
  const res = await fetch(`/api${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    credentials: "include",
  });
  if (!res.ok) throw new Error(`Admin API ${res.status}`);
  return res.json();
}

export default function AdminCasesPage() {
  const [items, setItems] = useState<CaseRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api<{ items: CaseRow[] }>("/admin/v1/cases")
      .then((r) => setItems(r.items))
      .catch(() => setError("Cases unavailable or not permitted."));
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-white">Support cases</h1>
      {error && <p className="text-sm text-red-400">{error}</p>}
      <table className="w-full text-sm text-white/80">
        <thead><tr className="text-left text-white/40"><th>ID</th><th>User</th><th>Category</th><th>Status</th></tr></thead>
        <tbody>
          {items.map((c) => (
            <tr key={c.id} className="border-t border-white/10">
              <td>{c.id}</td>
              <td><a className="underline text-amber-200" href={`/admin/users/${c.user_id}`}>{c.user_id}</a></td>
              <td>{c.category}</td><td>{c.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {items.length === 0 && !error && <p className="text-sm text-white/40">No open cases. Open one from a User 360 page.</p>}
    </div>
  );
}
