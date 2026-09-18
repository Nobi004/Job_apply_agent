"use client";
import { useEffect, useState } from "react";

async function adminGet(path: string) {
  const token = sessionStorage.getItem("careeros_admin_token");
  const res = await fetch(`/api${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new Error(`Admin API ${res.status}`);
  return res.json();
}

export default function AdminDashboardsPage() {
  const [founder, setFounder] = useState<unknown>(null);
  const [ops, setOps] = useState<unknown>(null);
  useEffect(() => {
    adminGet("/admin/v1/dashboards/founder").then(setFounder).catch(() => {});
    adminGet("/admin/v1/dashboards/operations").then(setOps).catch(() => {});
  }, []);
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-white">Dashboards (freshness + coverage)</h1>
      <pre className="text-xs text-white/70 bg-white/5 p-4 rounded overflow-auto">{JSON.stringify({ founder, ops }, null, 2)}</pre>
    </div>
  );
}
