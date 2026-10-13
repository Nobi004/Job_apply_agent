"use client";
import { useEffect, useState } from "react";
import { adminUsers } from "@/lib/admin";

type Row = { id: number; username: string; email_masked: string; is_active: boolean };

export default function AdminUsersPage() {
  const [items, setItems] = useState<Row[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    adminUsers()
      .then((r) => setItems(r.items as Row[]))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Failed"));
  }, []);
  return (
    <div>
      <h1 className="text-xl font-bold text-white mb-4">User directory (masked)</h1>
      {error && <p className="text-sm text-red-400">{error}</p>}
      <div className="overflow-x-auto">
      <table className="w-full min-w-[480px] text-sm text-white/80">
        <thead><tr className="text-left text-white/40"><th>ID</th><th>Username</th><th>Email</th><th>Active</th></tr></thead>
        <tbody>
          {items.map((u) => (
            <tr key={u.id} className="border-t border-white/10">
              <td><a className="underline" href={`/admin/users/${u.id}`}>{u.id}</a></td>
              <td>{u.username}</td>
              <td>{u.email_masked}</td>
              <td>{u.is_active ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
